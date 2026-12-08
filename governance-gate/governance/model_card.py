"""Model kartı üretimi (Markdown)."""
from __future__ import annotations

from datetime import date
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined

from .policy import GateResult

TEMPLATE_DIR = Path(__file__).parent / "templates"


def build_model_card(*, model_name: str, version: str, meta: dict, ds_cfg: dict,
                     dataset_sha256: str, data_gate: GateResult, model_gate: GateResult,
                     metrics: dict, policy: dict, risk_level: str,
                     algorithm: str = "LogisticRegression (scikit-learn)",
                     approved_by: str | None = None, approved_at: str | None = None,
                     today: date | None = None) -> str:
    env = Environment(loader=FileSystemLoader(TEMPLATE_DIR), undefined=StrictUndefined,
                      trim_blocks=True, lstrip_blocks=True)
    status = "approved" if approved_by else ("pending_approval" if model_gate.passed else "rejected")
    return env.get_template("model_card.md.j2").render(
        model_name=model_name, version=version, meta=meta, dataset_sha256=dataset_sha256,
        data_gate=data_gate, model_gate=model_gate, metrics=metrics, policy=policy,
        risk_level=risk_level, algorithm=algorithm,
        features=ds_cfg["categorical"] + ds_cfg["numeric"], target=ds_cfg["target"],
        approved_by=approved_by, approved_at=approved_at, status=status,
        today=(today or date.today()).isoformat(),
    )
