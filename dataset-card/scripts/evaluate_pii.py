"""PII tespitini etiketli sentetik bir benchmark üzerinde ölçer.

Her kolonun doğru etiketi bilinir (PII kategorisi ya da None). Sonuç:
kolon bazında doğru/yanlış pozitif, kaçırılan, kategori bazında precision/recall.
"""
import json
import random
import sys
from collections import defaultdict
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from pii_rules import CATEGORY_LABELS, detect_pii  # noqa: E402
from tests.synth import make_iban, make_phone, make_tckn  # noqa: E402

N = 300
rng = random.Random(2026)
ADLAR = ["Ayşe", "Mehmet", "Zeynep", "Can", "Elif", "Mert", "Deniz", "Ece"]
SOYADLAR = ["Yılmaz", "Kaya", "Demir", "Şahin", "Çelik", "Arslan"]


def noisy(gen, missing=0.0, invalid=0.0):
    out = []
    for _ in range(N):
        r = rng.random()
        if r < missing:
            out.append(None)
        elif r < missing + invalid:
            out.append(rng.choice(["-", "bilinmiyor", "0", "N/A"]))
        else:
            out.append(gen())
    return out


email = lambda: f"user{rng.randint(1, 99999)}@{rng.choice(['ornek.com', 'mail.com.tr', 'x.org'])}"  # noqa
name = lambda: f"{rng.choice(ADLAR)} {rng.choice(SOYADLAR)}"  # noqa
ip = lambda: ".".join(str(rng.randint(0, 255)) for _ in range(4))  # noqa
tckn = lambda: make_tckn(rng)  # noqa
iban = lambda: make_iban(rng)  # noqa
phone = lambda: make_phone(rng)  # noqa

# (kolon adı, değerler, doğru etiket, senaryo)
CASES = [
    # Açık isimli, temiz PII
    ("email", noisy(email), "email", "açık isim, temiz"),
    ("telefon", noisy(phone), "phone", "açık isim, temiz"),
    ("tckn", noisy(tckn), "national_id", "açık isim, temiz"),
    ("iban", noisy(iban), "iban", "açık isim, temiz"),
    ("ad_soyad", noisy(name), "person_name", "açık isim, temiz"),
    ("ip_address", noisy(ip), "ip_address", "açık isim, temiz"),
    ("dogum_tarihi", noisy(lambda: f"19{rng.randint(50, 99)}-0{rng.randint(1, 9)}-1{rng.randint(0, 9)}"),
     "birth_date", "açık isim, temiz"),
    ("ev_adresi", noisy(lambda: f"{rng.randint(1, 99)}. Sokak No:{rng.randint(1, 40)}"),
     "address", "açık isim, temiz"),
    # Kirli PII (boş + geçersiz değerler)
    ("Musteri_EPosta", noisy(email, 0.3, 0.1), "email", "kirli: %30 boş, %10 geçersiz"),
    ("cep_tel", noisy(phone, 0.2, 0.2), "phone", "kirli: %20 boş, %20 geçersiz"),
    ("tc_kimlik", noisy(lambda: int(make_tckn(rng)), 0.25), "national_id", "kirli: sayısal, %25 boş"),
    ("IBAN No", noisy(lambda: " ".join((v := make_iban(rng))[i:i + 4] for i in range(0, 26, 4)), 0.1),
     "iban", "boşluklu IBAN, %10 boş"),
    # Anlamsız isimli PII (sadece değer formatıyla bulunabilir)
    ("col_7", noisy(email), "email", "anlamsız isim"),
    ("iletisim", noisy(phone), "phone", "anlamsız isim"),
    ("ref_no", noisy(tckn), "national_id", "anlamsız isim"),
    ("hesap", noisy(iban), "iban", "anlamsız isim"),
    ("kaynak", noisy(ip), "ip_address", "anlamsız isim"),
    ("musteri", noisy(name), "person_name", "anlamsız isim (ad soyad değerleri)"),
    ("aciklama_karisik", noisy(lambda: rng.choice([email(), "not yok", "aradı", "geri dönüş"])),
     "email", "serbest metin içinde kısmi e-posta"),
    # PII olmayan kolonlar
    ("musteri_id", list(range(100000, 100000 + N)), None, "PII değil: sıra no"),
    ("siparis_no", [str(rng.randint(10**10, 10**11 - 1)) for _ in range(N)], None,
     "PII değil: 11 haneli rastgele sayı"),
    ("product_name", noisy(lambda: rng.choice(["Modem", "Router", "Fiber Paket"])), None, "PII değil"),
    ("urun_adi", noisy(lambda: rng.choice(["Modem", "Router"])), None, "PII değil"),
    ("adet", noisy(lambda: rng.randint(1, 10)), None, "PII değil"),
    ("aylik_ucret", noisy(lambda: round(rng.uniform(99, 899), 2)), None, "PII değil"),
    ("kayit_tarihi", noisy(lambda: f"2024-0{rng.randint(1, 9)}-1{rng.randint(0, 9)}"), None, "PII değil: tarih"),
    ("il", noisy(lambda: rng.choice(["İstanbul", "Ankara", "İzmir"])), None, "PII değil"),
    ("segment", noisy(lambda: rng.choice(["A", "B", "C"])), None, "PII değil"),
    ("churn", noisy(lambda: rng.randint(0, 1)), None, "PII değil"),
    ("versiyon", noisy(lambda: f"{rng.randint(1, 9)}.{rng.randint(0, 9)}.{rng.randint(0, 9)}.{rng.randint(0, 9)}"),
     None, "PII değil: 4 parçalı versiyon numarası"),
    ("tel_kablo_uzunlugu_m", noisy(lambda: rng.randint(1, 50)), None, "PII değil: yanıltıcı isim"),
    ("posta_kutusu_kapasitesi", noisy(lambda: rng.randint(1, 50)), None, "PII değil"),
    ("ship_date", noisy(lambda: "2024-05-01"), None, "PII değil"),
    ("fatura_tutari", noisy(lambda: rng.randint(100, 10000)), None, "PII değil"),
]


