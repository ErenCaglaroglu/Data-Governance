# Test Raporu: Training Dataset Kimlik Kartı

*Tarih: 4 Aralık 2026 · Ortam: Python 3.13, pandas 3.0, Streamlit 1.68*

## Özet

| Kontrol | Sonuç |
|---|---|
| Otomatik testler (pytest) | **168 / 168 geçti** (8 Ara 2026, arayüz v2 sonrası) |
| Uygulama gerçek tarayıcıda çalıştırıldı | Evet, Chrome ile tıklanarak; konsol hatası **0** |
| PII tespit benchmark'ı (34 etiketli kolon) | Precision **%89.5**, recall **%89.5** |
| 1 milyon satır işleme süresi | Profil 0,59 sn + PII 0,25 sn |
| Testlerin yakaladığı hata | 2 (düzeltildi, aşağıda) |

## 1. Otomatik testler

| Dosya | Test | Ne kontrol ediyor |
|---|---|---|
| `test_profiler.py` | 6 | Sayımlar, tip tespiti, boş/sabit kolon, tekrar eden satır, eşik, boş veri |
| `test_pii.py` | 150 | TCKN ve IBAN kontrol hanesi (50'şer üretilmiş geçerli + geçersiz örnekler), telefon formatları, e-posta, IP, 14 kolon adı eşleşmesi, 8 yanlış alarm senaryosu, boş/sayısal kolonlar |
| `test_card.py` | 4 | Kart bölümleri, eksik zorunlu alan uyarısı, JSON geçerliliği, doluluk hesabı |
| `test_app.py` | 4 | Arayüz uçtan uca: boş ekran, örnek veriyle tam akış, form doldurunca kartın güncellenmesi, hassas kolon onayı kaldırılınca karttan düşmesi |

Ek kontrol: rastgele üretilen 5.000 adet 11 haneli sayının yalnızca ~%1'i TCKN kontrol hanesinden geçiyor. Yani sipariş no gibi sayılar TCKN sanılmıyor.

### Testlerin yakaladığı hatalar

1. `ip_address` kolonu **Adres** olarak sınıflanıyordu (kelime parçası "address" önce eşleşiyordu). Düzeltme: önce kolon adının tamamı, sonra parçaları kontrol ediliyor.
2. `ev_adresi` kolonu hiç yakalanmıyordu ("adresi" anahtar kelimesi eksikti). Eklendi.

## 2. Uygulamanın gerçekten çalıştırılması

Streamlit sunucusu başlatıldı, sağlık kontrolü `ok` döndü. Gerçek Chrome ile şu akış tıklanarak yapıldı: boş ekran → "Örnek veriyle dene" → Profil → Hassas veri → Bilgiler → Kart. Tarayıcı konsolunda hata yok. Ekran görüntüleri `screenshots/` klasöründe.

Örnek veride (505 satır, 14 kolon, sentetik) sonuç:
- 5 hassas kolon bulundu: ad_soyad, email, telefon, tckn, iban
- 3 kalite notu: kampanya_kodu %58,8 boş, ulke tek değerli, 5 tekrar eden satır
- Bunların hepsi veriye bilerek konmuştu, hepsi yakalandı.

## 3. PII tespit benchmark'ı

19 PII kolonu + 15 PII olmayan kolon, 300'er satır. Temiz, kirli (%20-30 boş, geçersiz değerler), anlamsız isimli ve yanıltıcı isimli senaryolar var.

**Sonuç:** 17 doğru tespit, 2 kaçırma, 2 yanlış alarm.

| Kategori | Doğru | Yanlış alarm | Kaçırılan |
|---|---|---|---|
| Adres | 1 | 0 | 0 |
| Doğum tarihi | 1 | 0 | 0 |
| E-posta | 3 | 0 | 1 |
| IBAN | 3 | 0 | 0 |
| IP adresi | 2 | 1 | 0 |
| TC Kimlik No | 3 | 0 | 0 |
| Ad / Soyad | 1 | 0 | 1 |
| Telefon | 3 | 1 | 0 |

### Kolon kolon sonuçlar

| Kolon | Senaryo | Gerçek | Tahmin | Yöntem | Sonuç |
|---|---|---|---|---|---|
| email | açık isim, temiz | E-posta | E-posta | kolon adı + değer formatı | ✅ Doğru tespit |
| telefon | açık isim, temiz | Telefon | Telefon | kolon adı + değer formatı | ✅ Doğru tespit |
| tckn | açık isim, temiz | TC Kimlik No | TC Kimlik No | kolon adı + değer formatı | ✅ Doğru tespit |
| iban | açık isim, temiz | IBAN | IBAN | kolon adı + değer formatı | ✅ Doğru tespit |
| ad_soyad | açık isim, temiz | Ad / Soyad | Ad / Soyad | kolon adı | ✅ Doğru tespit |
| ip_address | açık isim, temiz | IP adresi | IP adresi | kolon adı + değer formatı | ✅ Doğru tespit |
| dogum_tarihi | açık isim, temiz | Doğum tarihi | Doğum tarihi | kolon adı | ✅ Doğru tespit |
| ev_adresi | açık isim, temiz | Adres | Adres | kolon adı | ✅ Doğru tespit |
| Musteri_EPosta | kirli: %30 boş, %10 geçersiz | E-posta | E-posta | kolon adı + değer formatı | ✅ Doğru tespit |
| cep_tel | kirli: %20 boş, %20 geçersiz | Telefon | Telefon | kolon adı + değer formatı | ✅ Doğru tespit |
| tc_kimlik | kirli: sayısal, %25 boş | TC Kimlik No | TC Kimlik No | kolon adı + değer formatı | ✅ Doğru tespit |
| IBAN No | boşluklu IBAN, %10 boş | IBAN | IBAN | kolon adı | ✅ Doğru tespit |
| col_7 | anlamsız isim | E-posta | E-posta | değer formatı | ✅ Doğru tespit |
| iletisim | anlamsız isim | Telefon | Telefon | değer formatı | ✅ Doğru tespit |
| ref_no | anlamsız isim | TC Kimlik No | TC Kimlik No | değer formatı | ✅ Doğru tespit |
| hesap | anlamsız isim | IBAN | IBAN | değer formatı | ✅ Doğru tespit |
| kaynak | anlamsız isim | IP adresi | IP adresi | değer formatı | ✅ Doğru tespit |
| musteri | anlamsız isim (ad soyad değerleri) | Ad / Soyad | — | — | ❌ Kaçırıldı |
| aciklama_karisik | serbest metin içinde kısmi e-posta | E-posta | — | — | ❌ Kaçırıldı |
| musteri_id | PII değil: sıra no | — | — | — | ✅ Doğru (PII yok) |
| siparis_no | PII değil: 11 haneli rastgele sayı | — | — | — | ✅ Doğru (PII yok) |
| product_name | PII değil | — | — | — | ✅ Doğru (PII yok) |
| urun_adi | PII değil | — | — | — | ✅ Doğru (PII yok) |
| adet | PII değil | — | — | — | ✅ Doğru (PII yok) |
| aylik_ucret | PII değil | — | — | — | ✅ Doğru (PII yok) |
| kayit_tarihi | PII değil: tarih | — | — | — | ✅ Doğru (PII yok) |
| il | PII değil | — | — | — | ✅ Doğru (PII yok) |
| segment | PII değil | — | — | — | ✅ Doğru (PII yok) |
| churn | PII değil | — | — | — | ✅ Doğru (PII yok) |
| versiyon | PII değil: 4 parçalı versiyon numarası | — | IP adresi | değer formatı | ❌ Yanlış alarm |
| tel_kablo_uzunlugu_m | PII değil: yanıltıcı isim | — | Telefon | kolon adı | ❌ Yanlış alarm |
| posta_kutusu_kapasitesi | PII değil | — | — | — | ✅ Doğru (PII yok) |
| ship_date | PII değil | — | — | — | ✅ Doğru (PII yok) |
| fatura_tutari | PII değil | — | — | — | ✅ Doğru (PII yok) |

### Hataların yorumu

- **musteri (ad soyad değerleri) kaçırıldı:** Araç isimleri değerden tanımıyor, sadece kolon adından buluyor. Bilinen sınır.
- **aciklama_karisik kaçırıldı:** Serbest metinde e-posta oranı %60 eşiğinin altında kaldı. Eşik düşürülürse yakalanır ama yanlış alarm artar.
- **versiyon → IP adresi yanlış alarmı:** "1.2.3.4" biçimindeki versiyon numaraları IP formatına uyuyor.
- **tel_kablo_uzunlugu_m → Telefon yanlış alarmı:** "tel" kelimesi kolon adından eşleşiyor.

Bunlar için kuralları bilerek ayarlamadım; benchmark'a göre ayar yapmak sonuçları olduğundan iyi gösterirdi.

**Not:** Benchmark sentetik ve benim hazırladığım bir set. Gerçek kurum verisinde sonuçlar farklı olabilir. Asıl güvence, her bulgunun kullanıcı onayına sunulması.

## 4. Performans

| Satır | Profil | PII tespiti |
|---|---|---|
| 505 | 0,01 sn | 0,01 sn |
| 100.000 | 0,06 sn | 0,03 sn |
| 1.000.000 | 0,59 sn | 0,25 sn |

PII tespiti kolon başına en fazla 200 örnek değere bakıyor, bu yüzden hızlı. Tarayıcıdan yükleme limiti Streamlit varsayılanı olan 200 MB.
