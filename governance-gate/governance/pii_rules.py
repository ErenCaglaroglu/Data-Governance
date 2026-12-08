"""Kural tabanlı kişisel veri (PII) şüphe tespiti.

İki yöntem kullanılır:
1. Kolon adı eşleşmesi (Türkçe ve İngilizce anahtar kelimeler)
2. Örnek değerlerin format kontrolü (regex + TCKN/IBAN kontrol hanesi doğrulaması)

Bu bir kesin tespit aracı değildir; her bulgu kullanıcı onayına sunulur.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, asdict

import pandas as pd

CATEGORY_LABELS = {
    "email": "E-posta",
    "phone": "Telefon",
    "national_id": "TC Kimlik No",
    "iban": "IBAN",
    "person_name": "Ad / Soyad",
    "address": "Adres",
    "birth_date": "Doğum tarihi",
    "ip_address": "IP adresi",
}

# Kolon adında herhangi bir parça (token) olarak geçerse eşleşir
TOKEN_KEYWORDS = {
    "email": {"email", "eposta", "mail", "emailadresi"},
    "phone": {"telefon", "tel", "phone", "gsm", "cep", "mobile", "msisdn", "telno"},
    "national_id": {"tckn", "tckimlik", "kimlikno", "tcno", "ssn", "nationalid"},
    "iban": {"iban"},
    "address": {"adres", "adresi", "evadresi", "address", "sokak", "street", "mahalle", "postakodu", "zipcode"},
    "birth_date": {"dogumtarihi", "dob", "birthdate", "dogum", "birthday"},
    "ip_address": {"ip", "ipadresi", "ipaddress"},
}

# Ad/soyad için token eşleşmesi çok yanlış alarm üretir (ör. product_name),
# bu yüzden normalize edilmiş kolon adının tamamı bu listede olmalı.
EXACT_NAME_COLUMNS = {
    "ad", "adi", "soyad", "soyadi", "adsoyad", "isim", "isimsoyisim", "name",
    "firstname", "lastname", "fullname", "surname", "musteriadi", "customername",
    "musteriadsoyad", "personname",
}

_TR_MAP = str.maketrans("ıİşŞğĞüÜöÖçÇ", "iisSgGuUoOcC")

EMAIL_RE = re.compile(r"^[\w.+-]+@[\w-]+(\.[\w-]+)+$")
PHONE_RE = re.compile(r"^(\+90|0090|90|0)?5\d{9}$")
TCKN_RE = re.compile(r"^[1-9]\d{10}$")
IBAN_RE = re.compile(r"^TR\d{24}$")
IPV4_RE = re.compile(r"^(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})$")


@dataclass
class PiiFinding:
    column: str
    category: str
    label: str
    method: str          # "kolon adı" | "değer formatı" | "kolon adı + değer formatı"
    reason: str
    match_ratio: float | None = None

    def to_dict(self) -> dict:
        return asdict(self)


def _tokens(column_name: str) -> tuple[str, list[str]]:
    # camelCase -> camel_case
    norm = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", str(column_name).translate(_TR_MAP)).lower()
    parts = [p for p in re.split(r"[^a-z0-9]+", norm) if p]
    return "".join(parts), parts


def is_valid_tckn(value: str) -> bool:
    if not TCKN_RE.match(value):
        return False
    d = [int(c) for c in value]
    d10 = ((d[0] + d[2] + d[4] + d[6] + d[8]) * 7 - (d[1] + d[3] + d[5] + d[7])) % 10
    d11 = sum(d[:10]) % 10
    return d[9] == d10 and d[10] == d11


def is_valid_iban_tr(value: str) -> bool:
    v = value.replace(" ", "").upper()
    if not IBAN_RE.match(v):
        return False
    rearranged = v[4:] + v[:4]
    numeric = "".join(str(int(ch, 36)) for ch in rearranged)
    return int(numeric) % 97 == 1


def is_phone_tr(value: str) -> bool:
    v = re.sub(r"[\s\-().]", "", value)
    return bool(PHONE_RE.match(v))


def is_email(value: str) -> bool:
    return bool(EMAIL_RE.match(value.strip()))


def is_ipv4(value: str) -> bool:
    m = IPV4_RE.match(value.strip())
    return bool(m) and all(0 <= int(g) <= 255 for g in m.groups())


VALUE_CHECKS = {
    "email": is_email,
    "phone": is_phone_tr,
    "national_id": is_valid_tckn,
    "iban": is_valid_iban_tr,
    "ip_address": is_ipv4,
}


def match_by_name(column_name: str) -> str | None:
    joined, parts = _tokens(column_name)
    if joined in EXACT_NAME_COLUMNS:
        return "person_name"
    # Önce kolon adının tamamı (ör. "ip_address" -> ipaddress), sonra parçalar
    for category, keywords in TOKEN_KEYWORDS.items():
        if joined in keywords:
            return category
    for category, keywords in TOKEN_KEYWORDS.items():
        if any(p in keywords for p in parts):
            return category
    return None


def _to_strings(series: pd.Series, sample_size: int) -> list[str]:
    s = series.dropna()
    if s.empty:
        return []
    if len(s) > sample_size:
        s = s.sample(sample_size, random_state=0)
    out = []
    for v in s.tolist():
        if isinstance(v, float) and v.is_integer():
            v = int(v)
        out.append(str(v).strip())
    return out


def match_by_values(series: pd.Series, sample_size: int = 200,
                    min_ratio: float = 0.6) -> tuple[str | None, float]:
    values = _to_strings(series, sample_size)
    if not values:
        return None, 0.0
    best_cat, best_ratio = None, 0.0
    for category, check in VALUE_CHECKS.items():
        ratio = sum(1 for v in values if check(v)) / len(values)
        if ratio > best_ratio:
            best_cat, best_ratio = category, ratio
    if best_ratio >= min_ratio:
        return best_cat, round(best_ratio, 3)
    return None, round(best_ratio, 3)


def detect_pii(df: pd.DataFrame, sample_size: int = 200,
               min_ratio: float = 0.6) -> list[PiiFinding]:
    findings: list[PiiFinding] = []
    for col in df.columns:
        name_cat = match_by_name(col)
        value_cat, ratio = match_by_values(df[col], sample_size, min_ratio)

        if name_cat and value_cat and name_cat == value_cat:
            findings.append(PiiFinding(
                column=str(col), category=name_cat, label=CATEGORY_LABELS[name_cat],
                method="kolon adı + değer formatı",
                reason=f"Kolon adı {CATEGORY_LABELS[name_cat].lower()} çağrıştırıyor ve "
                       f"örnek değerlerin %{ratio * 100:.0f}'i bu formata uyuyor.",
                match_ratio=ratio))
        elif value_cat:
            findings.append(PiiFinding(
                column=str(col), category=value_cat, label=CATEGORY_LABELS[value_cat],
                method="değer formatı",
                reason=f"Örnek değerlerin %{ratio * 100:.0f}'i "
                       f"{CATEGORY_LABELS[value_cat].lower()} formatına uyuyor.",
                match_ratio=ratio))
        elif name_cat:
            findings.append(PiiFinding(
                column=str(col), category=name_cat, label=CATEGORY_LABELS[name_cat],
                method="kolon adı",
                reason=f"Kolon adı {CATEGORY_LABELS[name_cat].lower()} çağrıştırıyor.",
                match_ratio=None))
    return findings