def main():
    df = pd.DataFrame({c[0]: c[1] for c in CASES})
    found = {f.column: f for f in detect_pii(df)}
    rows, per_cat = [], defaultdict(lambda: {"tp": 0, "fp": 0, "fn": 0})
    for col, _, truth, scenario in CASES:
        f = found.get(col)
        pred = f.category if f else None
        if truth and pred == truth:
            outcome = "Doğru tespit"
            per_cat[truth]["tp"] += 1
        elif truth and pred is None:
            outcome = "Kaçırıldı"
            per_cat[truth]["fn"] += 1
        elif truth and pred != truth:
            outcome = "Yanlış kategori"
            per_cat[truth]["fn"] += 1
            per_cat[pred]["fp"] += 1
        elif not truth and pred:
            outcome = "Yanlış alarm"
            per_cat[pred]["fp"] += 1
        else:
            outcome = "Doğru (PII yok)"
        rows.append({"kolon": col, "senaryo": scenario,
                     "gercek": CATEGORY_LABELS.get(truth, "—"),
                     "tahmin": CATEGORY_LABELS.get(pred, "—"),
                     "yontem": f.method if f else "—",
                     "sonuc": outcome})

    tp = sum(v["tp"] for v in per_cat.values())
    fp = sum(v["fp"] for v in per_cat.values())
    fn = sum(v["fn"] for v in per_cat.values())
    summary = {
        "kolon_sayisi": len(CASES),
        "pii_kolon": sum(1 for c in CASES if c[2]),
        "pii_olmayan_kolon": sum(1 for c in CASES if not c[2]),
        "tp": tp, "fp": fp, "fn": fn,
        "precision": round(tp / (tp + fp), 3) if tp + fp else None,
        "recall": round(tp / (tp + fn), 3) if tp + fn else None,
        "kategori": {CATEGORY_LABELS[k]: v for k, v in sorted(per_cat.items())},
    }
    out = {"summary": summary, "rows": rows}
    Path(sys.argv[1] if len(sys.argv) > 1 else "pii_eval.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2))
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    for r in rows:
        if r["sonuc"] not in ("Doğru tespit", "Doğru (PII yok)"):
            print("!!", r)


if __name__ == "__main__":
    main()
