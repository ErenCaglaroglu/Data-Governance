"""Training Dataset Kimlik Kartı — Streamlit arayüzü."""
from __future__ import annotations

from pathlib import Path

import pandas as pd
import streamlit as st

from card import FORM_FIELDS, REQUIRED_FIELDS, build_card_json, build_card_markdown, completeness
from insights import (ACTIONS, column_status, issue_hint, masked_sample, profile_summary,
                      risk_level)
from pii_rules import detect_pii
from profiler import profile_dataframe

SAMPLE_PATH = Path(__file__).parent / "sample_data" / "musteri_churn_sentetik.csv"
DEMO_METADATA = {
    "dataset_name": "Müşteri churn eğitim seti (sentetik)",
    "version": "v0.1",
    "owner": "CRM Analitik Ekibi",
    "steward": "Veri Yönetişimi Ofisi",
    "source_system": "crm.musteri, faturalama.abonelik",
    "collection_method": "Aylık batch çekim, sentetik olarak üretildi",
    "time_range": "2019-01 / 2025-12",
    "intended_use": "Abonelik iptal (churn) tahmin modeli",
    "out_of_scope_use": "Kredi skorlama, bireysel fiyatlandırma",
    "known_limitations": "",
    "license": "Kurum içi kullanım",
    "upstream": "crm.musteri → dwh.musteri_ozet",
}

# Form alanlarının gruplanması ve yardım metinleri
FORM_GROUPS = [
    ("Kimlik ve sorumluluk", ["dataset_name", "version", "owner", "steward"]),
    ("Kaynak ve kapsam", ["source_system", "upstream", "collection_method", "time_range"]),
    ("Amaç", ["intended_use", "out_of_scope_use"]),
    ("Kısıtlar ve izinler", ["known_limitations", "license"]),
]
FORM_HELP = {
    "owner": "Veri setinin iş tarafındaki sahibi; erişim ve kullanım kararını veren ekip.",
    "steward": "Tanımların, kalitenin ve kuralların takibinden sorumlu kişi/ekip.",
    "source_system": "Verinin çekildiği sistem ve tablolar.",
    "upstream": "Bu veri setini besleyen tablolar (lineage).",
    "intended_use": "Bu veri hangi model / kullanım senaryosu için hazırlandı?",
    "out_of_scope_use": "Bu veriyle yapılmaması gerekenler. Amaç sınırlaması için kritik.",
    "known_limitations": "Temsil sorunları, eksik dönemler, bilinen yanlılıklar.",
}
LONG_FIELDS = {"intended_use", "out_of_scope_use", "known_limitations"}

NAVY, LIGHT, PALE, INK, MUTED = "#0B2545", "#8DB3E2", "#EEF4FB", "#1B2A41", "#5B6B82"
AMBER, RED, GREEN = "#C98A04", "#B03A2E", "#2E7D5B"

st.set_page_config(page_title="Dataset Kimlik Kartı", page_icon="🪪", layout="wide")

