"""powerbi_data/ CSV'lerinden hazır bir Power BI projesi (.pbip) üretir.

    python scripts/build_powerbi_project.py

Çıktı: powerbi/GovernancePanosu.pbip (+ .SemanticModel ve .Report klasörleri).
Power BI Desktop'ta GovernancePanosu.pbip dosyasını aç, sonra Giriş > Yenile.
CSV yolları mutlak yazılır; proje klasörü taşınırsa bu betiği yeniden çalıştır.
Sadece standart kütüphane kullanır.
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "powerbi_data"
OUT = ROOT / "powerbi"
NAME = "GovernancePanosu"
THEME = "CY24SU10"
THEME_SRC = Path(r"C:\Program Files\Microsoft Power BI Desktop\bin\WebView2Resources"
                 r"\minerva\sharedresources\BaseThemes") / f"{THEME}.json"
SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition"

# tablo -> [(kolon, tip)] ; tip: string | int64 | double
TABLES = {
    "calistirmalar": [
        ("run_id", "string"), ("calistirma", "string"), ("veri_seti", "string"),
        ("baslangic_utc", "string"), ("bitis_utc", "string"), ("mlflow_durumu", "string"),
        ("yonetisim_durumu", "string"), ("sonuc", "string"), ("durdugu_kapi", "string"),
        ("durdurma_sebebi", "string"), ("veri_kapisi", "string"), ("model_kapisi", "string"),
        ("pii_kolon_sayisi", "int64"), ("pii_kolonlari", "string"), ("anonimlestirme", "string"),
        ("anonimlestirilen_kolonlar", "string"), ("satir_sayisi", "int64"), ("roc_auc", "double"),
        ("dogruluk", "double"), ("f1", "double"), ("adalet_farki", "double"),
        ("model_surumu", "string"), ("onaylayan", "string")],
    "model_surumleri": [
        ("model_surumu", "string"), ("olusturulma_utc", "string"), ("veri_seti", "string"),
        ("anonimlestirme", "string"), ("risk_seviyesi", "string"), ("roc_auc", "double"),
        ("adalet_farki", "double"), ("onay_durumu", "string"), ("onaylayan", "string"),
        ("onay_zamani", "string"), ("onay_notu", "string"), ("champion_mi", "string"),
        ("run_id", "string")],
    "pii_bulgulari": [("run_id", "string"), ("veri_seti", "string"), ("kolon", "string"),
                      ("anonimlestirildi", "string")],
    "adalet": [("run_id", "string"), ("veri_seti", "string"), ("model_surumu", "string"),
               ("yas_grubu", "string"), ("pozitif_tahmin_orani", "double")],
    "musteri_tahminleri": [
        ("musteri_id", "int64"), ("il", "string"), ("yas_grubu", "string"),
        ("abonelik_suresi_ay", "int64"), ("aylik_ucret", "double"), ("sikayet_sayisi", "int64"),
        ("gercek_churn", "int64"), ("ayrilma_olasiligi", "double"), ("risk_segmenti", "string"),
        ("model_surumu", "string")],
}

MEASURES = {
    "calistirmalar": [
        ("Toplam Deneme", "COUNTROWS(calistirmalar)", "0"),
        ("Durdurulan", 'CALCULATE(COUNTROWS(calistirmalar), calistirmalar[sonuc] = "Durduruldu")', "0"),
        ("Geçen", 'CALCULATE(COUNTROWS(calistirmalar), calistirmalar[sonuc] = "Geçti")', "0"),
        ("Durdurma Oranı", "DIVIDE([Durdurulan], [Toplam Deneme])", "0%"),
        ("Anonimleştirilen Deneme",
         'CALCULATE(COUNTROWS(calistirmalar), calistirmalar[anonimlestirme] = "Evet")', "0"),
        ("Yakalanan Kişisel Veri Kolonu", "COUNTROWS(pii_bulgulari) + 0", "0"),
        ("Canlıdaki Model",
         '"v" & CALCULATE(MAX(model_surumleri[model_surumu]), model_surumleri[champion_mi] = "Evet")',
         None),
        ("Canlı Model AUC",
         'CALCULATE(MAX(model_surumleri[roc_auc]), model_surumleri[champion_mi] = "Evet")', "0.000"),
        ("Son Onaylayan",
         'CALCULATE(MAX(model_surumleri[onaylayan]), model_surumleri[champion_mi] = "Evet")', None),
    ],
    "adalet": [("Pozitif Tahmin Oranı", "AVERAGE(adalet[pozitif_tahmin_orani])", "0.0%")],
    "musteri_tahminleri": [
        ("Müşteri Sayısı", "COUNTROWS(musteri_tahminleri)", "#,0"),
        ("Ortalama Ayrılma Olasılığı", "AVERAGE(musteri_tahminleri[ayrilma_olasiligi])", "0.0%"),
        ("Yüksek Riskli Müşteri",
         'CALCULATE(COUNTROWS(musteri_tahminleri), musteri_tahminleri[risk_segmenti] = "Yüksek")',
         "#,0"),
        ("Yüksek Risk Oranı", "DIVIDE([Yüksek Riskli Müşteri], [Müşteri Sayısı])", "0.0%"),
        ("Risk Altındaki Aylık Gelir",
         'CALCULATE(SUM(musteri_tahminleri[aylik_ucret]), musteri_tahminleri[risk_segmenti] = "Yüksek")',
         "#,0 ₺"),
    ],
}

RELATIONSHIPS = [
    ("pii_bulgulari", "run_id", "calistirmalar", "run_id"),
    ("adalet", "run_id", "calistirmalar", "run_id"),
    ("musteri_tahminleri", "model_surumu", "model_surumleri", "model_surumu"),
]

M_TYPES = {"string": "type text", "int64": "Int64.Type", "double": "type number"}


def q(name: str) -> str:
    """TMDL ad tırnaklama."""
    return f"'{name}'" if not name.replace("_", "").isalnum() or not name.isascii() else name


def table_tmdl(table: str, cols) -> str:
    csv = str(DATA / f"{table}.csv")
    lines = [f"table {table}", ""]
    for name, expr, fmt in MEASURES.get(table, []):
        lines.append(f"\tmeasure {q(name)} = {expr}")
        if fmt:
            lines.append(f"\t\tformatString: {fmt}")
        lines.append("")
    for col, typ in cols:
        lines += [f"\tcolumn {col}", f"\t\tdataType: {typ}", "\t\tsummarizeBy: none",
                  f"\t\tsourceColumn: {col}", ""]
    types = ", ".join(f'{{"{c}", {M_TYPES[t]}}}' for c, t in cols)
    m = [
        "let",
        f'    Kaynak = Csv.Document(File.Contents("{csv}"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),',
        "    Basliklar = Table.PromoteHeaders(Kaynak, [PromoteAllScalars=true]),",
        f'    Tipler = Table.TransformColumnTypes(Basliklar, {{{types}}}, "en-US")',
        "in",
        "    Tipler",
    ]
    lines += [f"\tpartition {table} = m", "\t\tmode: import", "\t\tsource ="]
    lines += [f"\t\t\t\t{x}" for x in m]
    return "\n".join(lines) + "\n"


def write(path: Path, content) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not isinstance(content, str):
        content = json.dumps(content, ensure_ascii=False, indent=2)
    path.write_text(content, encoding="utf-8")


# ---------- rapor görselleri ----------

def _src(table, prop, measure):
    kind = "Measure" if measure else "Column"
    return {kind: {"Expression": {"SourceRef": {"Entity": table}}, "Property": prop}}


def proj(table, prop, measure=False):
    return {"field": _src(table, prop, measure), "queryRef": f"{table}.{prop}",
            "nativeQueryRef": prop}


def M(table, prop):
    return proj(table, prop, True)


def C(table, prop):
    return proj(table, prop, False)


def title_obj(text):
    return {"title": [{"properties": {
        "show": {"expr": {"Literal": {"Value": "true"}}},
        "text": {"expr": {"Literal": {"Value": "'" + text.replace("'", "''") + "'"}}}}}]}


# Kart değerini kısaltmadan göster (199 B yerine 199.402)
CARD_FULL = {"labels": [{"properties": {"labelDisplayUnits": {"expr": {"Literal": {"Value": "1D"}}}}}]}


class Page:
    def __init__(self, name, display):
        self.name, self.display, self.visuals = name, display, []

    def add(self, vtype, x, y, w, h, roles=None, title=None, sort=None, objects=None):
        n = len(self.visuals)
        visual = {"visualType": vtype, "drillFilterOtherVisuals": True}
        if roles:
            query = {"queryState": {r: {"projections": p} for r, p in roles.items()}}
            if sort:
                query["sortDefinition"] = {"sort": [{"field": sort[0]["field"],
                                                     "direction": sort[1]}]}
            visual["query"] = query
        vco = {}
        if title:
            vco.update(title_obj(title))
        if vco:
            visual["visualContainerObjects"] = vco
        if objects:
            visual["objects"] = objects
        self.visuals.append({
            "$schema": f"{SCHEMA}/visualContainer/1.0.0/schema.json",
            "name": f"{self.name}v{n:02d}",
            "position": {"x": x, "y": y, "z": n * 1000, "width": w, "height": h, "tabOrder": n * 1000},
            "visual": visual,
        })

    def text(self, x, y, w, h, value, size="18pt", bold=True):
        style = {"fontSize": size}
        if bold:
            style["fontWeight"] = "bold"
        self.add("textbox", x, y, w, h, objects={"general": [{"properties": {"paragraphs": [
            {"textRuns": [{"value": value, "textStyle": style}]}]}}]})

    def write(self, base: Path):
        d = base / "pages" / self.name
        write(d / "page.json", {"$schema": f"{SCHEMA}/page/1.0.0/schema.json", "name": self.name,
                                "displayName": self.display, "displayOption": "FitToPage",
                                "height": 720, "width": 1280})
        for v in self.visuals:
            write(d / "visuals" / v["name"] / "visual.json", v)


def build_pages():
    T, R = "calistirmalar", "musteri_tahminleri"
    p1 = Page("yonetisim", "Yapay Zeka Yönetişimi")
    p1.text(20, 0, 1240, 52, "Yapay Zeka Yönetişimi: modeller canlıya çıkmadan önce ne oldu?")
    p1.text(20, 50, 1240, 32, "Her model kişisel veri, performans ve adalet kontrolünden ve insan "
                              "onayından geçer. Durdurulan denemeler de kayıtta kalır.", "11pt", False)
    for i, (m, t) in enumerate([("Toplam Deneme", T), ("Durdurulan", T),
                                ("Anonimleştirilen Deneme", T), ("Yakalanan Kişisel Veri Kolonu", T),
                                ("Canlıdaki Model", T)]):
        p1.add("card", 20 + i * 250, 84, 235, 122, {"Values": [M(t, m)]})
    p1.add("donutChart", 20, 212, 400, 232, {"Category": [C(T, "sonuc")], "Y": [M(T, "Toplam Deneme")]},
           "Denemelerin sonucu")
    p1.add("clusteredBarChart", 440, 212, 400, 232,
           {"Category": [C(T, "durdugu_kapi")], "Y": [M(T, "Durdurulan")]}, "Nerede ve neden durduruldu")
    p1.add("clusteredColumnChart", 860, 212, 400, 232,
           {"Category": [C("adalet", "yas_grubu")], "Series": [C("adalet", "veri_seti")],
            "Y": [M("adalet", "Pozitif Tahmin Oranı")]}, "Yaş grubuna göre tahmin oranı (adalet)")
    p1.add("tableEx", 20, 452, 640, 260,
           {"Values": [C(T, "veri_seti"), C(T, "sonuc"), C(T, "durdugu_kapi"), C(T, "durdurma_sebebi"),
                       C(T, "anonimlestirme"), C(T, "model_surumu"), C(T, "onaylayan")]},
           "Denetim kaydı: her deneme")
    p1.add("tableEx", 680, 452, 580, 260,
           {"Values": [C("model_surumleri", c) for c in
                       ["model_surumu", "veri_seti", "anonimlestirme", "roc_auc", "adalet_farki",
                        "onaylayan", "onay_notu", "champion_mi"]]},
           "Model sürümleri ve onaylar")

    p2 = Page("musteri", "Müşteri Kaybı Riski")
    p2.text(20, 0, 1240, 52, "Müşteri Kaybı Riski: hangi müşteriler ayrılabilir?")
    p2.text(20, 50, 1240, 32, "Tahminler yönetişim kontrollerinden geçmiş ve onaylanmış canlı modelle "
                              "üretildi. Kişisel veri içermez.", "11pt", False)
    for i, m in enumerate(["Müşteri Sayısı", "Yüksek Riskli Müşteri", "Yüksek Risk Oranı",
                           "Risk Altındaki Aylık Gelir"]):
        p2.add("card", 20 + i * 260, 84, 245, 122, {"Values": [M(R, m)]},
               objects=CARD_FULL if m == "Risk Altındaki Aylık Gelir" else None)
    p2.add("donutChart", 20, 212, 340, 232,
           {"Category": [C(R, "risk_segmenti")], "Y": [M(R, "Müşteri Sayısı")]}, "Risk dağılımı")
    p2.add("clusteredBarChart", 375, 212, 340, 232,
           {"Category": [C(R, "il")], "Y": [M(R, "Ortalama Ayrılma Olasılığı")]}, "İllere göre ayrılma riski")
    p2.add("clusteredColumnChart", 730, 212, 330, 232,
           {"Category": [C(R, "sikayet_sayisi")], "Y": [M(R, "Ortalama Ayrılma Olasılığı")]},
           "Şikâyet sayısına göre risk")
    olas = C(R, "ayrilma_olasiligi")
    p2.add("tableEx", 20, 452, 1040, 260,
           {"Values": [C(R, "musteri_id"), C(R, "il"), C(R, "yas_grubu"), C(R, "abonelik_suresi_ay"),
                       C(R, "aylik_ucret"), C(R, "sikayet_sayisi"), olas, C(R, "risk_segmenti")]},
           "Aranacak müşteriler (en riskliden başlayarak)", sort=(olas, "Descending"))
    p2.add("slicer", 1075, 86, 185, 292, {"Values": [C(R, "il")]}, "İl")
    p2.add("slicer", 1075, 390, 185, 180, {"Values": [C(R, "risk_segmenti")]}, "Risk segmenti")
    return [p1, p2]


def main() -> None:
    missing = [t for t in TABLES if not (DATA / f"{t}.csv").exists()]
    if missing:
        sys.exit(f"Önce export_powerbi.py çalıştırın, eksik: {missing}")
    if OUT.exists():
        shutil.rmtree(OUT)
    sm, rp = OUT / f"{NAME}.SemanticModel", OUT / f"{NAME}.Report"

    write(OUT / f"{NAME}.pbip", {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/pbip/pbipProperties/1.0.0/schema.json",
        "version": "1.0", "artifacts": [{"report": {"path": f"{NAME}.Report"}}],
        "settings": {"enableAutoRecovery": True}})

    # Semantik model (TMDL)
    write(sm / "definition.pbism", {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/semanticModel/definitionProperties/1.0.0/schema.json",
        "version": "4.2", "settings": {}})
    write(sm / "definition" / "database.tmdl", "database\n\tcompatibilityLevel: 1600\n")
    model = ["model Model", "\tculture: tr-TR", "\tdefaultPowerBIDataSourceVersion: powerBI_V3",
             "\tsourceQueryCulture: tr-TR", "\tdataAccessOptions", "\t\tlegacyRedirects",
             "\t\treturnErrorValuesAsNull", ""]
    model += [f"ref table {t}" for t in TABLES]
    write(sm / "definition" / "model.tmdl", "\n".join(model) + "\n")
    for t, cols in TABLES.items():
        write(sm / "definition" / "tables" / f"{t}.tmdl", table_tmdl(t, cols))
    rel = []
    for i, (ft, fc, tt, tc) in enumerate(RELATIONSHIPS, 1):
        rel += [f"relationship iliski_{i}", f"\tfromColumn: {ft}.{fc}", f"\ttoColumn: {tt}.{tc}", ""]
    write(sm / "definition" / "relationships.tmdl", "\n".join(rel))

    # Rapor (PBIR)
    write(rp / "definition.pbir", {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definitionProperties/1.0.0/schema.json",
        "version": "4.0", "datasetReference": {"byPath": {"path": f"../{NAME}.SemanticModel"}}})
    d = rp / "definition"
    write(d / "version.json", {"$schema": f"{SCHEMA}/versionMetadata/1.0.0/schema.json", "version": "2.0.0"})
    write(d / "report.json", {
        "$schema": f"{SCHEMA}/report/1.0.0/schema.json",
        "themeCollection": {"baseTheme": {"name": THEME, "reportVersionAtImport": "5.59",
                                          "type": "SharedResources"}},
        "resourcePackages": [{"name": "SharedResources", "type": "SharedResources",
                              "items": [{"name": THEME, "path": f"BaseThemes/{THEME}.json",
                                         "type": "BaseTheme"}]}]})
    if THEME_SRC.exists():
        dst = rp / "StaticResources" / "SharedResources" / "BaseThemes" / f"{THEME}.json"
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(THEME_SRC, dst)
    pages = build_pages()
    write(d / "pages" / "pages.json", {"$schema": f"{SCHEMA}/pagesMetadata/1.0.0/schema.json",
                                       "pageOrder": [p.name for p in pages],
                                       "activePageName": pages[0].name})
    for p in pages:
        p.write(d)
    print("Hazır:", OUT / f"{NAME}.pbip")


if __name__ == "__main__":
    main()
