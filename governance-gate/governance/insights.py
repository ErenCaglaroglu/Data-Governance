"""Arayüzde gösterilen yorum katmanı: risk seviyesi, önerilen aksiyon, maskeleme, özet cümleleri.

Bu modül tespit yapmaz; profiler ve pii_rules çıktısını insanın okuyacağı hale getirir.
"""
from __future__ import annotations

import re

import pandas as pd

from .pii_rules import PiiFinding
from .profiler import DatasetProfile

# Doğrudan tek başına kişiyi tanımlayan / finansal alanlar "yüksek", diğerleri "orta".
HIGH_RISK = {"national_id", "iban"}

ACTIONS = {
    "national_id": "Modelin buna ihtiyacı yok. Eğitim setinden çıkar; eşleştirme gerekiyorsa tek yönlü hash kullan.",
    "iban": "Eğitim setinden çıkar. Finansal tanımlayıcı, tahmine katkısı beklenmez.",
    "email": "Çıkar. Gerekirse yalnızca alan adı (ör. şirket/kişisel) türetilmiş özellik olarak kalabilir.",
    "phone": "Çıkar. Gerekirse operatör/bölge gibi kaba bir özelliğe indir.",
    "person_name": "Çıkar. Kayıtları ayırt etmek gerekiyorsa takma kimlik (pseudonym) kullan.",
    "address": "İl/ilçe düzeyine genelleştir, açık adresi çıkar.",
    "birth_date": "Yaş veya yaş aralığına çevir.",
    "ip_address": "Çıkar veya son bloğu sıfırlayarak genelleştir.",
}


def risk_level(category: str) -> str:
    return "Yüksek" if category in HIGH_RISK else "Orta"


def _mask_middle(s: str, keep_start: int, keep_end: int) -> str:
    if len(s) <= keep_start + keep_end:
        return "•" * len(s)
    return s[:keep_start] + "•" * (len(s) - keep_start - keep_end) + s[len(s) - keep_end:]


def mask_value(value, category: str) -> str:
    """Ekranda örnek göstermek için değeri maskele (ham değer asla gösterilmez)."""
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return "—"
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    v = str(value).strip()
    if category == "email" and "@" in v:
        user, domain = v.split("@", 1)
        return user[:1] + "•••@" + domain
    if category == "person_name":
        return " ".join(p[:1] + "•" * max(len(p) - 1, 2) for p in v.split())
    if category == "phone":
        digits = re.sub(r"\D", "", v)
        return _mask_middle(digits, 3, 2)
    if category == "iban":
        compact = v.replace(" ", "")
        return compact[:4] + " •••• •••• " + compact[-4:]
    if category == "ip_address":
        parts = v.split(".")
        return ".".join(parts[:1] + ["•••"] * (len(parts) - 1)) if len(parts) == 4 else _mask_middle(v, 2, 0)
    return _mask_middle(v, 3, 2)


def masked_sample(df: pd.DataFrame, finding: PiiFinding) -> str:
    s = df[finding.column].dropna()
    return mask_value(s.iloc[0], finding.category) if len(s) else "—"


def profile_summary(prof: DatasetProfile, pii_count: int) -> tuple[str, str]:
    """(seviye, cümle). seviye: 'ok' | 'warn'."""
    parts = []
    if prof.overall_missing_pct < 0.05:
        parts.append(f"Veri genel olarak dolu (boş hücre oranı %{prof.overall_missing_pct * 100:.1f})")
    else:
        parts.append(f"Boş hücre oranı %{prof.overall_missing_pct * 100:.1f}, dikkat edilmeli")
    n = len(prof.quality_issues)
    if n:
        parts.append(f"modele girmeden önce bakılması gereken {n} kalite notu var")
    else:
        parts.append("otomatik kalite kontrollerinde uyarı çıkmadı")
    text = ", ".join(parts) + "."
    if pii_count:
        text += f" Ayrıca {pii_count} kolon kişisel veri şüphesi taşıyor (3. adım)."
    return ("warn" if n or pii_count else "ok"), text


def column_status(col, pii_columns: set[str], n_rows: int, threshold: float = 0.20) -> str:
    if col.name in pii_columns:
        return "🔒 Hassas"
    if n_rows and col.missing_count == n_rows:
        return "⚠️ Tamamen boş"
    if col.missing_pct > threshold:
        return "⚠️ Çok boş"
    if n_rows and col.unique_count == 1:
        return "⚠️ Tek değer"
    return "✓ Uygun"


def issue_hint(issue: str) -> str:
    """Kalite notu için kısa 'ne yapmalı' önerisi."""
    if "boş oranı yüksek" in issue:
        return "Boşluk rastgele mi, bir gruba mı yığılıyor? Doldurma, ayrı kategori ya da kolonu çıkarma kararı verilmeli."
    if "tamamen boş" in issue:
        return "Bilgi taşımıyor; eğitim setinden çıkarılabilir."
    if "tek bir değer" in issue:
        return "Model için ayırt edici değil. Ya kapsam tek ülkeyle sınırlı (karta yazılmalı) ya da kolon çıkarılmalı."
    if "tekrar eden satır" in issue:
        return "Aynı kayıt birden fazla sayılırsa model o örneği olduğundan önemli öğrenir; tekilleştirilmeli."
    return ""
