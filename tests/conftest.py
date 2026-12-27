from __future__ import annotations

import copy
from pathlib import Path
from typing import Any

import pytest
import yaml


def _loc(en: str, es: str | None = "Texto de prueba.", zh: str | None = "测试文本。") -> dict[str, Any]:
    return {"en": en, "es": es, "zh": zh}


@pytest.fixture
def base_draft_payload() -> dict[str, Any]:
    return {
        "schema_version": "1.0",
        "protocol_id": "DEMO-RX-001",
        "document_type": "patient_handout",
        "status": "draft",
        "title": _loc("Sample blood thinner guide.", "Guía de ejemplo.", "示例指南。"),
        "summary": _loc(
            "Take your pill the right way each day.",
            "Tome su pastilla bien cada día.",
            "每天按正确方式服药。",
        ),
        "drug_or_intervention": {
            "generic_name": "sample_drug",
            "brand_name": "SampleBrand",
            "category": _loc("Blood thinner.", "Anticoagulante.", "抗凝药。"),
            "route": _loc("By mouth.", "Por boca.", "口服。"),
        },
        "provenance": {
            "source_system": "dailymed_spl",
            "spl_set_id": "00000000-0000-0000-0000-000000000001",
            "label_revision_date": "2026-01-15",
            "source_url": "https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=00000000-0000-0000-0000-000000000001",
            "irb_approval_date": None,
            "reviewer_signoff": None,
        },
        "schedule": {
            "dose_mode": "write_in_blank",
            "frequency": _loc("Take 2 times a day.", "Tome 2 veces al día.", "每天服用2次。"),
            "write_in_label": _loc("My dose: _____ mg", "Mi dosis: _____ mg", "我的剂量：_____ 毫克"),
            "timeline_steps": [
                {
                    "id": "step_1",
                    "label": _loc("Morning dose.", "Dosis de la mañana.", "早晨服药。"),
                    "detail": _loc("Take 1 pill with water.", "Tome 1 pastilla con agua.", "用水送服1片。"),
                }
            ],
        },
        "card_content": {
            "privacy_front_label": _loc("My Care Card - Emergency Info", "Mi tarjeta de salud", "我的健康卡"),
            "urgent_triggers": [
                _loc("Bleeding that will not stop.", "Sangrado que no para.", "出血不止。"),
            ],
            "clinic_triggers": [
                _loc("Bad bruising or pink urine.", "Moretones fuertes.", "严重淤青。"),
            ],
            "critical_rule": _loc("Do not stop on your own.", "No deje de tomarla solo.", "请勿自行停药。"),
            "write_in_fields": [
                {"field_id": "dose", "label": _loc("My dose: _____ mg", "Mi dosis: _____ mg", "我的剂量：_____ mg")},
                {"field_id": "clinic_phone", "label": _loc("Clinic phone: ________", "Teléfono: ________", "诊所电话：________")},
            ],
            "offline_complete": True,
            "qr_secondary_url": "https://example.org/care/demo",
        },
        "common_risks": [
            {
                "id": "mild_bruising",
                "label": _loc("Small bruises on skin.", "Moretones leves.", "轻微淤青。"),
                "incidence_percent": 4.5,
                "tier": "mild_info",
                "source_section": "Section 6.1",
            },
            {
                "id": "nosebleed",
                "label": _loc("Light nose bleed.", "Sangrado leve nasal.", "轻微流鼻血。"),
                "incidence_percent": 1.8,
                "tier": "call_clinic",
                "source_section": "Section 6.1",
            },
        ],
        "rare_serious_risks": [
            {
                "id": "major_bleed",
                "label": _loc("Serious bleed inside body.", "Sangrado interno grave.", "严重内出血。"),
                "incidence_percent": 0.4,
                "tier": "urgent_rare",
                "source_section": "Boxed Warning",
            }
        ],
        "actions": {
            "urgent_911": [
                _loc("Call 911 if bleeding will not stop.", "Llame al 911 si no para.", "出血不止请拨打911。"),
            ],
            "call_clinic": [
                _loc("Call your clinic for bad bruising.", "Llame por moretones.", "严重淤青请联系诊所。"),
            ],
            "do_not_rules": [
                _loc("Do not stop taking this pill on your own.", "No deje la pastilla solo.", "请勿自行停药。"),
            ],
            "cross_reference_pointer": _loc(
                "See page 2 of your pharmacy sheet for full drug facts.",
                "Vea la página 2 de su hoja oficial.",
                "完整信息请见药房指南第2页。",
            ),
        },
        "teach_back_prompts": [
            _loc("How many times each day do you take this pill?", "¿Cuántas veces al día toma esta pastilla?", "您每天服药几次？"),
            _loc("When should you call 911 right away?", "¿Cuándo debe llamar al 911?", "什么情况下需要立即拨打911？"),
            _loc("Who do you ask before you stop this pill?", "¿A quién pregunta antes de dejarla?", "停药前应该先问谁？"),
        ],
        "glossary_refs": ["supplemental_disclaimer", "see_full_guide"],
        "match_code": "DEMO-01",
    }


@pytest.fixture
def approved_payload(base_draft_payload: dict[str, Any]) -> dict[str, Any]:
    data = copy.deepcopy(base_draft_payload)
    data["status"] = "approved"
    data["provenance"]["reviewer_signoff"] = {
        "reviewer_name": "Dr. Jane Test",
        "credentials": "PharmD",
        "reviewed_date": "2026-12-20",
    }
    return data


@pytest.fixture
def write_yaml(tmp_path: Path):
    def _write(name: str, payload: dict[str, Any]) -> Path:
        path = tmp_path / name
        path.write_text(yaml.safe_dump(payload, allow_unicode=True, sort_keys=False), encoding="utf-8")
        return path

    return _write
