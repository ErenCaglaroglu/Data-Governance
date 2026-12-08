"""Registry kuralları, geçici bir SQLite MLflow deposunda uçtan uca test edilir."""
import mlflow
import pytest
from sklearn.dummy import DummyClassifier

from governance.policy import load_yaml
from governance.registry import (PromotionBlocked, current_champion, promote_to_champion,
                                 record_rejection, set_version_tags)

POLICY = load_yaml("config/policy.yaml")
NAME = POLICY["registry"]["model_name"]
ALIAS = POLICY["registry"]["champion_alias"]


@pytest.fixture()
def client(tmp_path):
    uri = f"sqlite:///{tmp_path}/mlflow.db"
    mlflow.set_tracking_uri(uri)
    mlflow.set_registry_uri(uri)
    mlflow.set_experiment("test")
    yield mlflow.MlflowClient()
    mlflow.set_tracking_uri(None)


def new_version(tags: dict | None = None) -> str:
    with mlflow.start_run():
        info = mlflow.sklearn.log_model(DummyClassifier().fit([[0], [1]], [0, 1]), name="model")
    mv = mlflow.register_model(info.model_uri, NAME)
    if tags:
        set_version_tags(mlflow.MlflowClient(), NAME, mv.version, tags)
    return str(mv.version)


def good_tags():
    t = {k: "x" for k in POLICY["registry"]["required_tags"]}
    t.update(data_gate="passed", model_gate="passed")
    return t


def test_promotion_sets_alias_and_audit_tags(client):
    v = new_version(good_tags())
    res = promote_to_champion(client, NAME, v, "reviewer", POLICY, "ok")
    assert current_champion(client, NAME, ALIAS) == v
    tags = client.get_model_version(NAME, v).tags
    assert tags["validation_status"] == "approved"
    assert tags["approved_by"] == "reviewer"
    assert res["previous"] is None


def test_missing_tags_block_promotion(client):
    tags = good_tags()
    del tags["risk_level"]
    v = new_version(tags)
    with pytest.raises(PromotionBlocked, match="risk_level"):
        promote_to_champion(client, NAME, v, "reviewer", POLICY)
    assert current_champion(client, NAME, ALIAS) is None
    assert client.get_model_version(NAME, v).tags["validation_status"] == "promotion_blocked"


def test_failed_gate_blocks_promotion(client):
    v = new_version({**good_tags(), "model_gate": "blocked"})
    with pytest.raises(PromotionBlocked, match="Model kapısı"):
        promote_to_champion(client, NAME, v, "reviewer", POLICY)


def test_no_approver_blocks_promotion(client):
    v = new_version(good_tags())
    with pytest.raises(PromotionBlocked, match="Onaylayan"):
        promote_to_champion(client, NAME, v, "", POLICY)


def test_new_champion_records_previous(client):
    v1 = new_version(good_tags())
    promote_to_champion(client, NAME, v1, "reviewer", POLICY)
    v2 = new_version(good_tags())
    res = promote_to_champion(client, NAME, v2, "reviewer", POLICY)
    assert res["previous"] == v1
    assert current_champion(client, NAME, ALIAS) == v2
    assert client.get_model_version(NAME, v2).tags["replaced_version"] == v1


def test_rejection_is_recorded(client):
    v = new_version(good_tags())
    record_rejection(client, NAME, v, "reviewer", "parity gap sınırda")
    tags = client.get_model_version(NAME, v).tags
    assert tags["validation_status"] == "rejected"
    assert tags["approval_comment"] == "parity gap sınırda"
    assert current_champion(client, NAME, ALIAS) is None
