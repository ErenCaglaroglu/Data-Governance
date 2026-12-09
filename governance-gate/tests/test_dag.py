"""DAG yapısı: import hatası yok, task sırası ve kapılar beklendiği gibi."""
import os
from pathlib import Path

import pytest

pytest.importorskip("airflow")
os.environ.setdefault("AIRFLOW__CORE__LOAD_EXAMPLES", "False")


@pytest.fixture(scope="module")
def dag():
    import importlib.util
    path = Path(__file__).resolve().parents[1] / "dags" / "governance_gate.py"
    spec = importlib.util.spec_from_file_location("governance_gate_dag", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)  # import hatası varsa test burada düşer
    return mod.dag_object


def test_task_order(dag):
    order = ["ingest", "anonymize", "data_gate", "train", "model_gate", "register", "human_approval"]
    for up, down in zip(order, order[1:]):
        assert down in dag.get_task(up).downstream_task_ids
    assert {"register", "human_approval"} <= dag.get_task("apply_decision").upstream_task_ids


def test_approval_is_human_in_the_loop(dag):
    t = dag.get_task("human_approval")
    assert type(t).__name__ == "HITLOperator"
    assert t.options == ["Onayla", "Reddet"]


def test_dataset_param(dag):
    assert dag.params["dataset"] == "clean"
