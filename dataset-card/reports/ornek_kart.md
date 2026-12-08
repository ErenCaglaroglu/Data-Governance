# Training Dataset Kimlik Kartı: Müşteri churn eğitim seti (sentetik)

*Oluşturulma: 2026-12-04 · Kart doluluğu: 11/12*

## 1. Kimlik ve sorumluluk

| Alan | Değer |
|---|---|
| Veri seti adı | Müşteri churn eğitim seti (sentetik) |
| Versiyon | v0.1 |
| Data owner | CRM Analitik Ekibi |
| Data steward | Veri Yönetişimi Ofisi |

## 2. Kaynak

| Alan | Değer |
|---|---|
| Kaynak sistem / tablo | crm.musteri, faturalama.abonelik |
| Toplama yöntemi | Aylık batch çekim, sentetik olarak üretildi |
| Kapsadığı tarih aralığı | 2019-01 / 2025-12 |
| Upstream tablolar | crm.musteri → dwh.musteri_ozet |

## 3. Amaç

- **Kullanım amacı (model / use case):** Abonelik iptal (churn) tahmin modeli
- **Uygun olmayan kullanımlar:** Kredi skorlama, bireysel fiyatlandırma

## 4. İçerik profili

- Satır: **505** · Kolon: **14** · Tekrar eden satır: **5** · Genel boş oranı: **%4.2**

| Kolon | Tip | Boş % | Tekil değer |
|---|---|---|---|
| musteri_id | tam sayı | 0.0 | 500 |
| ad_soyad | metin | 0.0 | 80 |
| email | metin | 0.0 | 500 |
| telefon | metin | 0.0 | 500 |
| tckn | tam sayı | 0.0 | 500 |
| il | metin | 0.0 | 6 |
| yas | tam sayı | 0.0 | 58 |
| abonelik_suresi_ay | tam sayı | 0.0 | 72 |
| aylik_ucret | ondalık | 0.0 | 499 |
| iban | metin | 0.0 | 500 |
| kayit_tarihi | metin | 0.0 | 449 |
| kampanya_kodu | metin | 58.8 | 2 |
| ulke | metin | 0.0 | 1 |
| churn | tam sayı | 0.0 | 2 |

## 5. Hassas veri (kural tabanlı tespit, kullanıcı onaylı)

| Kolon | Kategori | Yöntem | Gerekçe |
|---|---|---|---|
| ad_soyad | Ad / Soyad | kolon adı | Kolon adı ad / soyad çağrıştırıyor. |
| email | E-posta | kolon adı + değer formatı | Kolon adı e-posta çağrıştırıyor ve örnek değerlerin %100'i bu formata uyuyor. |
| telefon | Telefon | kolon adı + değer formatı | Kolon adı telefon çağrıştırıyor ve örnek değerlerin %100'i bu formata uyuyor. |
| tckn | TC Kimlik No | kolon adı + değer formatı | Kolon adı tc kimlik no çağrıştırıyor ve örnek değerlerin %100'i bu formata uyuyor. |
| iban | IBAN | kolon adı + değer formatı | Kolon adı iban çağrıştırıyor ve örnek değerlerin %100'i bu formata uyuyor. |

## 6. Kalite notları

- 'kampanya_kodu' kolonunda boş oranı yüksek: %58.8.
- 'ulke' kolonu tek bir değer içeriyor (bilgi taşımıyor olabilir).
- 5 tekrar eden satır var.

## 7. Kısıtlar ve izinler

- **Bilinen kısıtlar / temsil sorunları:** —
- **Lisans / kullanım izni:** Kurum içi kullanım

---
*Bu kart otomatik profil ve kural tabanlı kontrollerle hazırlanmıştır. Bir uyum (compliance) değerlendirmesi değildir.*