"""Tamamen sentetik örnek veri üretir (gerçek kişi verisi içermez)."""
import random
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tests.synth import make_tckn, make_iban, make_phone  # noqa: E402

random.seed(42)
ADLAR = ["Ayşe", "Mehmet", "Zeynep", "Can", "Elif", "Mert", "Deniz", "Ece", "Burak", "Selin"]
SOYADLAR = ["Yılmaz", "Kaya", "Demir", "Şahin", "Çelik", "Arslan", "Koç", "Aydın"]
ILLER = ["İstanbul", "Ankara", "İzmir", "Bursa", "Antalya", "Konya"]

rows = []
for i in range(1, 501):
    ad, soyad = random.choice(ADLAR), random.choice(SOYADLAR)
    rows.append({
        "musteri_id": 100000 + i,
        "ad_soyad": f"{ad} {soyad}",
        "email": f"{ad.lower().translate(str.maketrans('şçöüığ','scouig'))}.{i}@ornek.com",
        "telefon": make_phone(random),
        "tckn": make_tckn(random),
        "il": random.choice(ILLER),
        "yas": random.randint(18, 75),
        "abonelik_suresi_ay": random.randint(1, 72),
        "aylik_ucret": round(random.uniform(99, 899), 2),
        "iban": make_iban(random),
        "kayit_tarihi": f"20{random.randint(19, 25)}-{random.randint(1, 12):02d}-{random.randint(1, 28):02d}",
        "kampanya_kodu": random.choice([None, None, None, "KIS25", "YAZ24"]),
        "ulke": "TR",
        "churn": random.choice([0, 0, 0, 1]),
    })
df = pd.DataFrame(rows)
df = pd.concat([df, df.head(5)], ignore_index=True)  # 5 tekrar eden satır
out = Path(__file__).resolve().parents[1] / "sample_data" / "musteri_churn_sentetik.csv"
df.to_csv(out, index=False)
print(out, df.shape)
