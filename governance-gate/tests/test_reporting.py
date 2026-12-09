from governance.reporting import fairness_rows, pii_rows, risk_segment, run_row, version_row


def test_blocked_run_row_explains_reason():
    row = run_row("r1", "with_pii-1", 1796824746741, 1796824750000, "FAILED",
                  {"dataset": "with_pii", "governance_status": "blocked_at_data_gate",
                   "data_gate": "blocked", "pii_columns": "ad_soyad,email,tckn"},
                  {"data.n_rows": 2000.0},
                  {"passed": False, "reasons": ["PII: 'tckn' kolonu TC Kimlik No içeriyor"]}, None)
    assert row["sonuc"] == "Durduruldu" and row["durdugu_kapi"] == "Veri kapısı"
    assert "tckn" in row["durdurma_sebebi"]
    assert row["pii_kolon_sayisi"] == 3 and row["yonetisim_durumu"] == "Veri kapısında durdu"
    assert row["satir_sayisi"] == 2000 and row["baslangic_utc"].startswith("2026-12-09")


def test_passed_anonymized_run_row():
    row = run_row("r2", "x", None, None, "FINISHED",
                  {"dataset": "with_pii_anonim", "governance_status": "champion", "data_gate": "passed",
                   "model_gate": "passed", "pii_columns": "-", "anonymization": "applied",
                   "anonymized_columns": "ad_soyad,tckn", "registered_version": "3", "approved_by": "admin"},
                  {"roc_auc": 0.76391, "parity_gap": 0.0999},
                  {"passed": True, "reasons": []}, {"passed": True, "reasons": []})
    assert row["sonuc"] == "Geçti" and row["anonimlestirme"] == "Evet"
    assert row["roc_auc"] == 0.7639 and row["onaylayan"] == "admin"
    assert row["pii_kolon_sayisi"] == 0


def test_pii_rows_mark_anonymized_columns():
    rows = pii_rows("r", "d", {"pii_columns": "-", "anonymized_columns": "email,tckn"})
    assert {r["kolon"] for r in rows} == {"email", "tckn"}
    assert all(r["anonimlestirildi"] == "Evet" for r in rows)
    rows = pii_rows("r", "d", {"pii_columns": "email,iban"})
    assert [r["anonimlestirildi"] for r in rows] == ["Hayır", "Hayır"]


def test_version_row_champion_flag():
    tags = {"dataset": "clean", "roc_auc": "0.7639", "validation_status": "approved", "approved_by": "admin"}
    assert version_row("2", 0, tags, "2")["champion_mi"] == "Evet"
    assert version_row("1", 0, tags, "2")["champion_mi"] == "Hayır"
    assert version_row("1", 0, tags, None)["champion_mi"] == "Hayır"


def test_fairness_rows():
    mg = {"metrics": {"positive_rate_by_group": {"60+": 0.22, "18-29": 0.19}}}
    rows = fairness_rows("r", "clean", "1", mg)
    assert [r["yas_grubu"] for r in rows] == ["18-29", "60+"]
    assert fairness_rows("r", "clean", "1", None) == []


def test_risk_segment():
    assert risk_segment(0.1) == "Düşük" and risk_segment(0.45) == "Orta" and risk_segment(0.9) == "Yüksek"
    assert risk_segment(1.0) == "Yüksek"