st.markdown(f"""
<style>
  .block-container {{ padding-top: 2.6rem; padding-bottom: 2rem; max-width: 1180px; }}
  header[data-testid="stHeader"] {{ background: transparent; }}
  .hero {{ background: linear-gradient(120deg, {NAVY} 0%, #13315C 100%); color: white;
           padding: 24px 30px 20px; border-radius: 14px; margin-bottom: 14px; }}
  .hero h1 {{ color: white; font-size: 1.75rem; margin: 0 0 6px 0; padding: 0; letter-spacing: -.01em; }}
  .hero p {{ color: #C9DAF0; margin: 0 0 14px 0; font-size: 1rem; }}
  .steps {{ display: flex; gap: 8px; flex-wrap: wrap; }}
  .steps span {{ background: rgba(141,179,226,.16); border: 1px solid rgba(141,179,226,.35);
                 color: #E3ECF8; border-radius: 999px; padding: 3px 12px; font-size: .8rem; }}
  .kpi {{ background: {PALE}; border-left: 4px solid {NAVY}; border-radius: 10px;
          padding: 12px 16px; height: 100%; }}
  .kpi .v {{ font-size: 1.65rem; font-weight: 700; color: {NAVY}; line-height: 1.2; }}
  .kpi .l {{ font-size: .86rem; color: {INK}; font-weight: 600; }}
  .kpi .s {{ font-size: .76rem; color: {MUTED}; margin-top: 2px; }}
  .kpi.warn {{ border-left-color: {AMBER}; }}
  .kpi.bad {{ border-left-color: {RED}; }}
  .kpi.good {{ border-left-color: {GREEN}; }}
  .summary {{ border-radius: 10px; padding: 12px 16px; margin: 14px 0 6px; font-size: .95rem;
              background: #FFF8E6; border: 1px solid #F1DDA6; color: #5A4300; }}
  .summary.ok {{ background: #EAF5EF; border-color: #BFE0CD; color: #1F4D37; }}
  .summary b {{ font-weight: 700; }}
  .sec {{ font-weight: 700; color: {NAVY}; font-size: 1.02rem; margin: 6px 0 6px; }}
  .pill {{ display: inline-block; background: {NAVY}; color: white; border-radius: 999px;
           padding: 2px 10px; font-size: .76rem; margin-right: 5px; vertical-align: middle; }}
  .pill.light {{ background: {PALE}; color: {NAVY}; border: 1px solid {LIGHT}; }}
  .pill.high {{ background: #FBE9E7; color: {RED}; border: 1px solid #E8B4AD; }}
  .pill.mid {{ background: #FFF4D6; color: #7A5600; border: 1px solid #EED596; }}
  .pcol {{ font-size: 1.12rem; font-weight: 700; color: {NAVY}; font-family: ui-monospace, Menlo, monospace; }}
  .plabel {{ font-size: .74rem; color: {MUTED}; text-transform: uppercase; letter-spacing: .04em; margin-top: 8px; }}
  .pval {{ font-size: .9rem; color: {INK}; }}
  .mask {{ font-family: ui-monospace, Menlo, monospace; background: #F4F6FA; border-radius: 6px;
           padding: 1px 8px; font-size: .88rem; color: {INK}; }}
  .bar {{ height: 6px; background: #E3EAF4; border-radius: 99px; overflow: hidden; margin-top: 4px; }}
  .bar > div {{ height: 100%; background: {NAVY}; border-radius: 99px; }}
  .hint {{ font-size: .84rem; color: {MUTED}; margin: -6px 0 12px 4px; }}
  .stTabs [data-baseweb="tab-list"] {{ gap: 6px; }}
  .stTabs [data-baseweb="tab"] {{ font-weight: 600; padding: 8px 14px; }}
  .stTabs [aria-selected="true"] {{ color: {NAVY} !important; }}
  .st-key-cardbox h1 {{ font-size: 1.6rem; color: {NAVY}; }}
  .st-key-cardbox h2 {{ font-size: 1.15rem; color: {NAVY}; border-bottom: 1px solid #E3EAF4;
                         padding-bottom: 4px; margin-top: 10px; }}
  .foot {{ color: {MUTED}; font-size: .78rem; text-align: center; margin-top: 26px; }}
</style>
<div class="hero">
  <h1>🪪 Training Dataset Kimlik Kartı</h1>
  <p>Eğitim verisinin nereden geldiğini, kimin sorumluluğunda olduğunu, ne kalitede olduğunu
     ve hangi hassas alanları içerdiğini tek sayfada topla.</p>
  <div class="steps"><span>① Veri yükle</span><span>② Profil ve kalite</span>
    <span>③ Hassas veri tespiti</span><span>④ Sahiplik ve amaç</span><span>⑤ Kimlik kartı</span></div>
</div>
""", unsafe_allow_html=True)


