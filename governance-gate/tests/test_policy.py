import pandas as pd
import pytest

from governance.pii_rules import detect_pii
from governance.policy import (GateResult, evaluate_data_gate, evaluate_model_gate,
                               load_yaml, missing_required_tags, risk_level)
from governance.profiler import profile_dataframe
from scripts.make_data import generate, to_clean

POLICY = load_yaml("config/policy.yaml")
META = load_yaml("config/datasets/clean.yaml")["metadata"]


@pytest.fixture(scope="module")
def raw():
    return generate(n=300, seed=1)


def gate(df, meta=META):
    return evaluate_data_gate(profile_dataframe(df), detect_pii(df), meta, POLICY)


def test_raw_data_blocked_for_pii(raw):
    r = gate(raw)
    assert not r.passed
    blocked = {reason.split("'")[1] for reason in r.reasons if reason.startswith("PII")}
    assert {"ad_soyad", "email", "telefon", "tckn", "iban"} <= blocked


def test_clean_data_passes(raw):
    r = gate(to_clean(raw))
    assert r.passed, r.reasons
    assert r.metrics["blocked_pii_columns"] == 0


def test_duplicates_block(raw):
    df = to_clean(raw)
    r = gate(pd.concat([df, df.head(3)]))
    assert not r.passed
    assert any("tekrar eden" in x for x in r.reasons)


def test_missing_values_block(raw):
    df = to_clean(raw)
    df.loc[: len(df) // 2, "aylik_ucret"] = None
    assert not gate(df).passed


def test_missing_metadata_blocks(raw):
    r = gate(to_clean(raw), {**META, "owner": ""})
    assert not r.passed
    assert any("owner" in x for x in r.reasons)


def test_model_gate_thresholds():
    ok = evaluate_model_gate({"roc_auc": 0.80, "parity_gap": 0.05}, POLICY)
    low_auc = evaluate_model_gate({"roc_auc": 0.60, "parity_gap": 0.05}, POLICY)
    unfair = evaluate_model_gate({"roc_auc": 0.80, "parity_gap": 0.30}, POLICY)
    assert ok.passed and not low_auc.passed and not unfair.passed
    assert "Adalet" in unfair.reasons[0]


def test_risk_level():
    passed = GateResult("data_gate", True)
    warned = GateResult("data_gate", True, warnings=["x"])
    blocked = GateResult("model_gate", False, reasons=["x"])
    assert risk_level(passed, passed) == "low"
    assert risk_level(warned, passed) == "medium"
    assert risk_level(passed, blocked) == "high"


def test_missing_required_tags():
    tags = {t: "x" for t in POLICY["registry"]["required_tags"]}
    assert missing_required_tags(tags, POLICY) == []
    tags["risk_level"] = " "
    assert missing_required_tags(tags, POLICY) == ["risk_level"]
