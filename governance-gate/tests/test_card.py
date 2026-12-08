import json
from datetime import date

import pandas as pd

from governance.card import FORM_FIELDS, build_card_json, build_card_markdown, completeness
from governance.pii_rules import detect_pii
from governance.profiler import profile_dataframe

DF = pd.DataFrame({"email": ["a@x.com", "b@x.com", None], "yas": [30, 40, 50]})
META = {"dataset_name": "Test seti", "owner": "Ekip A", "source_system": "crm.t",
        "intended_use": "Churn modeli"}


def test_completeness():
    c = completeness(META)
    assert c["filled"] == 4 and c["total"] == len(FORM_FIELDS) and c["missing_required"] == []
    c2 = completeness({})
    assert c2["filled"] == 0 and len(c2["missing_required"]) == 4
    assert completeness({"owner": "   "})["filled"] == 0


def test_markdown_contains_sections():
    md = build_card_markdown(META, profile_dataframe(DF), detect_pii(DF), today=date(2026, 12, 5))
    for h in ["# Training Dataset Kimlik Kartı: Test seti", "## 1. Kimlik", "## 4. İçerik profili",
              "## 5. Hassas veri", "## 6. Kalite notları", "2026-12-05"]:
        assert h in md
    assert "| email | E-posta |" in md
    assert "Ekip A" in md
    assert "Eksik zorunlu alanlar" not in md


def test_markdown_flags_missing_required_and_placeholders():
    md = build_card_markdown({}, profile_dataframe(DF), [])
    assert "Eksik zorunlu alanlar" in md
    assert "Onaylanmış hassas kolon yok." in md
    assert "| Data owner | — |" in md


def test_json_is_valid_and_complete():
    js = json.loads(build_card_json(META, profile_dataframe(DF), detect_pii(DF)))
    assert js["metadata"]["dataset_name"] == "Test seti"
    assert js["profile"]["n_rows"] == 3
    assert js["sensitive_columns"][0]["category"] == "email"
    assert js["completeness"]["filled"] == 4
