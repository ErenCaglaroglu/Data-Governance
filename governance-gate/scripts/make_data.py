"""İki sentetik veri seti üretir (gerçek kişi verisi içermez).

- data/with_pii.csv : ham CRM çıktısı gibi; ad, e-posta, telefon, TCKN, IBAN kolonları var.
- data/clean.csv    : aynı müşteriler, kişisel kolonlar çıkarılmış ve doğum yılı yaş aralığına çevrilmiş.

Churn etiketi rastgele değil: kısa abonelik, yüksek ücret ve şikayet sayısı churn olasılığını artırır.
Böylece model anlamlı bir AUC üretir ve model kapısı gerçekten bir şeyi ölçer.
"""
import math
import random
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tests.synth import make_iban, make_phone, make_tckn  # noqa: E402

ADLAR = ["Ayşe", "Mehmet", "Zeynep", "Can", "Elif", "Mert", "Deniz", "Ece", "Burak", "Selin"]
SOYADLAR = ["Yılmaz", "Kaya", "Demir", "Şahin", "Çelik", "Arslan", "Koç", "Aydın"]
ILLER = ["İstanbul", "Ankara", "İzmir", "Bursa", "Antalya", "Konya"]
TR = str.maketrans("şçöüığŞÇÖÜİĞ", "scouigSCOUIG")


def age_band(age: int) -> str:
    if age < 30:
        return "18-29"
    if age < 45:
        return "30-44"
    if age < 60:
        return "45-59"
    return "60+"


def generate(n: int = 2000, seed: int = 42) -> pd.DataFrame:
    rng = random.Random(seed)
    rows = []
    for i in range(1, n + 1):
        ad, soyad = rng.choice(ADLAR), rng.choice(SOYADLAR)
        tenure = rng.randint(1, 72)
        fee = round(rng.uniform(99, 899), 2)
        complaints = min(int(rng.expovariate(1.0)), 6)
        age = rng.randint(18, 75)
        z = -1.0 - 0.045 * tenure + 0.0028 * fee + 0.55 * complaints
        churn = int(rng.random() < 1 / (1 + math.exp(-z)))
        rows.append({
            "musteri_id": 100000 + i,
            "ad_soyad": f"{ad} {soyad}",
            "email": f"{ad.lower().translate(TR)}.{i}@ornek.com",
            "telefon": make_phone(rng),
            "tckn": make_tckn(rng),
            "iban": make_iban(rng),
            "il": rng.choice(ILLER),
            "yas": age,
            "abonelik_suresi_ay": tenure,
            "aylik_ucret": fee,
            "sikayet_sayisi": complaints,
            "churn": churn,
        })
    return pd.DataFrame(rows)


def to_clean(df: pd.DataFrame) -> pd.DataFrame:
    out = df.drop(columns=["ad_soyad", "email", "telefon", "tckn", "iban"]).copy()
    out["yas_grubu"] = out.pop("yas").map(age_band)
    return out[["musteri_id", "il", "yas_grubu", "abonelik_suresi_ay", "aylik_ucret",
                "sikayet_sayisi", "churn"]]


if __name__ == "__main__":
    raw = generate()
    (ROOT / "data").mkdir(exist_ok=True)
    raw.to_csv(ROOT / "data" / "with_pii.csv", index=False)
    to_clean(raw).to_csv(ROOT / "data" / "clean.csv", index=False)
    print("with_pii:", raw.shape, "clean:", to_clean(raw).shape, "churn oranı:", round(raw.churn.mean(), 3))
