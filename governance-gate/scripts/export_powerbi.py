"""MLflow'daki yönetişim kayıtlarını Power BI'ın okuyacağı CSV tablolarına aktarır.

Airflow konteynerinde çalışır (MLflow ve scikit-learn orada kurulu):

    docker compose exec airflow python /opt/governance/scripts/export_powerbi.py

Çıktı: proje klasöründeki powerbi_data/ (konteynerde GOVERNANCE_REPORT_DIR)
  calistirmalar.csv     her pipeline çalıştırması bir satır: kapı kararları, sebep, PII, metrikler
  model_surumleri.csv   registry'deki her sürüm: champion mı, kim ne zaman onayladı
  pii_bulgulari.csv     bulunan / anonimleştirilen her kişisel veri kolonu
  adalet.csv            yaş grubuna göre pozitif tahmin oranı (her çalıştırma için)
  musteri_tahminleri.csv champion modelin müşteri bazında ayrılma olasılığı ve risk segmenti
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pandas as pd

HOME = Path(os.environ.get("GOVERNANCE_HOME", Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(HOME))

from governance.policy import load_yaml  # noqa: E402
from governance.reporting import (fairness_rows, pii_rows, risk_segment, run_row,  # noqa: E402
                                  version_row)

EXPERIMENT = "churn-governance"


def _artifact_json(client, run_id: str, path: str) -> dict | None:
    import tempfile
    try:
        local = client.download_artifacts(run_id, path, tempfile.mkdtemp())
        return json.loads(Path(local).read_text(encoding="utf-8"))
    except Exception:
        return None


def main() -> None:
    import mlflow
    mlflow.set_tracking_uri(os.environ.get("MLFLOW_TRACKING_URI", "http://localhost:5000"))
    client = mlflow.MlflowClient()
    out = Path(os.environ.get("GOVERNANCE_REPORT_DIR", HOME / "powerbi_data"))
    out.mkdir(parents=True, exist_ok=True)
    policy = load_yaml(HOME / "config" / "policy.yaml")
    model_name = policy["registry"]["model_name"]
    alias = policy["registry"]["champion_alias"]

    exp = client.get_experiment_by_name(EXPERIMENT)
    runs = client.search_runs([exp.experiment_id], order_by=["attributes.start_time ASC"]) if exp else []
    run_rows, pii, fair = [], [], []
    for r in runs:
        tags, metrics = r.data.tags, r.data.metrics
        dg = _artifact_json(client, r.info.run_id, "governance/data_gate.json")
        mg = _artifact_json(client, r.info.run_id, "governance/model_gate.json")
        row = run_row(r.info.run_id, r.info.run_name, r.info.start_time, r.info.end_time,
                      r.info.status, tags, metrics, dg, mg)
        run_rows.append(row)
        pii += pii_rows(r.info.run_id, row["veri_seti"], tags)
        fair += fairness_rows(r.info.run_id, row["veri_seti"], row["model_surumu"], mg)

    try:
        champion = str(client.get_model_version_by_alias(model_name, alias).version)
    except Exception:
        champion = None
    versions = []
    try:
        for mv in client.search_model_versions(f"name='{model_name}'"):
            versions.append(version_row(mv.version, mv.creation_timestamp, dict(mv.tags), champion))
    except Exception:
        pass
    versions.sort(key=lambda v: int(v["model_surumu"]))

    # İş görünümü: champion modelin müşteri bazında tahmini
    preds = pd.DataFrame()
    if champion:
        mv = client.get_model_version(model_name, champion)
        ds = mv.tags.get("dataset", "clean")
        ds_cfg = load_yaml(HOME / "config" / "datasets" / f"{ds}.yaml")
        df = pd.read_csv(HOME / "data" / "clean.csv")   # kişisel veri içermeyen müşteri listesi
        model = mlflow.sklearn.load_model(f"models:/{model_name}@{alias}")
        features = ds_cfg["categorical"] + ds_cfg["numeric"]
        proba = model.predict_proba(df[features])[:, 1]
        preds = df[["musteri_id", "il", "yas_grubu", "abonelik_suresi_ay", "aylik_ucret",
                    "sikayet_sayisi", "churn"]].rename(columns={"churn": "gercek_churn"})
        preds["ayrilma_olasiligi"] = proba.round(4)
        preds["risk_segmenti"] = [risk_segment(p) for p in proba]
        preds["model_surumu"] = champion

    tables = {
        "calistirmalar.csv": pd.DataFrame(run_rows),
        "model_surumleri.csv": pd.DataFrame(versions),
        "pii_bulgulari.csv": pd.DataFrame(pii, columns=["run_id", "veri_seti", "kolon", "anonimlestirildi"]),
        "adalet.csv": pd.DataFrame(fair, columns=["run_id", "veri_seti", "model_surumu", "yas_grubu",
                                                  "pozitif_tahmin_orani"]),
        "musteri_tahminleri.csv": preds,
    }
    for name, table in tables.items():
        # utf-8-sig: Excel ve Power BI Türkçe karakterleri doğru okur
        table.to_csv(out / name, index=False, encoding="utf-8-sig")
        print(f"{name}: {len(table)} satır")
    print("Klasör:", out)


if __name__ == "__main__":
    main()
