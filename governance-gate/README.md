# Governance Gate: Airflow + MLflow ile eğitim pipeline'ında AI governance

Bir modelin üretime giden yolunda iki otomatik kapı ve bir insan onayı var:

1. **Veri kapısı:** Eğitim verisi profillenir, kişisel veri (PII) ve kalite kontrolünden geçer. TCKN, IBAN, e-posta gibi kolonlar varsa pipeline burada durur.
2. **Model kapısı:** Performans (ROC AUC) ve basit bir adalet metriği (yaş grupları arası pozitif tahmin oranı farkı) eşiklerle karşılaştırılır.
3. **İnsan onayı:** Airflow'un Human-in-the-loop operatörü pipeline'ı durdurur ve bir insandan karar ister. Sadece onaylanan sürüm MLflow'da `@champion` olur.

Her adımın sonucu MLflow'a yazılır: dataset kartı, model kartı, kapı sonuçları, zorunlu etiketler ve onaylayan kişi. Engellenen denemeler de silinmez; denetim kaydının parçasıdır.

![Airflow DAG](screenshots/01_airflow_dag.png)

## Hızlı başlangıç

Gereken tek şey Docker Desktop. Windows için adım adım anlatım: [CALISTIRMA.md](CALISTIRMA.md).

```bash
docker compose up -d --build        # ilk seferde imaj kurulumu birkaç dakika sürer
python scripts/run_scenarios.py     # üç senaryoyu tetikler
```

- Airflow: http://localhost:8080 (kullanıcı `admin`, şifre `admin`)
- MLflow: http://localhost:5000

Üçüncü senaryo onay bekler: Airflow'da `governance_gate` > `3_temiz_veri` > `human_approval` > **Gerekli işlem** sekmesinden bir not yazıp **Onayla**'ya basın.

## Power BI panosu

Sonuçlar teknik olmayan okuyucular için iki sayfalık bir Power BI raporuna dönüşür: üst yönetim için yönetişim panosu, iş birimleri için müşteri kaybı riski.

- `scripts/export_powerbi.py` MLflow kayıtlarını `powerbi_data/` altına beş CSV olarak yazar (kişisel veri içermez).
- `scripts/build_powerbi_project.py` bu CSV'lerden hazır bir Power BI projesi (`powerbi/GovernancePanosu.pbip`) üretir. Power BI Desktop ile açıp **Yenile**'ye basmak yeterli. CSV yolları mutlak yazıldığı için kendi bilgisayarında bu betiği bir kez çalıştır.
- Elle kurmak isteyenler için adım adım rehber: [POWERBI.md](POWERBI.md).

![Power BI yönetişim panosu](screenshots/09_powerbi_yonetisim.png)

![Power BI müşteri kaybı riski](screenshots/10_powerbi_musteri_riski.png)

## Senaryolar

| Çalıştırma | Veri | Sonuç |
|---|---|---|
| `1_pii_ham_veri` | Ham CRM çıktısı (ad soyad, e-posta, telefon, TCKN, IBAN) | Veri kapısında durur, 5 PII kolonu listelenir |
| `2_yas_ozellikli` | Temiz veri, yaş grubu modele özellik olarak giriyor | Model kapısında durur: parity gap 0,152 > 0,15 |
| `3_temiz_veri` | Temiz veri, yaş grubu sadece adalet ölçümünde | İki kapıdan geçer, onaydan sonra `@champion` |
| `4_pii_anonimlestirilmis` | 1. senaryodaki ham veri, `anonymize: true` | Önce anonimleştirilir (ad, e-posta, telefon, IBAN silinir; TCKN tuzlu SHA-256 ile takma ada çevrilir; yaş aralığa dönüşür), sonra iki kapıdan geçip onay bekler |

İkinci senaryodaki düzeltme bilinçli bir governance kararıdır: yaş grubu modelden çıkarılır ama adaleti ölçmek için veride tutulur. Fark eşiğe çok yakın (0,152); veri sentetik ve eşikler örnek amaçlıdır.

