"""Governance gate pipeline: veri kapısı -> eğitim -> model kapısı -> kayıt -> insan onayı -> terfi.

Her DAG çalışması tek bir MLflow run'ına yazar. Kapılardan biri durdurursa run FAILED olarak
kapanır ve sebebi hem Airflow log'unda hem MLflow etiketlerinde kalır (engellenen denemeler de
denetim kaydının parçasıdır).
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path

import pendulum
from airflow.exceptions import AirflowFailException, AirflowSkipException
from airflow.providers.standard.operators.hitl import HITLOperator
from airflow.sdk import Param, dag, task

HOME = Path(os.environ.get("GOVERNANCE_HOME", Path(__file__).resolve().parents[1]))
if str(HOME) not in sys.path:
    sys.path.insert(0, str(HOME))

EXPERIMENT = "churn-governance"
POLICY_PATH = HOME / "config" / "policy.yaml"


def _mlflow():
    import mlflow
    mlflow.set_tracking_uri(os.environ.get("MLFLOW_TRACKING_URI", "http://localhost:5000"))
    mlflow.set_experiment(EXPERIMENT)
    return mlflow


def _load(dataset: str):
    import pandas as pd
    from governance.policy import load_yaml
    ds_cfg = load_yaml(HOME / "config" / "datasets" / f"{dataset}.yaml")
    df = pd.read_csv(HOME / ds_cfg["file"])
    return ds_cfg, df, load_yaml(POLICY_PATH)


def _log_text(mlflow, text: str, artifact_file: str) -> None:
    mlflow.log_text(text, artifact_file)


@dag(
    dag_id="governance_gate",
    schedule=None,
    start_date=pendulum.datetime(2026, 12, 1, tz="Europe/Istanbul"),
    catchup=False,
    tags=["governance", "mlflow"],
    params={"dataset": Param("clean", enum=["clean", "clean_with_age", "with_pii"],
                             description="Eğitilecek veri seti")},
    doc_md=__doc__,
)
def governance_gate():

    @task
    def ingest(**context) -> dict:
        """Veriyi oku, parmak izini (SHA-256) al, bu DAG çalışması için MLflow run aç."""
        from governance.policy import file_sha256
        dataset = context["params"]["dataset"]
        ds_cfg, df, _ = _load(dataset)
        sha = file_sha256(HOME / ds_cfg["file"])
        mlflow = _mlflow()
        exp = mlflow.get_experiment_by_name(EXPERIMENT)
        run = mlflow.MlflowClient().create_run(
            exp.experiment_id,
            run_name=f"{dataset}-{context['run_id'][:40]}",
            tags={
                "airflow.dag_id": context["dag"].dag_id,
                "airflow.run_id": context["run_id"],
                "dataset": dataset,
                "dataset_sha256": sha,
                "data_owner": ds_cfg["metadata"]["owner"],
                "governance_status": "running",
            },
        )
        return {"dataset": dataset, "sha256": sha, "n_rows": len(df), "run_id": run.info.run_id}

    @task
    def data_gate(info: dict) -> dict:
        """Governance kapısı 1: profil + PII + kalite + metadata. Geçmezse DAG burada durur."""
        from governance.card import build_card_json, build_card_markdown
        from governance.pii_rules import detect_pii
        from governance.policy import evaluate_data_gate
        from governance.profiler import profile_dataframe

        ds_cfg, df, policy = _load(info["dataset"])
        prof = profile_dataframe(df)
        pii = detect_pii(df)
        meta = ds_cfg["metadata"]
        result = evaluate_data_gate(prof, pii, meta, policy)

        mlflow = _mlflow()
        with mlflow.start_run(run_id=info["run_id"]):
            _log_text(mlflow, build_card_markdown(meta, prof, pii), "governance/dataset_card.md")
            _log_text(mlflow, build_card_json(meta, prof, pii), "governance/dataset_card.json")
            mlflow.log_dict(result.to_dict(), "governance/data_gate.json")
            mlflow.log_metrics({f"data.{k}": v for k, v in result.metrics.items()})
            mlflow.set_tags({
                "data_gate": result.status,
                "pii_check": "no_blocked_pii" if result.metrics["blocked_pii_columns"] == 0
                             else "blocked_pii_found",
                "pii_columns": ",".join(f.column for f in pii) or "-",
            })
            if not result.passed:
                mlflow.set_tag("governance_status", "blocked_at_data_gate")
                mlflow.end_run(status="FAILED")
        for w in result.warnings:
            print("UYARI:", w)
        if not result.passed:
            raise AirflowFailException("Veri kapısı DURDURDU:\n- " + "\n- ".join(result.reasons))
        print("Veri kapısı geçildi.")
        return {**info, "data_gate": result.to_dict()}

    @task
    def train(ctx: dict) -> dict:
        """Modeli eğit; dataset'i, parametreleri ve modeli aynı MLflow run'ına bağla."""
        from governance.training import build_pipeline, split

        ds_cfg, df, _ = _load(ctx["dataset"])
        X_train, X_test, y_train, y_test = split(df, ds_cfg)
        model = build_pipeline(ds_cfg).fit(X_train, y_train)

        mlflow = _mlflow()
        with mlflow.start_run(run_id=ctx["run_id"]):
            dataset = mlflow.data.from_pandas(
                df, source=str(HOME / ds_cfg["file"]), targets=ds_cfg["target"],
                name=f"{ctx['dataset']}@{ctx['sha256'][:12]}")
            mlflow.log_input(dataset, context="training")
            mlflow.log_params({"algorithm": "LogisticRegression", "C": 1.0,
                               "features": ",".join(ds_cfg["categorical"] + ds_cfg["numeric"]),
                               "test_size": 0.25})
            info = mlflow.sklearn.log_model(model, name="model", input_example=X_train.head(5))
        return {**ctx, "model_uri": info.model_uri}

    @task
    def model_gate(ctx: dict) -> dict:
        """Governance kapısı 2: performans + basit adalet metriği."""
        from governance.policy import evaluate_model_gate
        from governance.training import evaluate, split

        ds_cfg, df, policy = _load(ctx["dataset"])
        _, X_test, _, y_test = split(df, ds_cfg)
        mlflow = _mlflow()
        model = mlflow.sklearn.load_model(ctx["model_uri"])
        group_col = policy["model_gate"]["fairness_group_column"]
        groups = df[group_col] if group_col in df.columns else None
        metrics = evaluate(model, X_test, y_test, groups)
        result = evaluate_model_gate(metrics, policy)

        with mlflow.start_run(run_id=ctx["run_id"]):
            mlflow.log_metrics({k: v for k, v in metrics.items() if isinstance(v, (int, float))})
            mlflow.log_dict(result.to_dict(), "governance/model_gate.json")
            mlflow.set_tag("model_gate", result.status)
            if not result.passed:
                mlflow.set_tag("governance_status", "blocked_at_model_gate")
                mlflow.end_run(status="FAILED")
        if not result.passed:
            raise AirflowFailException("Model kapısı DURDURDU:\n- " + "\n- ".join(result.reasons))
        print(json.dumps(metrics, ensure_ascii=False, indent=2))
        return {**ctx, "metrics": metrics, "model_gate": result.to_dict()}

    @task
    def register(ctx: dict) -> dict:
        """Registry'ye yeni sürüm yaz, governance etiketlerini bas, kartları ekle."""
        from governance.model_card import build_model_card
        from governance.policy import GateResult, missing_required_tags, risk_level
        from governance.registry import set_version_tags

        ds_cfg, _, policy = _load(ctx["dataset"])
        name = policy["registry"]["model_name"]
        dg, mg = GateResult(**ctx["data_gate"]), GateResult(**ctx["model_gate"])
        risk = risk_level(dg, mg)

        mlflow = _mlflow()
        client = mlflow.MlflowClient()
        mv = mlflow.register_model(ctx["model_uri"], name)
        meta = ds_cfg["metadata"]
        tags = {
            "data_owner": meta["owner"],
            "dataset": ctx["dataset"],
            "dataset_sha256": ctx["sha256"],
            "pii_check": "no_blocked_pii",
            "data_gate": dg.status,
            "model_gate": mg.status,
            "risk_level": risk,
            "intended_use": meta["intended_use"],
            "roc_auc": ctx["metrics"]["roc_auc"],
            "parity_gap": ctx["metrics"]["parity_gap"],
            "source_run_id": ctx["run_id"],
            "validation_status": "pending_approval",
        }
        set_version_tags(client, name, mv.version, tags)
        missing = missing_required_tags(tags, policy)
        if missing:
            raise AirflowFailException(f"Zorunlu etiketler eksik: {missing}")

        card = build_model_card(model_name=name, version=mv.version, meta=meta, ds_cfg=ds_cfg,
                                dataset_sha256=ctx["sha256"], data_gate=dg, model_gate=mg,
                                metrics=ctx["metrics"], policy=policy, risk_level=risk)
        client.update_model_version(name, mv.version, description=card)
        with mlflow.start_run(run_id=ctx["run_id"]):
            _log_text(mlflow, card, f"governance/model_card_v{mv.version}.md")
            mlflow.set_tags({"registered_version": mv.version,
                             "governance_status": "pending_approval"})
        return {**ctx, "model_name": name, "version": mv.version, "risk_level": risk}

    approval = HITLOperator(
        task_id="human_approval",
        subject="churn_model v{{ ti.xcom_pull(task_ids='register')['version'] }} champion olsun mu?",
        body=(
            "**Veri seti:** {{ ti.xcom_pull(task_ids='register')['dataset'] }}  \n"
            "**ROC AUC:** {{ ti.xcom_pull(task_ids='register')['metrics']['roc_auc'] }}  \n"
            "**Parity gap:** {{ ti.xcom_pull(task_ids='register')['metrics']['parity_gap'] }}  \n"
            "**Risk seviyesi:** {{ ti.xcom_pull(task_ids='register')['risk_level'] }}  \n\n"
            "Model kartı MLflow'da sürüm açıklamasında. Onaylarsanız bu sürüm @champion olur."
        ),
        options=["Onayla", "Reddet"],
        params={"yorum": Param("", type="string", description="Karar notu (denetim kaydına yazılır)")},
    )

    @task
    def apply_decision(ctx: dict, decision: dict) -> dict:
        """Onay geldiyse champion takma adını taşı; red geldiyse kaydet ve dur."""
        from governance.model_card import build_model_card
        from governance.policy import GateResult
        from governance.registry import PromotionBlocked, promote_to_champion, record_rejection

        ds_cfg, _, policy = _load(ctx["dataset"])
        user = decision.get("responded_by_user") or {}
        who = user.get("name") or user.get("id") or ""
        comment = (decision.get("params_input") or {}).get("yorum", "") or ""
        if isinstance(comment, dict):
            comment = comment.get("value", "")
        chosen = (decision.get("chosen_options") or [""])[0]

        mlflow = _mlflow()
        client = mlflow.MlflowClient()
        name, version = ctx["model_name"], ctx["version"]

        if chosen != "Onayla":
            record_rejection(client, name, version, who, comment)
            with mlflow.start_run(run_id=ctx["run_id"]):
                mlflow.set_tag("governance_status", "rejected_by_reviewer")
            raise AirflowSkipException(f"v{version} reddedildi ({who}): {comment}")

        try:
            res = promote_to_champion(client, name, version, who, policy, comment)
        except PromotionBlocked as e:
            raise AirflowFailException(f"Terfi engellendi: {e}") from e

        card = build_model_card(model_name=name, version=version, meta=ds_cfg["metadata"],
                                ds_cfg=ds_cfg, dataset_sha256=ctx["sha256"],
                                data_gate=GateResult(**ctx["data_gate"]),
                                model_gate=GateResult(**ctx["model_gate"]),
                                metrics=ctx["metrics"], policy=policy,
                                risk_level=ctx["risk_level"], approved_by=who,
                                approved_at=res["approved_at"])
        client.update_model_version(name, version, description=card)
        with mlflow.start_run(run_id=ctx["run_id"]):
            _log_text(mlflow, card, f"governance/model_card_v{version}.md")
            mlflow.set_tags({"governance_status": "champion", "approved_by": who})
        print(f"v{version} artık @{res['alias']} (önceki: {res['previous']}).")
        return res

    info = ingest()
    checked = data_gate(info)
    trained = train(checked)
    gated = model_gate(trained)
    registered = register(gated)
    registered >> approval
    apply_decision(registered, approval.output)


dag_object = governance_gate()
