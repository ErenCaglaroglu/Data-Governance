"""Yorum katmanı (insights.py) testleri."""
import pandas as pd

from governance.insights import (ACTIONS, column_status, issue_hint, mask_value, masked_sample,
                      profile_summary, risk_level)
from governance.pii_rules import CATEGORY_LABELS, detect_pii
from governance.profiler import profile_dataframe


def test_every_category_has_action_and_risk():
    for cat in CATEGORY_LABELS:
        assert ACTIONS[cat]
        assert risk_level(cat) in {"Yüksek", "Orta"}
    assert risk_level("national_id") == "Yüksek" and risk_level("email") == "Orta"


def test_masking_never_leaks_raw_value():
    cases = {
        "national_id": "11338908340", "iban": "TR857940265423511615594078",
        "email": "mehmet.1@ornek.com", "phone": "+905103413164",
        "person_name": "Mehmet Yılmaz", "ip_address": "192.168.10.24",
    }
    for cat, raw in cases.items():
        masked = mask_value(raw, cat)
        assert masked != raw and "•" in masked
    assert mask_value("mehmet.1@ornek.com", "email") == "m•••@ornek.com"
    assert mask_value("TR857940265423511615594078", "iban").endswith("4078")
    assert mask_value(None, "email") == "—"
    assert mask_value(11338908340.0, "national_id") == "113••••••40"


def test_summary_status_and_hints():
    df = pd.DataFrame({"a": [1, 1, 3, None], "ulke": ["TR"] * 4, "email": ["x@y.com"] * 4})
    prof = profile_dataframe(df)
    pii = detect_pii(df)
    level, text = profile_summary(prof, len(pii))
    assert level == "warn" and "kalite notu" in text
    statuses = {c.name: column_status(c, {f.column for f in pii}, prof.n_rows) for c in prof.columns}
    assert statuses["email"].startswith("🔒") and "boş" in statuses["a"].lower()
    assert statuses["ulke"] == "⚠️ Tek değer"
    for q in prof.quality_issues:
        assert issue_hint(q)
    assert masked_sample(df, pii[0]).startswith("x•••@")


def test_clean_data_summary_ok():
    prof = profile_dataframe(pd.DataFrame({"x": [1, 2, 3], "y": ["a", "b", "c"]}))
    assert profile_summary(prof, 0)[0] == "ok"
