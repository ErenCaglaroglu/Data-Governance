"""Streamlit arayüzünün uçtan uca testleri (AppTest, tarayıcısız)."""
from pathlib import Path

from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parents[1] / "app.py")


def _md_text(at):
    return "\n".join(m.value for m in at.markdown)


def test_empty_state():
    at = AppTest.from_file(APP, default_timeout=30).run()
    assert not at.exception
    assert any("Başlamak için" in i.value for i in at.info)


def test_sample_button_full_flow():
    at = AppTest.from_file(APP, default_timeout=30).run()
    at.button[0].click().run()
    assert not at.exception
    assert any("505 satır, 14 kolon" in s.value for s in at.success)
    text = _md_text(at)
    assert "Training Dataset Kimlik Kartı" in text
    # 5 hassas kolon bulunmalı (ad_soyad, email, telefon, tckn, iban)
    assert len(at.checkbox) == 5
    # kalite uyarıları
    warnings = " ".join(w.value for w in at.warning)
    assert "kampanya_kodu" in warnings and "5 tekrar eden satır" in warnings
    # zorunlu alanlar boş -> hata
    assert any("Eksik zorunlu alanlar" in e.value for e in at.error)


def test_form_and_pii_toggle_update_card():
    at = AppTest.from_file(APP, default_timeout=30).run()
    at.button[0].click().run()
    at.text_input(key="f_dataset_name").input("Churn v1").run()
    at.text_input(key="f_owner").input("CRM Ekibi").run()
    at.text_input(key="f_source_system").input("crm.musteri").run()
    at.text_area(key="f_intended_use").input("Churn tahmini").run()
    assert not at.error
    card = _md_text(at)
    assert "Kimlik Kartı: Churn v1" in card and "CRM Ekibi" in card
    assert "| iban | IBAN |" in card
    at.checkbox(key="pii_iban").uncheck().run()
    assert "| iban | IBAN |" not in _md_text(at)


def test_demo_query_param():
    at = AppTest.from_file(APP, default_timeout=30)
    at.query_params["demo"] = "1"
    at.run()
    assert not at.exception
    assert "Müşteri churn eğitim seti" in _md_text(at)
