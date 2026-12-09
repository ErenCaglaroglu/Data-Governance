# Power BI ile yönetişim ve iş panosu

Bu rehber, pipeline sonuçlarını teknik olmayan birinin de okuyabileceği iki sayfalık bir Power BI raporuna çevirir:

1. **Yönetişim panosu (üst yönetim):** Kaç model denemesi yapıldı, kaçı neden durduruldu, kişisel veri nerede yakalandı, canlıdaki model hangisi ve kim onayladı.
2. **İş panosu (pazarlama / satış):** Hangi müşteri grubunda ayrılma (churn) riski yüksek.

Power BI modelin kendisine bağlanmaz; pipeline'ın ürettiği **sonuç tablolarını** okur. Süre: 15-20 dakika.

## 1. Tabloları üret (her yeni çalıştırmadan sonra tekrarla)

Proje klasöründe PowerShell aç:

```powershell
docker compose exec airflow python /opt/governance/scripts/export_powerbi.py
```

Proje klasöründeki `powerbi_data` altına beş CSV yazılır:

| Dosya | Ne var | Kim için |
|---|---|---|
| `calistirmalar.csv` | Her pipeline çalıştırması: sonuç (Geçti / Durduruldu), durduğu kapı, sebebi, PII kolonları, anonimleştirme, AUC, adalet farkı, model sürümü, onaylayan | Yönetim |
| `model_surumleri.csv` | Kayıtlı her model sürümü: champion mı, kim ne zaman hangi notla onayladı | Yönetim |
| `pii_bulgulari.csv` | Yakalanan veya anonimleştirilen her kişisel veri kolonu | Yönetim / KVKK |
| `adalet.csv` | Her çalıştırmada yaş grubuna göre pozitif tahmin oranı | Yönetim / risk |
| `musteri_tahminleri.csv` | Champion modelin her müşteri için ayrılma olasılığı ve risk segmenti (Düşük / Orta / Yüksek). Kişisel veri içermez | İş birimleri |

## 2. Power BI'a yükle

1. Power BI Desktop'ı aç, **Boş rapor**'u seç.
2. **Giriş > Veri al > Metin/CSV**. `powerbi_data\calistirmalar.csv` dosyasını seç, **Yükle**'ye bas.
3. Diğer dört CSV için de aynısını yap.
   - Sayılar yanlış görünürse (ör. 0.7639 yerine 7639): **Dosya > Seçenekler ve ayarlar > Seçenekler > Bölgesel ayarlar** altında yerel ayarı **İngilizce (ABD)** yap ve dosyaları yeniden yükle. CSV'lerde ondalık ayırıcı nokta.
4. Sol taraftaki **Model** görünümüne geç ve ilişkileri kontrol et. Power BI çoğunu kendisi kurar, eksik olanı sürükle bırak ile ekle:
   - `calistirmalar[run_id]` → `pii_bulgulari[run_id]` (bire çok)
   - `calistirmalar[run_id]` → `adalet[run_id]` (bire çok)
   - `model_surumleri[model_surumu]` → `musteri_tahminleri[model_surumu]` (bire çok)

Yeni çalıştırmalardan sonra 1. adımdaki komutu çalıştır ve Power BI'da **Giriş > Yenile**'ye bas.

## 3. Ölçüleri ekle (DAX)

`calistirmalar` tablosuna sağ tıkla > **Yeni ölçü**. Her satırı ayrı bir ölçü olarak yapıştır:

```DAX
Toplam Deneme = COUNTROWS(calistirmalar)
Durdurulan = CALCULATE(COUNTROWS(calistirmalar), calistirmalar[sonuc] = "Durduruldu")
Geçen = CALCULATE(COUNTROWS(calistirmalar), calistirmalar[sonuc] = "Geçti")
Durdurma Oranı = DIVIDE([Durdurulan], [Toplam Deneme])
Kişisel Veri Nedeniyle Durdurulan = CALCULATE(COUNTROWS(calistirmalar), calistirmalar[durdugu_kapi] = "Veri kapısı")
Adalet Nedeniyle Durdurulan = CALCULATE(COUNTROWS(calistirmalar), calistirmalar[durdugu_kapi] = "Model kapısı")
Anonimleştirilen Deneme = CALCULATE(COUNTROWS(calistirmalar), calistirmalar[anonimlestirme] = "Evet")
Yakalanan Kişisel Veri Kolonu = COUNTROWS(pii_bulgulari)
Canlıdaki Model = "v" & CALCULATE(MAX(model_surumleri[model_surumu]), model_surumleri[champion_mi] = "Evet")
Canlı Model AUC = CALCULATE(MAX(model_surumleri[roc_auc]), model_surumleri[champion_mi] = "Evet")
Canlı Model Adalet Farkı = CALCULATE(MAX(model_surumleri[adalet_farki]), model_surumleri[champion_mi] = "Evet")
Son Onaylayan = CALCULATE(MAX(model_surumleri[onaylayan]), model_surumleri[champion_mi] = "Evet")
```

`musteri_tahminleri` tablosuna:

