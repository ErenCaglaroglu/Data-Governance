"""Eğitim öncesi anonimleştirme: PII bulunan veriyi durdurmak yerine temizler.

Kurallar config/policy.yaml içindeki `anonymization` bölümünden gelir:
- drop: model için gereksiz doğrudan tanımlayıcılar silinir (ad soyad, e-posta, telefon, IBAN ...)
- pseudonymize: eşleştirme için gereken anahtarlar (ör. TCKN) tuzlu SHA-256 ile geri
  döndürülemez bir koda çevrilir ve kolon yeni bir adla tutulur
- generalize: dolaylı tanımlayıcılar kabalaştırılır (ör. yaş -> yaş aralığı)

Not: KVKK açısından takma adlandırılmış (pseudonymized) veri hâlâ kişisel veridir; anahtar
modele özellik olarak girmez, sadece kayıt eşleştirmek için tutulur. Tuz (salt) gizli tutulmalıdır.

Saf fonksiyonlardır (Airflow ve MLflow'dan bağımsız), birim testleriyle doğrulanır.
"""
from __future__ import annotations

import hashlib
from dataclasses import asdict, dataclass, field

import pandas as pd

from .pii_rules import PiiFinding


@dataclass
class AnonymizationAction:
    column: str
    category: str
    action: str          # "silindi" | "takma ad (SHA-256)" | "genelleştirildi"
    new_column: str | None = None
    detail: str = ""


@dataclass
class AnonymizationReport:
    actions: list[AnonymizationAction] = field(default_factory=list)
    unhandled: list[str] = field(default_factory=list)   # kuralı olmayan PII kolonları
    n_rows: int = 0

    @property
    def applied(self) -> bool:
        return bool(self.actions)

    def to_dict(self) -> dict:
        return {"n_rows": self.n_rows, "applied": self.applied,
                "actions": [asdict(a) for a in self.actions], "unhandled": self.unhandled}

    def to_markdown(self) -> str:
        lines = ["# Anonimleştirme raporu", "",
                 f"Satır sayısı: {self.n_rows}", "",
                 "| Kolon | Tür | İşlem | Yeni kolon | Ayrıntı |", "|---|---|---|---|---|"]
        for a in self.actions:
            lines.append(f"| {a.column} | {a.category} | {a.action} | {a.new_column or '—'} | {a.detail} |")
        if not self.actions:
            lines.append("| — | — | İşlem yapılmadı | — | — |")
        if self.unhandled:
            lines += ["", "**Kuralı olmayan PII kolonları (veri kapısı durduracak):** "
                      + ", ".join(self.unhandled)]
        lines += ["", "*Takma adlandırılmış anahtarlar KVKK kapsamında hâlâ kişisel veridir; "
                      "modele özellik olarak girmez.*"]
        return "\n".join(lines)


def pseudonymize_value(value, salt: str) -> str | None:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return hashlib.sha256(f"{salt}:{str(value).strip()}".encode("utf-8")).hexdigest()[:16]


def age_band(age, bands: list[int]) -> str | None:
    """bands=[18, 30, 45, 60] -> '18-29', '30-44', '45-59', '60+'."""
    if age is None or pd.isna(age):
        return None
    age = int(age)
    if age < bands[0]:
        return f"<{bands[0]}"
    for lo, hi in zip(bands, bands[1:]):
        if lo <= age < hi:
            return f"{lo}-{hi - 1}"
    return f"{bands[-1]}+"


def anonymize(df: pd.DataFrame, pii: list[PiiFinding], cfg: dict,
              salt: str) -> tuple[pd.DataFrame, AnonymizationReport]:
    """PII bulgularına ve politikaya göre veriyi temizler. Girdi DataFrame değişmez."""
    if not salt:
        raise ValueError("Takma adlandırma için tuz (salt) boş olamaz.")
    out = df.copy()
    report = AnonymizationReport(n_rows=len(df))
    drop_cats = set(cfg.get("drop_categories", []))
    pseudo = cfg.get("pseudonymize_categories", {}) or {}

    for f in pii:
        if f.column not in out.columns:
            continue
        if f.category in pseudo:
            new_col = pseudo[f.category]
            out[new_col] = out[f.column].map(lambda v: pseudonymize_value(v, salt))
            out = out.drop(columns=[f.column])
            report.actions.append(AnonymizationAction(
                f.column, f.label, "takma ad (SHA-256)", new_col,
                "Tuzlu SHA-256, ilk 16 hane; geri döndürülemez"))
        elif f.category in drop_cats:
            out = out.drop(columns=[f.column])
            report.actions.append(AnonymizationAction(
                f.column, f.label, "silindi", None, "Model için gereksiz doğrudan tanımlayıcı"))
        else:
            report.unhandled.append(f.column)

    for col, rule in (cfg.get("generalize", {}) or {}).items():
        if col not in out.columns:
            continue
        new_col = rule.get("new_column", col)
        bands = rule["age_bands"]
        out[new_col] = out[col].map(lambda v: age_band(v, bands))
        if new_col != col:
            out = out.drop(columns=[col])
        report.actions.append(AnonymizationAction(
            col, "Dolaylı tanımlayıcı (yaş)", "genelleştirildi", new_col,
            "Yaş aralıkları: " + ", ".join(str(b) for b in bands)))

    return out, report
