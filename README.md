# Data Governance'tan AI Governance'a

Veri yönetişimi pratiklerini makine öğrenmesi yaşam döngüsüne taşıyan küçük, çalışan projeler. Tüm veriler sentetiktir.

![Power BI yönetişim panosu](governance-gate/screenshots/09_powerbi_yonetisim.png)

## Akış

Bir model canlıya çıkmadan önce şu yoldan geçer:

```mermaid
flowchart LR
    A[Ham veri] --> B{Anonimleştirme<br/>gerekli mi?}
    B -- evet --> C[Anonimleştir<br/>sil / takma ad / yaş aralığı]
    B -- hayır --> D
    C --> D{Veri kapısı<br/>PII + kalite}
    D -- durdu --> X[Kayıt: engellendi]
    D -- geçti --> E[Model eğitimi]
    E --> F{Model kapısı<br/>AUC + adalet}
    F -- durdu --> X
    F -- geçti --> G[MLflow kaydı<br/>+ model kartı]
    G --> H{İnsan onayı}
    H -- onay --> I["@champion"]
    H -- red --> X
    I --> J[Power BI panosu]
    X --> J
```

## Senaryoların sonucu

| Senaryo | Ne oldu | Neden |
|---|---|---|
| Kişisel veri içeren ham veri | Veri kapısında durdu | Ad soyad, e-posta, telefon, TCKN ve IBAN kolonları yakalandı |
| Yaşı özellik olarak kullanan model | Model kapısında durdu | Yaş grupları arası tahmin farkı 0,152 > eşik 0,15 |
| Temiz veri | Geçti, onaylandı | İki kapıdan geçti, insan onayıyla `@champion` oldu |
| Aynı ham veri, anonimleştirilerek | Geçti, onaylandı | Kişisel kolonlar eğitimden önce temizlendi, v3 `@champion` |

Engellenen denemeler silinmez, denetim kaydının parçası olarak MLflow'da ve Power BI panosunda görünür.

## Hızlı başlangıç

Gereken tek şey Docker Desktop.

```bash
git clone https://github.com/ErenCaglaroglu/Data-Governance.git
cd Data-Governance/governance-gate
docker compose up -d --build        # ilk seferde 5-15 dakika
python scripts/run_scenarios.py     # dört senaryoyu tetikler
```

Airflow: http://localhost:8080 (admin / admin) · MLflow: http://localhost:5000

Windows için adım adım anlatım: [governance-gate/CALISTIRMA.md](governance-gate/CALISTIRMA.md). Power BI panosu: [governance-gate/POWERBI.md](governance-gate/POWERBI.md).

## Projeler

| Proje | Ne yapıyor | Araçlar |
|---|---|---|
| [governance-gate](governance-gate/) | Eğitim pipeline'ında iki otomatik kapı (veri: PII ve kalite, model: performans ve adalet) ve insan onayı. Kişisel veri içeren ham veri istenirse eğitimden önce anonimleştirilir (KVKK). Sadece onaylanan sürüm MLflow'da `@champion` olur; sonuçlar Power BI panosunda raporlanır. | Airflow 3, MLflow 3, scikit-learn, Docker, Power BI |
| [dataset-card](dataset-card/) | CSV'yi profilleyip kişisel veri şüphesi olan kolonları işaretleyen ve eğitim verisi için tek sayfalık kimlik kartı üreten arayüz. Modülleri governance-gate'in veri kapısında kullanılıyor. | Python, pandas, Streamlit, Jinja2 |
