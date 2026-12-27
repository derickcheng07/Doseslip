from __future__ import annotations

import json
from collections.abc import Mapping
from datetime import date
from pathlib import Path
from typing import Any

import yaml
from jsonschema import Draft202012Validator

from clarifolio.errors import SchemaValidationError
from clarifolio.models import (
    Actions,
    CardContent,
    InterventionInfo,
    LocalizedText,
    ProtocolDocument,
    Provenance,
    ReviewerSignoff,
    RiskEntry,
    Schedule,
    TimelineStep,
    WriteInField,
)

_REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SCHEMA_PATH = _REPO_ROOT / "schemas" / "schema_v1.json"
DEFAULT_GLOSSARY_PATH = _REPO_ROOT / "data" / "glossaries" / "safety_terms.yaml"

REQUIRED_GLOSSARY_KEYS = frozenset(
    {
        "supplemental_disclaimer",
        "draft_banner",
        "call_911_heading",
        "call_clinic_heading",
        "do_not_heading",
        "teach_back_heading",
        "see_full_guide",
    }
)


def _read_yaml_mapping(path: Path) -> dict[str, Any]:
    if not path.exists():
        raise SchemaValidationError(f"File not found: {path}")
    try:
        content = path.read_text(encoding="utf-8")
        raw = yaml.safe_load(content)
    except (OSError, UnicodeDecodeError, yaml.YAMLError) as exc:
        raise SchemaValidationError(f"Invalid YAML in {path}: {exc}") from exc
    if not isinstance(raw, dict):
        raise SchemaValidationError(f"Expected YAML mapping at root of {path}")
    return raw


def _validate_iso_date(value: str | None, field_path: str) -> None:
    if value is None:
        return
    try:
        date.fromisoformat(value)
    except ValueError as exc:
        raise SchemaValidationError(f"Invalid calendar date at {field_path}: {value}") from exc


def _parse_localized(data: dict[str, Any]) -> LocalizedText:
    return LocalizedText(en=data["en"], es=data["es"], zh=data["zh"])


def _parse_risk(data: dict[str, Any]) -> RiskEntry:
    return RiskEntry(
        id=data["id"],
        label=_parse_localized(data["label"]),
        incidence_percent=float(data["incidence_percent"]),
        tier=data["tier"],
        source_section=data["source_section"],
    )


def load_glossary(path: Path = DEFAULT_GLOSSARY_PATH) -> dict[str, LocalizedText]:
    raw = _read_yaml_mapping(path)
    if raw.get("schema_version") != "1.0":
        raise SchemaValidationError(f"Glossary schema_version must be '1.0': {path}")
    extra_top = set(raw.keys()) - {"schema_version", "terms"}
    if extra_top:
        raise SchemaValidationError(f"Unexpected glossary top-level keys: {', '.join(sorted(extra_top))}")
    terms = raw.get("terms")
    if not isinstance(terms, dict):
        raise SchemaValidationError(f"Glossary missing 'terms' mapping: {path}")
    missing_keys = REQUIRED_GLOSSARY_KEYS - set(terms.keys())
    if missing_keys:
        raise SchemaValidationError(
            f"Glossary missing required keys: {', '.join(sorted(missing_keys))}"
        )
    parsed: dict[str, LocalizedText] = {}
    for key, value in terms.items():
        if not isinstance(value, dict) or set(value.keys()) != {"en", "es", "zh"}:
            raise SchemaValidationError(f"Glossary term '{key}' must define only en, es, zh")
        en_val, es_val, zh_val = value["en"], value["es"], value["zh"]
        if not isinstance(en_val, str) or not en_val.strip():
            raise SchemaValidationError(f"Glossary term '{key}.en' must be a non-empty string")
        if es_val is not None and not isinstance(es_val, str):
            raise SchemaValidationError(f"Glossary term '{key}.es' must be a string or null")
        if zh_val is not None and not isinstance(zh_val, str):
            raise SchemaValidationError(f"Glossary term '{key}.zh' must be a string or null")
        parsed[key] = _parse_localized(value)
    return parsed


