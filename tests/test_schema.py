from __future__ import annotations

import copy

import pytest

from clarifolio.errors import SchemaValidationError
from clarifolio.schema import load_protocol


def test_load_valid_draft_protocol(write_yaml, base_draft_payload):
    path = write_yaml("demo_draft.yaml", base_draft_payload)
    doc = load_protocol(path)
    assert doc.protocol_id == "DEMO-RX-001"
    assert doc.status == "draft"
    assert doc.provenance.source_system == "dailymed_spl"
    assert doc.schedule.dose_mode == "write_in_blank"
    assert len(doc.rare_serious_risks) == 1


def test_rejects_unknown_extra_field(write_yaml, base_draft_payload):
    payload = copy.deepcopy(base_draft_payload)
    payload["patient_name"] = "Jane Doe"
    path = write_yaml("bad_phi.yaml", payload)
    with pytest.raises(SchemaValidationError):
        load_protocol(path)


def test_rejects_faers_source_system(write_yaml, base_draft_payload):
    payload = copy.deepcopy(base_draft_payload)
    payload["provenance"]["source_system"] = "openfda_faers"
    path = write_yaml("bad_source.yaml", payload)
    with pytest.raises(SchemaValidationError):
        load_protocol(path)


def test_rejects_wrong_teach_back_count(write_yaml, base_draft_payload):
    payload = copy.deepcopy(base_draft_payload)
    payload["teach_back_prompts"] = payload["teach_back_prompts"][:2]
    path = write_yaml("bad_teachback.yaml", payload)
    with pytest.raises(SchemaValidationError):
        load_protocol(path)


def test_rejects_non_offline_complete_card(write_yaml, base_draft_payload):
    payload = copy.deepcopy(base_draft_payload)
    payload["card_content"]["offline_complete"] = False
    path = write_yaml("bad_card.yaml", payload)
    with pytest.raises(SchemaValidationError):
        load_protocol(path)


def test_rejects_missing_glossary_reference(write_yaml, base_draft_payload):
    payload = copy.deepcopy(base_draft_payload)
    payload["glossary_refs"] = ["nonexistent_term_key"]
    path = write_yaml("bad_glossary.yaml", payload)
    with pytest.raises(SchemaValidationError):
        load_protocol(path)


def test_rejects_malformed_uuid_and_url_and_calendar_date(write_yaml, base_draft_payload):
    bad_uuid = copy.deepcopy(base_draft_payload)
    bad_uuid["provenance"]["spl_set_id"] = "-" * 36
    with pytest.raises(SchemaValidationError):
        load_protocol(write_yaml("bad_uuid.yaml", bad_uuid))

    bad_url = copy.deepcopy(base_draft_payload)
    bad_url["provenance"]["source_url"] = "https://"
    with pytest.raises(SchemaValidationError):
        load_protocol(write_yaml("bad_url.yaml", bad_url))

    bad_date = copy.deepcopy(base_draft_payload)
    bad_date["provenance"]["label_revision_date"] = "2026-02-31"
    with pytest.raises(SchemaValidationError):
        load_protocol(write_yaml("bad_date.yaml", bad_date))


def test_rejects_whitespace_only_english_text(write_yaml, base_draft_payload):
    payload = copy.deepcopy(base_draft_payload)
    payload["title"]["en"] = "   "
    with pytest.raises(SchemaValidationError):
        load_protocol(write_yaml("bad_ws.yaml", payload))


def test_load_glossary_rejects_missing_required_key(tmp_path):
    from clarifolio.schema import load_glossary

    bad = tmp_path / "glossary.yaml"
    bad.write_text('schema_version: "1.0"\nterms:\n  only_one:\n    en: "Hi"\n    es: "Hola"\n    zh: "你好"\n', encoding="utf-8")
    with pytest.raises(SchemaValidationError):
        load_glossary(bad)
