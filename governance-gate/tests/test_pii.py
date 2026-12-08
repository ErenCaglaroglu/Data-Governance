import random

import pandas as pd
import pytest

from governance import pii_rules as p
from tests.synth import make_iban, make_phone, make_tckn

RNG = random.Random(7)


@pytest.mark.parametrize("v", [make_tckn(RNG) for _ in range(50)])
def test_generated_tckn_valid(v):
    assert p.is_valid_tckn(v)


@pytest.mark.parametrize("v", ["12345678901", "01234567890", "1234567890", "abcdefghijk", ""])
def test_invalid_tckn(v):
    assert not p.is_valid_tckn(v)


def test_tckn_checksum_rejects_most_random_11_digit_numbers():
    rng = random.Random(1)
    nums = [str(rng.randint(10**10, 10**11 - 1)) for _ in range(5000)]
    rate = sum(p.is_valid_tckn(n) for n in nums) / len(nums)
    assert rate < 0.02  # beklenen ~%1


@pytest.mark.parametrize("v", [make_iban(RNG) for _ in range(50)])
def test_generated_iban_valid(v):
    assert p.is_valid_iban_tr(v)
    spaced = " ".join(v[i:i + 4] for i in range(0, len(v), 4))
    assert p.is_valid_iban_tr(spaced)


@pytest.mark.parametrize("v", ["TR000000000000000000000000", "DE89370400440532013000",
                               "TR12345", "XX330006100519786457841326"])
def test_invalid_iban(v):
    assert not p.is_valid_iban_tr(v)


@pytest.mark.parametrize("v", ["05321234567", "+905321234567", "0532 123 45 67",
                               "(0532) 123-45-67", "5321234567", "00905321234567"])
def test_phone_valid(v):
    assert p.is_phone_tr(v)


@pytest.mark.parametrize("v", ["02121234567", "12345", "053212345", "+4915112345678"])
def test_phone_invalid(v):
    assert not p.is_phone_tr(v)


def test_email_and_ip():
    assert p.is_email("a.b+c@ornek.com.tr")
    assert not p.is_email("a@b")
    assert not p.is_email("ornek.com")
    assert p.is_ipv4("192.168.1.10")
    assert not p.is_ipv4("999.1.1.1")


@pytest.mark.parametrize("col,cat", [
    ("email", "email"), ("Musteri_EPosta", "email"), ("customerEmail", "email"),
    ("cep_tel", "phone"), ("Telefon No", "phone"), ("TCKN", "national_id"),
    ("tc_kimlik", "national_id"), ("IBAN", "iban"), ("Ad Soyad", "person_name"),
    ("first_name", "person_name"), ("müşteri_adı", "person_name"), ("ev_adresi", "address"),
    ("Doğum_Tarihi", "birth_date"), ("ip_address", "ip_address"),
])
def test_name_match(col, cat):
    assert p.match_by_name(col) == cat


@pytest.mark.parametrize("col", ["product_name", "urun_adi", "adet", "kayit_tarihi",
                                 "ship_date", "tip", "aylik_ucret", "segment"])
def test_name_no_false_positive(col):
    assert p.match_by_name(col) is None


def test_value_detection_with_neutral_name():
    df = pd.DataFrame({"col_7": [f"kisi{i}@ornek.com" for i in range(50)]})
    f = p.detect_pii(df)
    assert len(f) == 1 and f[0].category == "email" and f[0].method == "değer formatı"


def test_numeric_tckn_column_detected():
    df = pd.DataFrame({"x": [int(make_tckn(RNG)) for _ in range(40)]})
    assert p.detect_pii(df)[0].category == "national_id"


def test_tckn_with_missing_values_float_column():
    vals = [int(make_tckn(RNG)) for _ in range(30)] + [None] * 10
    df = pd.DataFrame({"kimlik": vals})  # float64'e döner
    assert p.detect_pii(df)[0].category == "national_id"


def test_combined_method_reported():
    df = pd.DataFrame({"telefon": [make_phone(RNG) for _ in range(30)]})
    f = p.detect_pii(df)[0]
    assert f.method == "kolon adı + değer formatı" and f.match_ratio == 1.0


def test_below_ratio_not_flagged():
    vals = ["a@b.com"] * 3 + ["metin"] * 17
    assert p.detect_pii(pd.DataFrame({"aciklama": vals})) == []


def test_clean_dataframe_no_findings():
    df = pd.DataFrame({"yas": range(30), "il": ["Ankara"] * 30, "skor": [0.5] * 30})
    assert p.detect_pii(df) == []


def test_empty_column_safe():
    assert p.detect_pii(pd.DataFrame({"email": [None, None]}))[0].method == "kolon adı"