```DAX
Müşteri Sayısı = COUNTROWS(musteri_tahminleri)
Ortalama Ayrılma Olasılığı = AVERAGE(musteri_tahminleri[ayrilma_olasiligi])
Yüksek Riskli Müşteri = CALCULATE(COUNTROWS(musteri_tahminleri), musteri_tahminleri[risk_segmenti] = "Yüksek")
Yüksek Risk Oranı = DIVIDE([Yüksek Riskli Müşteri], [Müşteri Sayısı])
Risk Altındaki Aylık Gelir = CALCULATE(SUM(musteri_tahminleri[aylik_ucret]), musteri_tahminleri[risk_segmenti] = "Yüksek")
```

Yüzde olan ölçüleri (`Durdurma Oranı`, `Yüksek Risk Oranı`, `Ortalama Ayrılma Olasılığı`) seçip üst menüden **Biçim: Yüzde** yap.

## 4. Sayfa 1: Yönetişim panosu

Sayfanın adını "Yapay Zeka Yönetişimi" yap. Görselleri şöyle yerleştir:

| Konum | Görsel | Alanlar | Ne anlatır |
|---|---|---|---|
| Üst sıra | 4 adet **Kart** | `Toplam Deneme`, `Durdurulan`, `Anonimleştirilen Deneme`, `Canlıdaki Model` | Tek bakışta özet |
| Sol orta | **Halka grafik** | Gösterge: `sonuc`, Değerler: `Toplam Deneme` | Denemelerin ne kadarı kontrolden geçti |
| Sağ orta | **Kümelenmiş çubuk** | Y ekseni: `durdugu_kapi`, X ekseni: `Durdurulan` | Neden durduruldu: kişisel veri mi, adalet mi |
| Sol alt | **Tablo** | `calistirma`, `veri_seti`, `sonuc`, `durdurma_sebebi`, `anonimlestirme`, `onaylayan` | Denetim kaydı: her denemenin hikâyesi |
| Sağ alt | **Kümelenmiş sütun** | X ekseni: `adalet[yas_grubu]`, Y ekseni: `pozitif_tahmin_orani`, Gösterge: `adalet[veri_seti]` | Yaşa göre adalet: yaş özellikli modelde fark açılıyor |
| En alt | **Tablo** | `model_surumleri`: `model_surumu`, `veri_seti`, `roc_auc`, `adalet_farki`, `onaylayan`, `onay_zamani`, `onay_notu`, `champion_mi` | Kim neyi ne zaman onayladı |

İpuçları:
- Sonuç tablosunda `sonuc` kolonuna **Koşullu biçimlendirme > Arka plan rengi** ver: "Durduruldu" kırmızı, "Geçti" yeşil.
- Üste bir **Metin kutusu** ekle: "Her model canlıya çıkmadan önce kişisel veri, performans ve adalet kontrolünden ve insan onayından geçer."
- `Yakalanan Kişisel Veri Kolonu` kartı KVKK sunumları için iyi bir başlık rakamıdır.

## 5. Sayfa 2: İş panosu

Yeni sayfa ekle, adını "Müşteri Kaybı Riski" yap.

| Konum | Görsel | Alanlar | Ne anlatır |
|---|---|---|---|
| Üst sıra | 4 adet **Kart** | `Müşteri Sayısı`, `Yüksek Riskli Müşteri`, `Yüksek Risk Oranı`, `Risk Altındaki Aylık Gelir` | Sorunun büyüklüğü |
| Sol orta | **Halka grafik** | Gösterge: `risk_segmenti`, Değerler: `Müşteri Sayısı` | Müşterilerin risk dağılımı |
| Sağ orta | **Kümelenmiş çubuk** | Y ekseni: `il`, X ekseni: `Ortalama Ayrılma Olasılığı` | Hangi ilde risk yüksek |
| Sol alt | **Kümelenmiş sütun** | X ekseni: `sikayet_sayisi`, Y ekseni: `Ortalama Ayrılma Olasılığı` | Şikâyet arttıkça risk artıyor mu |
| Sağ alt | **Tablo** | `musteri_id`, `il`, `abonelik_suresi_ay`, `aylik_ucret`, `ayrilma_olasiligi`, `risk_segmenti` (olasılığa göre azalan sırala) | Kampanya için aranacak müşteri listesi |
| Kenar | **Dilimleyici** (2 adet) | `il`, `risk_segmenti` | Kullanıcı kendi filtreler |

Sayfanın altına küçük bir metin kutusu ekle: "Tahminler `Canlıdaki Model` ile üretildi, model yönetişim kontrollerinden geçti ve onaylandı." Bu, iş panosunu yönetişim panosuna bağlar.

## 6. Kaydet ve paylaş

- **Dosya > Farklı kaydet** ile `governance-dashboard.pbix` olarak kaydet.
- Üst yönetime göndermek için: **Dosya > Dışarı aktar > PDF'ye aktar**. Power BI Service hesabın varsa **Yayımla** ile web'de paylaşabilirsin.
- LinkedIn için iki sayfanın ekran görüntüsü yeterli.

## Notlar

- Veriler sentetiktir, eşikler örnek amaçlıdır.
- `musteri_tahminleri.csv` kişisel veri içermeyen müşteri listesinden üretilir (sadece `musteri_id`, il, yaş grubu ve abonelik bilgileri).
- Risk segmentleri: olasılık %30'un altı Düşük, %30-60 Orta, %60 ve üstü Yüksek (`governance/reporting.py` içinde değiştirilebilir).