def _load_validator(schema_path: Path) -> Draft202012Validator:
    if not schema_path.exists():
        raise SchemaValidationError(f"Schema not found: {schema_path}")
    try:
        schema = json.loads(schema_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise SchemaValidationError(f"Invalid schema file {schema_path}: {exc}") from exc
    return Draft202012Validator(schema)


def load_protocol(
    path: Path | str,
    schema_path: Path = DEFAULT_SCHEMA_PATH,
    glossary_path: Path = DEFAULT_GLOSSARY_PATH,
    glossary: Mapping[str, LocalizedText] | None = None,
) -> ProtocolDocument:
    target = Path(path)
    raw = _read_yaml_mapping(target)
    validator = _load_validator(schema_path)
    errors = sorted(validator.iter_errors(raw), key=lambda err: list(err.path))
    if errors:
        details = "; ".join(
            f"{'.'.join(str(p) for p in err.path) or 'root'}: {err.message}"
            for err in errors
        )
        raise SchemaValidationError(f"Schema validation failed for {target}: {details}")

    prov = raw["provenance"]
    _validate_iso_date(prov["label_revision_date"], "provenance.label_revision_date")
    _validate_iso_date(prov.get("irb_approval_date"), "provenance.irb_approval_date")
    signoff_raw = prov["reviewer_signoff"]
    if signoff_raw is not None:
        _validate_iso_date(signoff_raw["reviewed_date"], "provenance.reviewer_signoff.reviewed_date")

    resolved_glossary = glossary if glossary is not None else load_glossary(glossary_path)
    glossary_refs = tuple(raw.get("glossary_refs", ()))
    missing_refs = [ref for ref in glossary_refs if ref not in resolved_glossary]
    if missing_refs:
        raise SchemaValidationError(f"Unknown glossary_refs in {target}: {', '.join(missing_refs)}")

    signoff = (
        ReviewerSignoff(
            reviewer_name=signoff_raw["reviewer_name"],
            credentials=signoff_raw["credentials"],
            reviewed_date=signoff_raw["reviewed_date"],
        )
        if signoff_raw is not None
        else None
    )

    intervention_raw = raw["drug_or_intervention"]
    schedule_raw = raw["schedule"]
    card_raw = raw["card_content"]
    actions_raw = raw["actions"]

    return ProtocolDocument(
        schema_version=raw["schema_version"],
        protocol_id=raw["protocol_id"],
        document_type=raw["document_type"],
        status=raw["status"],
        title=_parse_localized(raw["title"]),
        summary=_parse_localized(raw["summary"]) if raw.get("summary") is not None else None,
        drug_or_intervention=InterventionInfo(
            generic_name=intervention_raw["generic_name"],
            brand_name=intervention_raw.get("brand_name"),
            category=_parse_localized(intervention_raw["category"]),
            route=_parse_localized(intervention_raw["route"]),
        ),
        provenance=Provenance(
            source_system=prov["source_system"],
            spl_set_id=prov["spl_set_id"],
            label_revision_date=prov["label_revision_date"],
            source_url=prov["source_url"],
            irb_approval_date=prov.get("irb_approval_date"),
            reviewer_signoff=signoff,
        ),
        schedule=Schedule(
            dose_mode=schedule_raw["dose_mode"],
            frequency=_parse_localized(schedule_raw["frequency"]),
            write_in_label=_parse_localized(schedule_raw["write_in_label"]),
            timeline_steps=tuple(
                TimelineStep(
                    id=step["id"],
                    label=_parse_localized(step["label"]),
                    detail=_parse_localized(step["detail"]),
                )
                for step in schedule_raw["timeline_steps"]
            ),
        ),
        card_content=CardContent(
            privacy_front_label=_parse_localized(card_raw["privacy_front_label"]),
            urgent_triggers=tuple(_parse_localized(item) for item in card_raw["urgent_triggers"]),
            clinic_triggers=tuple(_parse_localized(item) for item in card_raw["clinic_triggers"]),
            critical_rule=_parse_localized(card_raw["critical_rule"]),
            write_in_fields=tuple(
                WriteInField(field_id=field["field_id"], label=_parse_localized(field["label"]))
                for field in card_raw["write_in_fields"]
            ),
            offline_complete=card_raw["offline_complete"],
            qr_secondary_url=card_raw.get("qr_secondary_url"),
        ),
        common_risks=tuple(_parse_risk(item) for item in raw["common_risks"]),
        rare_serious_risks=tuple(_parse_risk(item) for item in raw["rare_serious_risks"]),
        actions=Actions(
            urgent_911=tuple(_parse_localized(item) for item in actions_raw["urgent_911"]),
            call_clinic=tuple(_parse_localized(item) for item in actions_raw["call_clinic"]),
            do_not_rules=tuple(_parse_localized(item) for item in actions_raw["do_not_rules"]),
            cross_reference_pointer=_parse_localized(actions_raw["cross_reference_pointer"]),
        ),
        teach_back_prompts=tuple(_parse_localized(item) for item in raw["teach_back_prompts"]),
        glossary_refs=glossary_refs,
        match_code=raw.get("match_code"),
    )
