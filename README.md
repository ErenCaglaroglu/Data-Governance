# Data Governance'tan AI Governance'a

Veri yönetişimi pratiklerini makine öğrenmesi yaşam döngüsüne taşıyan küçük, çalışan projeler. Tüm veriler sentetiktir.

| Proje | Ne yapıyor | Araçlar |
|---|---|---|
| [governance-gate](governance-gate/) | Eğitim pipeline'ında iki otomatik kapı (veri: PII ve kalite, model: performans ve adalet) ve insan onayı. Sadece onaylanan sürüm MLflow'da `@champion` olur. | Airflow 3, MLflow 3, scikit-learn, Docker |
| [dataset-card](dataset-card/) | CSV'yi profilleyip kişisel veri şüphesi olan kolonları işaretleyen ve eğitim verisi için tek sayfalık kimlik kartı üreten arayüz. Modülleri governance-gate'in veri kapısında kullanılıyor. | Python, pandas, Streamlit, Jinja2 |

Başlangıç noktası: [governance-gate/CALISTIRMA.md](governance-gate/CALISTIRMA.md) (Windows, adım adım).

![governance-gate Airflow görünümü](governance-gate/screenshots/01_airflow_dag.png)