## DAG

```
ingest -> anonymize -> data_gate -> train -> model_gate -> register -> human_approval -> apply_decision
```

| Task | Ne yapar | MLflow'a yazdığı |
|---|---|---|
| `ingest` | Dosyanın SHA-256 parmak izini alır, run açar | `dataset_sha256`, `data_owner`, Airflow run id |
| `anonymize` | Veri setinde `anonymize: true` ise PII'yi politikaya göre temizler, temiz kopyayla devam eder | `anonymization_report.md/json`, `anonymized_columns`, ham ve temiz dosyanın SHA-256'sı |
| `data_gate` | Profil + PII + kalite + zorunlu metadata | `dataset_card.md/json`, `data_gate.json`, `pii_columns` |
| `train` | Lojistik regresyon eğitir | `log_input` ile dataset lineage, parametreler, model |
| `model_gate` | AUC ve parity gap | metrikler, `model_gate.json` |
| `register` | Registry'ye sürüm yazar | zorunlu etiketler, model kartı (sürüm açıklaması) |
| `human_approval` | İnsan kararı + not | — |
| `apply_decision` | Onay: `@champion` taşır. Red: kaydeder | `approved_by`, `approved_at`, `approval_comment`, `replaced_version` |

`governance/registry.py`, zorunlu etiketlerden biri eksikse, bir kapı geçilmemişse veya onaylayan kişi yoksa terfiyi reddeder. Takma ad elle değil bu kuralla taşınır.

## Politika

Eşikler kodda değil `config/policy.yaml` içinde. Eşik değişikliği bir commit olarak görünür.

```yaml
data_gate:
  blocked_pii_categories: [national_id, iban, email, phone, person_name, address, ip_address]
  max_overall_missing_pct: 0.05
  max_duplicate_rows: 0
model_gate:
  min_roc_auc: 0.70
  max_parity_gap: 0.15
registry:
  required_tags: [data_owner, dataset_sha256, pii_check, data_gate, model_gate, risk_level, intended_use]
```

## Yapı

| Yol | Görev |
|---|---|
| `dags/governance_gate.py` | Airflow 3 DAG'ı |
| `governance/profiler.py`, `pii_rules.py`, `insights.py`, `card.py` | Önceki projeden ([dataset-card](../dataset-card)) taşınan profil, PII ve dataset kartı modülleri |
| `governance/policy.py` | Kapı kararları (saf fonksiyonlar) |
| `governance/training.py` | Eğitim, değerlendirme, parity gap |
| `governance/registry.py` | MLflow registry terfi kuralları |
| `governance/model_card.py` | Model kartı |
| `config/` | Politika ve veri seti metadata'sı (dataset kartındaki formun yerini aldı) |
| `scripts/make_data.py` | Sentetik veri üretimi |
| `scripts/run_scenarios.py` | Senaryoları REST API ile tetikleme |

## Testler

```bash
pip install "apache-airflow==3.4.0" "mlflow==3.18.0" scikit-learn pyyaml pytest
python -m pytest -q        # 183 test
```

Registry testleri geçici bir SQLite MLflow deposunda uçtan uca çalışır (terfi, eksik etiket, red, champion değişimi).

## Sınırlar

- Veri tamamen sentetiktir; gerçek kişi verisi yoktur.
- PII tespiti kural tabanlıdır, kesin sonuç vermez.
- Parity gap tek bir adalet ölçüsüdür; bir modelin adil olduğunu tek başına göstermez.
- Yerel demo ortamıdır: tek kullanıcı, SQLite, varsayılan şifre. Üretimde Postgres, gerçek kimlik doğrulama ve rol bazlı yetki gerekir.
- Kartlar bir uyum (compliance) değerlendirmesi değildir; EU AI Act ve Model Cards / Datasheets for Datasets'teki soruları sormayı kolaylaştırır.

## Sürümler

Airflow 3.4.0, MLflow 3.18.0, Python 3.13 (Docker imajında Airflow'un varsayılan Python'u).
