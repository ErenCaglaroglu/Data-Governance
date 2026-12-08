# Training Dataset Kimlik Kartı

Bir CSV yükle, araç veriyi profillesin ve kişisel veri olabilecek kolonları işaretlesin.
Kaynak, sahip, amaç gibi bilgileri formla ekle, eğitim verisi için tek sayfalık bir
kimlik kartı (Markdown + JSON) indir.

## Çalıştırma

```bash
pip install -r requirements.txt
streamlit run app.py          # http://localhost:8501
# form dolu demo görünümü: http://localhost:8501/?demo=1
```

## Testler

```bash
python -m pytest -q                                  # birim + arayüz testleri
python scripts/evaluate_pii.py reports/pii_eval.json # PII tespit benchmark'ı
```

## Yapı

| Dosya | Görev |
|---|---|
| `profiler.py` | Satır/kolon, tip, boş oranı, tekil sayısı, tekrar eden satır, kalite notları |
| `pii_rules.py` | Kolon adı eşleşmesi + değer formatı (TCKN ve IBAN için kontrol hanesi doğrulaması) |
| `insights.py` | Arayüzdeki yorum katmanı: risk seviyesi, önerilen aksiyon, maskeli örnek, özet cümlesi |
| `card.py`, `templates/card.md.j2` | Kart üretimi ve doluluk hesabı |
| `app.py` | Streamlit arayüzü (5 adım) |
| `sample_data/` | Tamamen sentetik örnek müşteri verisi |

## Sınırlar

- PII tespiti kural tabanlıdır; kesin sonuç vermez, kullanıcı onayına sunulur.
- Ad/soyad yalnızca kolon adından bulunur (değerden ad tanıma yok).
- Kart bir uyum (compliance) değerlendirmesi değildir; EU AI Act Madde 10 ve
  Datasheets for Datasets'teki soruları sormayı kolaylaştırır.
