"""Governance kapıları: policy.yaml eşiklerine göre geç / durdur kararı.

Kararlar saf fonksiyonlardır (Airflow ve MLflow'dan bağımsız), böylece birim testleriyle doğrulanır.
"""
from __future__ import annotations

import hashlib
from dataclasses import asdict, dataclass, field
from pathlib import Path

import yaml

from .pii_rules import PiiFinding
from .profiler import DatasetProfile


@dataclass
class GateResult:
    gate: str
    passed: bool
    reasons: list[str] = field(default_factory=list)   # durdurma sebepleri
    warnings: list[str] = field(default_factory=list)  # durdurmayan uyarılar
    metrics: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return asdict(self)

    @property
    def status(self) -> str:
        return "passed" if self.passed else "blocked"


def load_yaml(path: str | Path) -> dict:
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def file_sha256(path: str | Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def evaluate_data_gate(profile: DatasetProfile, pii: list[PiiFinding],
                       metadata: dict, policy: dict) -> GateResult:
    cfg = policy["data_gate"]
    reasons, warnings = [], []

    blocked = set(cfg.get("blocked_pii_categories", []))
    warn = set(cfg.get("warn_pii_categories", []))
    for f in pii:
        if f.category in blocked:
            reasons.append(f"PII: '{f.column}' kolonu {f.label} içeriyor ({f.method}).")
        elif f.category in warn:
            warnings.append(f"PII uyarısı: '{f.column}' kolonu {f.label} olabilir.")

    max_missing = cfg.get("max_overall_missing_pct")
    if max_missing is not None and profile.overall_missing_pct > max_missing:
        reasons.append(f"Kalite: genel boş oranı %{profile.overall_missing_pct * 100:.1f}, "
                       f"eşik %{max_missing * 100:.1f}.")

    max_dup = cfg.get("max_duplicate_rows")
    if max_dup is not None and profile.duplicate_rows > max_dup:
        reasons.append(f"Kalite: {profile.duplicate_rows} tekrar eden satır var, izin verilen {max_dup}.")

    for key in cfg.get("required_metadata", []):
        if not str(metadata.get(key, "")).strip():
            reasons.append(f"Metadata: '{key}' alanı boş.")

    warnings.extend(profile.quality_issues)

    return GateResult(
        gate="data_gate",
        passed=not reasons,
        reasons=reasons,
        warnings=warnings,
        metrics={
            "n_rows": profile.n_rows,
            "n_cols": profile.n_cols,
            "duplicate_rows": profile.duplicate_rows,
            "overall_missing_pct": profile.overall_missing_pct,
            "pii_columns": len(pii),
            "blocked_pii_columns": sum(1 for f in pii if f.category in blocked),
        },
    )


def evaluate_model_gate(metrics: dict, policy: dict) -> GateResult:
    cfg = policy["model_gate"]
    reasons = []
    auc = metrics["roc_auc"]
    gap = metrics["parity_gap"]
    if auc < cfg["min_roc_auc"]:
        reasons.append(f"Performans: ROC AUC {auc:.3f}, eşik {cfg['min_roc_auc']:.2f}.")
    if gap > cfg["max_parity_gap"]:
        reasons.append(f"Adalet: '{cfg['fairness_group_column']}' grupları arasında pozitif tahmin "
                       f"oranı farkı {gap:.3f}, eşik {cfg['max_parity_gap']:.2f}.")
    return GateResult(gate="model_gate", passed=not reasons, reasons=reasons, metrics=dict(metrics))


def risk_level(data_gate: GateResult, model_gate: GateResult | None = None) -> str:
    """Basit risk sınıflandırması: kapılardan biri durdurduysa high, uyarı varsa medium."""
    if not data_gate.passed or (model_gate is not None and not model_gate.passed):
        return "high"
    if data_gate.warnings:
        return "medium"
    return "low"


def missing_required_tags(tags: dict, policy: dict) -> list[str]:
    required = policy["registry"]["required_tags"]
    return [t for t in required if not str(tags.get(t, "")).strip()]
