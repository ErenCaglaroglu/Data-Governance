# Windows'ta adım adım çalıştırma

Toplam süre: ilk seferde 20-30 dakika (çoğu indirme). Sonraki seferlerde 1-2 dakika.

## 1. Docker Desktop'ı kur (bir kere)

1. https://www.docker.com/products/docker-desktop/ adresinden **Docker Desktop for Windows**'u indir ve kur.
2. Kurulumda "Use WSL 2" seçeneği işaretli kalsın. Bilgisayar yeniden başlatma isteyebilir.
3. Docker Desktop'ı aç, sol altta **Engine running** yazana kadar bekle.
4. PowerShell'i aç ve kontrol et:

```powershell
docker --version
docker compose version
```

İki komut da sürüm numarası yazıyorsa hazırsın. Docker Desktop en az 4 GB bellek kullanabilmeli (Settings > Resources).

## 2. Projeyi indir

**GitHub'dan:**

```powershell
cd $HOME\Documents
git clone https://github.com/ErenCaglaroglu/Data-Governance.git
cd Data-Governance\governance-gate
```

Git kurulu değilse GitHub sayfasında **Code > Download ZIP** ile indirip çıkarabilirsin.

Sonraki tüm komutlar `governance-gate` klasörünün içinde çalıştırılır.

## 3. Ortamı başlat

```powershell
docker compose up -d --build
```

İlk seferde Airflow imajı indirilip MLflow kurulacağı için 5-15 dakika sürebilir. Bittiğinde durumu kontrol et:

```powershell
docker compose ps
```

İki satır (`airflow`, `mlflow`) **running** olmalı. Airflow'un açılması bir dakika daha sürebilir.

- Airflow: http://localhost:8080 (kullanıcı `admin`, şifre `admin`)
- MLflow: http://localhost:5000

## 4. Senaryoları çalıştır

İki yol var, ikisi de aynı sonucu verir.

**A. Tek komutla (Python kuruluysa):**

```powershell
python scripts\run_scenarios.py
```

**B. Arayüzden:** Airflow'da `governance_gate` DAG'ını aç, sağ üstte **Tetikle (Trigger)**'a bas, `dataset` alanından `with_pii`, `clean_with_age`, `clean` veya `with_pii_anonim` seç ve çalıştır. Her biri için tekrarla.

Bir iki dakika sonra:

- `with_pii` çalıştırmasında `data_gate` kırmızı olur. Görevin **Günlükler (Logs)** sekmesinde hangi kolonların PII olduğu yazar.
- `clean_with_age` çalıştırmasında `model_gate` kırmızı olur. Sebep: yaş grupları arası parity gap eşiği aşıyor.
- `clean` çalıştırmasında `human_approval` turuncu kalır ve onay bekler.
- `with_pii_anonim` çalıştırmasında aynı ham veri önce `anonymize` adımında temizlenir (KVKK için), sonra iki kapıdan geçip onay bekler. Yapılanlar MLflow'da run > Artifacts > `governance/anonymization_report.md` içinde.

## 5. Onayı ver

1. `clean` çalıştırmasında `human_approval` görevine tıkla.
2. **Gerekli işlem (Required Actions)** sekmesine geç.
3. `yorum` alanına kısa bir not yaz (zorunlu), **Onayla**'ya bas.
4. `apply_decision` yeşile döner.

## 6. MLflow'da sonucu gör

- http://localhost:5000 > **Experiments** > `churn-governance`: üç çalıştırma, ikisi Failed.
- Engellenen çalıştırmayı aç: **Tags** kısmında `governance_status: blocked_at_data_gate` ve `pii_columns`.
- Başarılı çalıştırmada **Artifacts** > `governance/`: dataset kartı, model kartı, kapı sonuçları.
- Sol menüde **Models** (veya AI Registry) > `churn_model` > **Version 1**: `@champion` takma adı, model kartı ve `approved_by` etiketi.

Ekran görüntülerinde onaylayan senin kullanıcın görünsün istersen `docker-compose.yml` ve `config/airflow_passwords.json` içindeki `admin` adını değiştirip `docker compose up -d` ile yeniden başlat.

## 7. Power BI panosu (isteğe bağlı)

Adım adım anlatım: [POWERBI.md](POWERBI.md). Kısaca:

```powershell
docker compose exec airflow python /opt/governance/scripts/export_powerbi.py
python scriptsuild_powerbi_project.py
```

Sonra `powerbi\GovernancePanosu.pbip` dosyasını Power BI Desktop ile aç ve **Giriş > Yenile**'ye bas.

## Durdurma ve sıfırlama

```powershell
docker compose down        # durdur, veriler kalır
docker compose down -v     # durdur ve tüm çalıştırma geçmişini sil (temiz demo için)
```

## Sık karşılaşılan sorunlar

| Belirti | Çözüm |
|---|---|
| `docker` komutu bulunamadı | Docker Desktop açık değil veya kurulumdan sonra PowerShell yeniden açılmadı |
| localhost:8080 açılmıyor | 1-2 dakika bekle; `docker compose logs airflow` ile hata ara |
| Port kullanımda hatası | 8080 veya 5000'i başka bir program kullanıyor; onu kapat |
| DAG listede yok | `docker compose logs airflow` içinde `governance_gate` için import hatası ara |
| Senaryo betiği `Connection refused` veriyor | Airflow henüz açılmadı; biraz bekleyip tekrar çalıştır |
