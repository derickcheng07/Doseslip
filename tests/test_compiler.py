from __future__ import annotations

import copy
import json

import pytest

from clarifolio.compiler import assert_printable, compile_protocol
from clarifolio.errors import PrintBlockedError, ReleaseGateError
from clarifolio.formatter import render_terminal
from clarifolio.schema import load_glossary, load_protocol


def test_draft_compiles_with_badge_and_blocks_printing(write_yaml, base_draft_payload):
    doc = load_protocol(write_yaml("draft.yaml", base_draft_payload))
    glossary = load_glossary()
    compiled = compile_protocol(doc, glossary, locale="en")

    assert compiled.status == "draft"
    assert compiled.print_allowed is False
    assert compiled.draft_badge is not None
    assert compiled.draft_badge.required is True
    assert compiled.draft_badge.asset_key == "status-draft"
    assert len(compiled.version_hash) == 12

    with pytest.raises(PrintBlockedError):
        assert_printable(compiled)


def test_approved_protocol_unlocks_printing(write_yaml, approved_payload):
    doc = load_protocol(write_yaml("approved.yaml", approved_payload))
    compiled = compile_protocol(doc, load_glossary(), locale="en")

    assert compiled.status == "approved"
    assert compiled.draft_badge is None
    assert compiled.print_allowed is True
    assert_printable(compiled)


def test_version_hash_is_deterministic_across_runs(write_yaml, approved_payload):
    path = write_yaml("det.yaml", approved_payload)
    glossary = load_glossary()
    first = compile_protocol(load_protocol(path), glossary, locale="en")
    second = compile_protocol(load_protocol(path), glossary, locale="en")
    assert first.version_hash == second.version_hash
    assert json.dumps(first.to_payload_dict(), sort_keys=True) == json.dumps(
        second.to_payload_dict(), sort_keys=True
    )


def test_dual_scale_catches_rare_risk_in_common_bucket(write_yaml, approved_payload):
    payload = copy.deepcopy(approved_payload)
    payload["common_risks"].append(
        {
            "id": "misplaced_rare",
            "label": {"en": "Rare clot.", "es": "Coágulo raro.", "zh": "罕见血栓。"},
            "incidence_percent": 0.5,
            "tier": "urgent_rare",
            "source_section": "Section 6.2",
        }
    )
    compiled = compile_protocol(load_protocol(write_yaml("bad_scale.yaml", payload)), load_glossary())
    assert any(f.code == "DUAL_SCALE_COMMON_BELOW_1" for f in compiled.findings)
    assert compiled.print_allowed is False


def test_zero_hardcoded_dose_on_write_in_card(write_yaml, approved_payload):
    payload = copy.deepcopy(approved_payload)
    payload["card_content"]["critical_rule"] = {
        "en": "Take 5 mg every morning.",
        "es": "Tome 5 mg cada mañana.",
        "zh": "每天早上服用 5 mg。",
    }
    compiled = compile_protocol(load_protocol(write_yaml("bad_dose.yaml", payload)), load_glossary())
    assert any(f.code == "CARD_HARDCODED_DOSE" for f in compiled.findings)
    assert compiled.print_allowed is False


def test_all_caps_warning_word_flagged(write_yaml, approved_payload):
    payload = copy.deepcopy(approved_payload)
    payload["card_content"]["critical_rule"] = {
        "en": "NEVER stop taking this pill.",
        "es": "No deje de tomarla.",
        "zh": "请勿停药。",
    }
    compiled = compile_protocol(load_protocol(write_yaml("bad_caps.yaml", payload)), load_glossary())
    assert any(f.code == "ALL_CAPS_TEXT" for f in compiled.findings)


def test_missing_translation_warns_in_draft_blocks_in_approved(write_yaml, base_draft_payload, approved_payload):
    draft = copy.deepcopy(base_draft_payload)
    draft["title"]["es"] = None
    draft_compiled = compile_protocol(load_protocol(write_yaml("d_tr.yaml", draft)), load_glossary(), locale="es")
    assert any(f.code == "MISSING_TRANSLATION" for f in draft_compiled.findings)
    assert "[UNTRANSLATED]" in render_terminal(draft_compiled)

    approved = copy.deepcopy(approved_payload)
    approved["title"]["es"] = ""
    approved_compiled = compile_protocol(load_protocol(write_yaml("a_tr.yaml", approved)), load_glossary(), locale="es")
    assert approved_compiled.print_allowed is False


def test_release_mode_rejects_draft_or_failed_gates(write_yaml, base_draft_payload):
    doc = load_protocol(write_yaml("draft_rel.yaml", base_draft_payload))
    with pytest.raises(ReleaseGateError):
        compile_protocol(doc, load_glossary(), release=True)


