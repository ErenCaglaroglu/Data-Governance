"""Kimlik kartı üretimi (Markdown + JSON)."""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined

from .pii_rules import PiiFinding
from .profiler import DatasetProfile

TEMPLATE_DIR = Path(__file__).parent / "templates"

# Formdan doldurulan alanlar ve kartta görünen başlıkları
FORM_FIELDS = {
    "dataset_name": "Veri seti adı",
    "version": "Versiyon",
    "owner": "Data owner",
    "steward": "Data steward",
    "source_system": "Kaynak sistem / tablo",
    "collection_method": "Toplama yöntemi",
    "time_range": "Kapsadığı tarih aralığı",
    "intended_use": "Kullanım amacı (model / use case)",
    "out_of_scope_use": "Uygun olmayan kullanımlar",
    "known_limitations": "Bilinen kısıtlar / temsil sorunları",
    "license": "Lisans / kullanım izni",
    "upstream": "Upstream tablolar",
}

REQUIRED_FIELDS = ["dataset_name", "owner", "source_system", "intended_use"]


def completeness(metadata: dict) -> dict:
    filled = [k for k in FORM_FIELDS if str(metadata.get(k, "")).strip()]
    missing_required = [FORM_FIELDS[k] for k in REQUIRED_FIELDS
                        if not str(metadata.get(k, "")).strip()]
    return {
        "filled": len(filled),
        "total": len(FORM_FIELDS),
        "ratio": round(len(filled) / len(FORM_FIELDS), 3),
        "missing_required": missing_required,
    }


def _clean(metadata: dict) -> dict:
    return {k: (str(metadata.get(k, "")).strip() or "—") for k in FORM_FIELDS}


def build_card_markdown(metadata: dict, profile: DatasetProfile,
                        pii: list[PiiFinding], today: date | None = None) -> str:
    env = Environment(loader=FileSystemLoader(TEMPLATE_DIR),
                      undefined=StrictUndefined, trim_blocks=True, lstrip_blocks=True)
    tpl = env.get_template("card.md.j2")
    return tpl.render(
        m=_clean(metadata),
        labels=FORM_FIELDS,
        p=profile,
        pii=pii,
        comp=completeness(metadata),
        today=(today or date.today()).isoformat(),
    )


def build_card_json(metadata: dict, profile: DatasetProfile,
                    pii: list[PiiFinding], today: date | None = None) -> str:
    payload = {
        "card_version": "0.1",
        "generated_on": (today or date.today()).isoformat(),
        "metadata": {k: str(metadata.get(k, "")).strip() for k in FORM_FIELDS},
        "profile": profile.to_dict(),
        "sensitive_columns": [f.to_dict() for f in pii],
        "completeness": completeness(metadata),
    }
    return json.dumps(payload, ensure_ascii=False, indent=2)
