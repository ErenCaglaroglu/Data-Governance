"""Power BI / raporlama için düz tablolar.

MLflow'daki çalıştırma ve model sürümü kayıtlarını, teknik olmayan birinin de okuyabileceği
satır-sütun tablolarına çevirir. Saf fonksiyonlardır (MLflow'a bağlanmaz), birim testleriyle
doğrulanır; MLflow'dan okuma scripts/export_powerbi.py içindedir.
"""
from __future__ import annotations

from datetime import datetime, timezone

STATUS_TR = {
    "blocked_at_data_gate": "Veri kapısında durdu",
    "blocked_at_model_gate": "Model kapısında durdu",
    "pending_approval": "Onay bekliyor",
    "champion": "Onaylandı",
    "rejected_by_reviewer": "Reddedildi",
    "running": "Çalışıyor",
}

RISK_BANDS = [(0.30, "Düşük"), (0.60, "Orta"), (1.01, "Yüksek")]


def _ts(ms) -> str:
    if not ms:
        return ""
    return datetime.fromtimestamp(int(ms) / 1000, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def _f(v):
    try:
        return round(float(v), 4)
    except (TypeError, ValueError):
        return None


def run_row(run_id: str, run_name: str, start_ms, end_ms, mlflow_status: str,
            tags: dict, metrics: dict, data_gate: dict | None,
            model_gate: dict | None) -> dict:
    """Bir pipeline çalıştırması = bir satır."""
    status = tags.get("governance_status", "")
    reasons = []
    stage = ""
    if data_gate and not data_gate.get("passed", True):
        stage, reasons = "Veri kapısı", data_gate.get("reasons", [])
    elif model_gate and not model_gate.get("passed", True):
        stage, reasons = "Model kapısı", model_gate.get("reasons", [])
    pii = [c for c in tags.get("pii_columns", "").split(",") if c and c != "-"]
    anon = [c for c in tags.get("anonymized_columns", "").split(",") if c and c != "-"]
    return {
        "run_id": run_id,
        "calistirma": run_name,
        "veri_seti": tags.get("dataset", ""),
        "baslangic_utc": _ts(start_ms),
        "bitis_utc": _ts(end_ms),
        "mlflow_durumu": mlflow_status,
        "yonetisim_durumu": STATUS_TR.get(status, status),
        "sonuc": "Durduruldu" if stage else ("Geçti" if tags.get("model_gate") == "passed" else "Devam ediyor"),
        "durdugu_kapi": stage,
        "durdurma_sebebi": " | ".join(reasons),
        "veri_kapisi": tags.get("data_gate", ""),
        "model_kapisi": tags.get("model_gate", ""),
        "pii_kolon_sayisi": len(pii),
        "pii_kolonlari": ", ".join(pii),
        "anonimlestirme": "Evet" if tags.get("anonymization") == "applied" else "Hayır",
        "anonimlestirilen_kolonlar": ", ".join(anon),
        "satir_sayisi": int(metrics["data.n_rows"]) if "data.n_rows" in metrics else None,
        "roc_auc": _f(metrics.get("roc_auc")),
        "dogruluk": _f(metrics.get("accuracy")),
        "f1": _f(metrics.get("f1")),
        "adalet_farki": _f(metrics.get("parity_gap")),
        "model_surumu": tags.get("registered_version", ""),
        "onaylayan": tags.get("approved_by", ""),
    }


def pii_rows(run_id: str, dataset: str, tags: dict) -> list[dict]:
    anon = set(c for c in tags.get("anonymized_columns", "").split(",") if c and c != "-")
    return [{"run_id": run_id, "veri_seti": dataset, "kolon": c,
             "anonimlestirildi": "Evet" if c in anon else "Hayır"}
            for c in tags.get("pii_columns", "").split(",") if c and c != "-"] + \
           [{"run_id": run_id, "veri_seti": dataset, "kolon": c, "anonimlestirildi": "Evet"}
            for c in sorted(anon) if c not in tags.get("pii_columns", "").split(",")]


def version_row(version: str, created_ms, tags: dict, champion_version: str | None) -> dict:
    return {
        "model_surumu": str(version),
        "olusturulma_utc": _ts(created_ms),
        "veri_seti": tags.get("dataset", ""),
        "anonimlestirme": "Evet" if tags.get("anonymization") == "applied" else "Hayır",
        "risk_seviyesi": tags.get("risk_level", ""),
        "roc_auc": _f(tags.get("roc_auc")),
        "adalet_farki": _f(tags.get("parity_gap")),
        "onay_durumu": tags.get("validation_status", ""),
        "onaylayan": tags.get("approved_by", ""),
        "onay_zamani": tags.get("approved_at", ""),
        "onay_notu": tags.get("approval_comment", ""),
        "champion_mi": "Evet" if champion_version and str(version) == str(champion_version) else "Hayır",
        "run_id": tags.get("source_run_id", ""),
    }


def fairness_rows(run_id: str, dataset: str, version: str, model_gate: dict | None) -> list[dict]:
    rates = ((model_gate or {}).get("metrics") or {}).get("positive_rate_by_group") or {}
    return [{"run_id": run_id, "veri_seti": dataset, "model_surumu": version,
             "yas_grubu": g, "pozitif_tahmin_orani": _f(r)} for g, r in sorted(rates.items())]


def risk_segment(probability: float) -> str:
    for upper, label in RISK_BANDS:
        if probability < upper:
            return label
    return RISK_BANDS[-1][1]