def kpi(col, value, label, sub="", tone=""):
    col.markdown(f'<div class="kpi {tone}"><div class="v">{value}</div>'
                 f'<div class="l">{label}</div>'
                 f'{f"<div class=s>{sub}</div>" if sub else ""}</div>', unsafe_allow_html=True)


def fmt_int(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def load_df(df: pd.DataFrame, name: str):
    st.session_state.df = df
    st.session_state.df_name = name
    st.session_state.profile = profile_dataframe(df)
    st.session_state.pii = detect_pii(df)
    st.session_state.pii_ok = {f.column: True for f in st.session_state.pii}


def footer():
    st.markdown('<div class="foot">Örnek veri tamamen sentetiktir · Tespitler kural tabanlıdır, '
                'son karar kullanıcınındır · Bu kart bir uyum (compliance) değerlendirmesi değildir.'
                '</div>', unsafe_allow_html=True)


ss = st.session_state
if "demo" in st.query_params and "df" not in ss:
    load_df(pd.read_csv(SAMPLE_PATH), SAMPLE_PATH.name)
    for k, v in DEMO_METADATA.items():
        ss[f"f_{k}"] = v

tab_data, tab_profile, tab_pii, tab_meta, tab_card = st.tabs(
    ["1 · Veri", "2 · Profil", "3 · Hassas veri", "4 · Bilgiler", "5 · Kart"])

with tab_data:
    c1, c2 = st.columns([3, 2], vertical_alignment="bottom")
    with c1:
        up = st.file_uploader("CSV dosyası yükle", type=["csv"])
        if up is not None and ss.get("df_name") != up.name:
            try:
                load_df(pd.read_csv(up), up.name)
            except Exception as exc:  # okunamayan dosya
                st.error(f"Dosya okunamadı: {exc}")
    with c2:
        if st.button("Örnek veriyle dene (sentetik müşteri verisi)", use_container_width=True,
                     type="primary"):
            load_df(pd.read_csv(SAMPLE_PATH), SAMPLE_PATH.name)
        st.caption("Veri bu oturumda işlenir, hiçbir yere gönderilmez.")
    if "df" in ss:
        st.success(f"**{ss.df_name}** yüklendi: {ss.df.shape[0]} satır, {ss.df.shape[1]} kolon.")
        st.markdown('<div class="sec">İlk 10 satır</div>', unsafe_allow_html=True)
        st.dataframe(ss.df.head(10), use_container_width=True, hide_index=True)
        st.caption("Sonraki adım: **2 · Profil** sekmesi.")
    else:
        st.info("Başlamak için bir CSV yükle ya da örnek veriyi kullan.")
        e1, e2, e3 = st.columns(3)
        kpi(e1, "Profil", "Satır, kolon, boşluk, tekrar", "Veri modele girmeden önce ne durumda?")
        kpi(e2, "Hassas veri", "TCKN, IBAN, e-posta, telefon…", "Kişisel veri şüphesi olan kolonlar")
        kpi(e3, "Kimlik kartı", "Markdown + JSON", "Sahip, kaynak, amaç ve sınırlar tek sayfada")

if "df" not in ss:
    for t in (tab_profile, tab_pii, tab_meta, tab_card):
        with t:
            st.info("Önce 1. adımda veri yükle.")
    footer()
    st.stop()

prof = ss.profile
pii_cols = {f.column for f in ss.pii}

with tab_profile:
    k1, k2, k3, k4 = st.columns(4)
    kpi(k1, fmt_int(prof.n_rows), "Satır", "Kayıt sayısı")
    kpi(k2, prof.n_cols, "Kolon", f"{len(pii_cols)} tanesi hassas veri şüpheli")
    kpi(k3, f"%{prof.overall_missing_pct * 100:.1f}", "Genel boş oranı",
        "Tüm hücreler içinde boş olanlar",
        tone="good" if prof.overall_missing_pct < 0.05 else "warn")
    kpi(k4, prof.duplicate_rows, "Tekrar eden satır", "Birebir aynı satırlar",
        tone="warn" if prof.duplicate_rows else "good")
    level, text = profile_summary(prof, len(pii_cols))
    st.markdown(f'<div class="summary {"ok" if level == "ok" else ""}"><b>Özet:</b> {text}</div>',
                unsafe_allow_html=True)
    left, right = st.columns([3, 2], gap="medium")
    with left:
        st.markdown('<div class="sec">Kolonlar</div>', unsafe_allow_html=True)
        table = pd.DataFrame([{
            "Kolon": c.name, "Tip": c.dtype, "Boş %": round(c.missing_pct * 100, 1),
            "Tekil": c.unique_count, "Durum": column_status(c, pii_cols, prof.n_rows),
        } for c in prof.columns])
        st.dataframe(table, use_container_width=True, hide_index=True,
                     height=min(36 * (len(table) + 1) + 4, 620),
                     column_config={
                         "Boş %": st.column_config.ProgressColumn(
                             "Boş %", min_value=0, max_value=100, format="%.1f"),
                         "Tekil": st.column_config.NumberColumn(
                             "Tekil", help="Kolondaki farklı değer sayısı"),
                     })
    with right:
        st.markdown('<div class="sec">Kalite notları</div>', unsafe_allow_html=True)
        if prof.quality_issues:
            for q in prof.quality_issues:
                st.warning(q)
                hint = issue_hint(q)
                if hint:
                    st.markdown(f'<div class="hint">→ {hint}</div>', unsafe_allow_html=True)
        else:
            st.success("Otomatik kontrollerde uyarı çıkmadı.")

with tab_pii:
    high = [f for f in ss.pii if risk_level(f.category) == "Yüksek"]
    validated = [f for f in ss.pii if "değer formatı" in f.method]
    h1, h2, h3 = st.columns(3)
    kpi(h1, len(ss.pii), "Şüpheli kolon", f"{prof.n_cols} kolon tarandı",
        tone="warn" if ss.pii else "good")
    kpi(h2, len(high), "Yüksek risk",
        ", ".join(f.column for f in high) or "Yok", tone="bad" if high else "good")
    kpi(h3, f"{len(validated)}/{len(ss.pii)}" if ss.pii else "—", "Değerle doğrulanan",
        "Sadece isme değil, içeriğe de bakıldı")
    st.write("")
    st.caption("Kural tabanlı tespit: kolon adı eşleşmesi + değer formatı (TCKN ve IBAN için kontrol "
               "hanesi doğrulaması). Kesin sonuç değildir; karta girecekleri sen onayla. "
               "Örnek değerler maskelenerek gösterilir.")
    if not ss.pii:
        st.success("Hassas veri şüphesi taşıyan kolon bulunmadı.")
    ordered = sorted(ss.pii, key=lambda f: risk_level(f.category) != "Yüksek")  # yüksek risk önce
    for i, f in enumerate(ordered):
        if i % 2 == 0:
            grid = st.columns(2, gap="medium")
        risk = risk_level(f.category)
        with grid[i % 2]:
            with st.container(border=True):
                top_l, top_r = st.columns([3, 1], vertical_alignment="center")
                top_l.markdown(
                    f"<span class='pcol'>{f.column}</span>&nbsp; <span class='pill'>{f.label}</span>"
                    f"<span class='pill {'high' if risk == 'Yüksek' else 'mid'}'>{risk} risk</span>",
                    unsafe_allow_html=True)
                ss.pii_ok[f.column] = top_r.checkbox(
                    "Onayla", value=ss.pii_ok.get(f.column, True), key=f"pii_{f.column}")
                ratio = f.match_ratio
                conf = (f"<div class='plabel'>Format uyumu · %{ratio * 100:.0f}</div>"
                        f"<div class='bar'><div style='width:{ratio * 100:.0f}%'></div></div>"
                        if ratio is not None else
                        "<div class='plabel'>Format uyumu</div>"
                        "<div class='pval'>Yalnızca kolon adından tespit edildi</div>")
                st.markdown(
                    f"<div class='plabel'>Neden</div><div class='pval'>{f.reason} "
                    f"<span class='pill light'>{f.method}</span></div>"
                    f"{conf}"
                    f"<div class='plabel'>Örnek (maskeli)</div>"
                    f"<div class='pval'><span class='mask'>{masked_sample(ss.df, f)}</span></div>"
                    f"<div class='plabel'>Öneri</div><div class='pval'>{ACTIONS.get(f.category, '')}</div>",
                    unsafe_allow_html=True)

confirmed = [f for f in ss.pii if ss.pii_ok.get(f.column, True)]

with tab_meta:
    st.caption("Aracın veriden çıkaramayacağı bilgiler. * işaretliler zorunlu. "
               "Alan adının yanındaki ? simgesi ne yazılacağını açıklar.")
    for gi in range(0, len(FORM_GROUPS), 2):
        gcols = st.columns(2, gap="medium")
        for gc, (title, keys) in zip(gcols, FORM_GROUPS[gi:gi + 2]):
            with gc, st.container(border=True):
                st.markdown(f'<div class="sec">{title}</div>', unsafe_allow_html=True)
                for key in keys:
                    label = FORM_FIELDS[key] + (" *" if key in REQUIRED_FIELDS else "")
                    if key in LONG_FIELDS:
                        st.text_area(label, key=f"f_{key}", height=80, help=FORM_HELP.get(key))
                    else:
                        st.text_input(label, key=f"f_{key}", help=FORM_HELP.get(key))

metadata = {k: ss.get(f"f_{k}", "") for k in FORM_FIELDS}
comp = completeness(metadata)

with tab_card:
    k1, k2, k3 = st.columns(3)
    kpi(k1, f"{comp['filled']}/{comp['total']}", "Kart doluluğu",
        "Zorunlu alanlar tamam" if not comp["missing_required"] else
        f"{len(comp['missing_required'])} zorunlu alan eksik",
        tone="bad" if comp["missing_required"] else ("good" if comp["ratio"] == 1 else "warn"))
    kpi(k2, len(confirmed), "Onaylı hassas kolon",
        "Kartta beyan edildi" if confirmed else "Beyan edilen yok", tone="warn" if confirmed else "good")
    kpi(k3, len(prof.quality_issues), "Kalite notu",
        "Kartta açıkça yazıyor" if prof.quality_issues else "Uyarı yok",
        tone="warn" if prof.quality_issues else "good")
    st.write("")
    st.progress(comp["ratio"])
    if comp["missing_required"]:
        st.error("Eksik zorunlu alanlar: " + ", ".join(comp["missing_required"]))
    empty_optional = [FORM_FIELDS[k] for k in FORM_FIELDS
                      if k not in REQUIRED_FIELDS and not str(metadata.get(k, "")).strip()]
    if empty_optional and not comp["missing_required"]:
        st.info("Boş kalan alanlar: " + ", ".join(empty_optional)
                + ". Kartta “—” olarak görünür; boş bırakmak da bir bilgi, ama doldurmak daha iyi.")
    md = build_card_markdown(metadata, prof, confirmed)
    js = build_card_json(metadata, prof, confirmed)
    d1, d2, _ = st.columns([1, 1, 3])
    d1.download_button("⬇ Markdown indir", md, file_name="dataset_card.md",
                       mime="text/markdown", use_container_width=True, type="primary")
    d2.download_button("⬇ JSON indir", js, file_name="dataset_card.json",
                       mime="application/json", use_container_width=True)
    with st.container(border=True, key="cardbox"):
        st.markdown(md)

footer()
