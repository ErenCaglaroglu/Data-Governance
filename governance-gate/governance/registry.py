"""MLflow Model Registry üzerinde governance kuralları.

Kural: bir model sürümü ancak zorunlu etiketleri tamsa, iki kapıdan da geçtiyse ve bir insan
onayladıysa champion takma adını alabilir. Takma adı bu modül dışında taşımamak gerekir.
"""
from __future__ import annotations

from datetime import datetime, timezone

from mlflow import MlflowClient
from mlflow.exceptions import MlflowException

from .policy import missing_required_tags


class PromotionBlocked(Exception):
    """Sürüm governance kurallarını karşılamadığı için terfi edilemedi."""


def set_version_tags(client: MlflowClient, name: str, version: str, tags: dict) -> None:
    for k, v in tags.items():
        client.set_model_version_tag(name, version, k, str(v))


def current_champion(client: MlflowClient, name: str, alias: str) -> str | None:
    try:
        return str(client.get_model_version_by_alias(name, alias).version)
    except MlflowException:
        return None


def check_promotable(tags: dict, policy: dict) -> list[str]:
    problems = [f"Zorunlu etiket eksik: {t}" for t in missing_required_tags(tags, policy)]
    if tags.get("data_gate") != "passed":
        problems.append("Veri kapısı geçilmemiş.")
    if tags.get("model_gate") != "passed":
        problems.append("Model kapısı geçilmemiş.")
    return problems


def promote_to_champion(client: MlflowClient, name: str, version: str, approver: str,
                        policy: dict, comment: str = "") -> dict:
    alias = policy["registry"]["champion_alias"]
    mv = client.get_model_version(name, version)
    problems = check_promotable(dict(mv.tags), policy)
    if not approver:
        problems.append("Onaylayan kişi bilgisi yok.")
    if problems:
        client.set_model_version_tag(name, version, "validation_status", "promotion_blocked")
        raise PromotionBlocked("; ".join(problems))

    previous = current_champion(client, name, alias)
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    set_version_tags(client, name, version, {
        "validation_status": "approved",
        "approved_by": approver,
        "approved_at": now,
        "approval_comment": comment or "-",
        "replaced_version": previous or "-",
    })
    client.set_registered_model_alias(name, alias, version)
    return {"version": str(version), "alias": alias, "previous": previous, "approved_at": now}


def record_rejection(client: MlflowClient, name: str, version: str, reviewer: str,
                     comment: str = "") -> None:
    set_version_tags(client, name, version, {
        "validation_status": "rejected",
        "rejected_by": reviewer or "-",
        "rejected_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "approval_comment": comment or "-",
    })
