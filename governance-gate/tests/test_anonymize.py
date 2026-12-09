import random

import pandas as pd
import pytest

from governance.anonymize import age_band, anonymize, pseudonymize_value
from governance.pii_rules import detect_pii
from governance.policy import evaluate_data_gate, load_yaml
from governance.profiler import profile_dataframe
from pathlib import Path
from tests.synth import make_iban, make_phone, make_tckn

ROOT = Path(__file__).resolve().parents[1]
POLICY = load_yaml(ROOT / "config" / "policy.yaml")
CFG = POLICY["anonymization"]
SALT = "test-tuz"


def _raw(n=60):
    rng = random.Random(3)
    return pd.DataFrame({
        "musteri_id": range(1, n + 1),
        "ad_soyad": [f"Kisi {i}" for i in range(n)],
        "email": [f"k{i}@ornek.com" for i in range(n)],
        "telefon": [make_phone(rng) for _ in range(n)],
        "tckn": [make_tckn(rng) for _ in range(n)],
        "iban": [make_iban(rng) for _ in range(n)],
        "il": ["Ankara"] * n,
        "yas": [rng.randint(18, 80) for _ in range(n)],
        "churn": [i % 2 for i in range(n)],
    })


@pytest.mark.parametrize("age,band", [(18, "18-29"), (29, "18-29"), (30, "30-44"),
                                      (44, "30-44"), (59, "45-59"), (60, "60+"), (17, "<18")])
def test_age_band(age, band):
    assert age_band(age, [18, 30, 45, 60]) == band


def test_pseudonym_is_stable_salted_and_not_reversible_text():
    a = pseudonymize_value("12345678950", SALT)
    assert a == pseudonymize_value("12345678950", SALT)
    assert a != pseudonymize_value("12345678950", "baska-tuz")
    assert "12345678950" not in a and len(a) == 16


def test_anonymize_removes_pii_and_passes_data_gate():
    raw = _raw()
    out, report = anonymize(raw, detect_pii(raw), CFG, SALT)
    assert {"ad_soyad", "email", "telefon", "tckn", "iban", "yas"}.isdisjoint(out.columns)
    assert {"kisi_anahtari", "yas_grubu", "il", "churn"} <= set(out.columns)
    assert out["kisi_anahtari"].nunique() == len(raw)
    assert report.applied and not report.unhandled
    assert detect_pii(out) == []
    meta = {k: "x" for k in POLICY["data_gate"]["required_metadata"]}
    gate = evaluate_data_gate(profile_dataframe(out), detect_pii(out), meta, POLICY)
    assert gate.passed, gate.reasons
    # ham veri değişmedi
    assert "tckn" in raw.columns


def test_unknown_pii_category_is_reported_not_silently_kept():
    raw = _raw()
    cfg = {**CFG, "drop_categories": [c for c in CFG["drop_categories"] if c != "iban"]}
    out, report = anonymize(raw, detect_pii(raw), cfg, SALT)
    assert "iban" in report.unhandled and "iban" in out.columns


def test_empty_salt_rejected():
    raw = _raw()
    with pytest.raises(ValueError):
        anonymize(raw, detect_pii(raw), CFG, "")