def test_terminal_dump_contains_paragraph_chunks_and_badge(write_yaml, base_draft_payload):
    doc = load_protocol(write_yaml("dump.yaml", base_draft_payload))
    compiled = compile_protocol(doc, load_glossary(), locale="en")
    out = render_terminal(compiled)
    assert "DRAFT" in out
    assert "PRINT ALLOWED: NO" in out
    assert "DEMO-RX-001" in out
    assert "Readability" in out
    assert "Rare Serious Risks" in out
    assert "Teach-Back Prompts" in out


def test_dual_scale_catches_common_risk_in_rare_bucket(write_yaml, approved_payload):
    payload = copy.deepcopy(approved_payload)
    payload["rare_serious_risks"].append(
        {
            "id": "misplaced_common",
            "label": {"en": "Mild nausea.", "es": "Náusea leve.", "zh": "轻微恶心。"},
            "incidence_percent": 2.4,
            "tier": "mild_info",
            "source_section": "Section 6.1",
        }
    )
    compiled = compile_protocol(load_protocol(write_yaml("bad_rare.yaml", payload)), load_glossary())
    assert any(f.code == "DUAL_SCALE_RARE_AT_OR_ABOVE_1" for f in compiled.findings)
    assert compiled.print_allowed is False


def test_card_hardcoded_dose_detected_in_es_and_zh_and_write_in(write_yaml, approved_payload):
    payload = copy.deepcopy(approved_payload)
    payload["card_content"]["critical_rule"] = {
        "en": "Ask before stopping.",
        "es": "Tome 5 mg cada día.",
        "zh": "每天服用 10 毫克。",
    }
    payload["card_content"]["write_in_fields"][0]["label"]["en"] = "Take 2 pills daily."
    compiled = compile_protocol(load_protocol(write_yaml("dose_i18n.yaml", payload)), load_glossary())
    paths = {f.field_path for f in compiled.findings if f.code == "CARD_HARDCODED_DOSE"}
    assert "card_content.critical_rule.es" in paths
    assert "card_content.critical_rule.zh" in paths
    assert "card_content.write_in_fields[0].label.en" in paths


def test_risk_label_jargon_fails_readability_gate(write_yaml, approved_payload):
    payload = copy.deepcopy(approved_payload)
    payload["rare_serious_risks"][0]["label"]["en"] = (
        "Thromboembolic cerebrovascular complications causing catastrophic permanent neurological incapacitation."
    )
    compiled = compile_protocol(load_protocol(write_yaml("jargon_risk.yaml", payload)), load_glossary())
    assert any(
        f.code == "FIELD_READABILITY_ABOVE_MAX" and f.field_path == "rare_serious_risks[0].label.en"
        for f in compiled.findings
    )
    assert compiled.print_allowed is False


def test_approved_provenance_gates(write_yaml, approved_payload):
    no_signoff = copy.deepcopy(approved_payload)
    no_signoff["provenance"]["reviewer_signoff"] = None
    c1 = compile_protocol(load_protocol(write_yaml("nosig.yaml", no_signoff)), load_glossary())
    assert any(f.code == "MISSING_REVIEWER_SIGNOFF" for f in c1.findings)

    no_spl = copy.deepcopy(approved_payload)
    no_spl["provenance"]["spl_set_id"] = None
    c2 = compile_protocol(load_protocol(write_yaml("nospl.yaml", no_spl)), load_glossary())
    assert any(f.code == "MISSING_SPL_SET_ID" for f in c2.findings)

    irb_missing = copy.deepcopy(approved_payload)
    irb_missing["provenance"]["source_system"] = "irb_protocol"
    irb_missing["provenance"]["irb_approval_date"] = None
    c3 = compile_protocol(load_protocol(write_yaml("noirb.yaml", irb_missing)), load_glossary())
    assert any(f.code == "MISSING_IRB_APPROVAL_DATE" for f in c3.findings)


def test_glossary_change_updates_version_hash(write_yaml, approved_payload):
    from clarifolio.models import LocalizedText

    doc = load_protocol(write_yaml("ghash.yaml", approved_payload))
    glossary = load_glossary()
    base_hash = compile_protocol(doc, glossary).version_hash
    modified = dict(glossary)
    modified["supplemental_disclaimer"] = LocalizedText(
        en="Updated aid notice.",
        es="Aviso actualizado.",
        zh="已更新说明。",
    )
    assert compile_protocol(doc, modified).version_hash != base_hash


def test_zh_locale_compiles_cleanly(write_yaml, approved_payload):
    doc = load_protocol(write_yaml("zh.yaml", approved_payload))
    compiled = compile_protocol(doc, load_glossary(), locale="zh")
    assert compiled.locale == "zh"
    assert compiled.print_allowed is True
    assert "出血不止" in render_terminal(compiled)
