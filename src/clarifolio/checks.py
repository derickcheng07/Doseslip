from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping
from dataclasses import asdict

from clarifolio.models import (
    CONTRACT_VERSION,
    SUPPORTED_LOCALES,
    AuditFinding,
    LocalizedText,
    ProtocolDocument,
    ReadabilityReport,
)
from clarifolio.readability import evaluate_readability, has_scorer_disagreement

_FIELD_MAX_GRADE = 9.0
_FIELD_MIN_WORDS = 5

_DOSE_VALUE_RE = re.compile(
    r"(?:\b\d+(?:\.\d+)?\s*(?:mg|mcg|g|ml|units?|tablets?|capsules?|pills?|pastillas?|tabletas?|cápsulas?)\b"
    r"|\d+(?:\.\d+)?\s*(?:毫克|片|粒|单位|毫升))",
    re.IGNORECASE,
)
_ALL_CAPS_RE = re.compile(r"\b[A-Z]{4,}\b")
_ALLOWED_ACRONYMS = frozenset(
    {"NSAID", "NSAIDS", "COPD", "ADHD", "COVID", "HTTP", "HTTPS", "ISBN", "DRAFT"}
)


def compute_version_hash(
    doc: ProtocolDocument,
    glossary: Mapping[str, LocalizedText],
) -> str:
    glossary_payload = {
        key: asdict(glossary[key])
        for key in sorted(glossary.keys())
    }
    canonical = json.dumps(
        {
            "contract_version": CONTRACT_VERSION,
            "document": asdict(doc),
            "glossary": glossary_payload,
        },
        sort_keys=True,
        ensure_ascii=False,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:12]


def _iter_localized_fields(doc: ProtocolDocument) -> list[tuple[str, LocalizedText]]:
    entries: list[tuple[str, LocalizedText]] = [("title", doc.title)]
    if doc.summary is not None:
        entries.append(("summary", doc.summary))
    entries.append(("drug_or_intervention.category", doc.drug_or_intervention.category))
    entries.append(("drug_or_intervention.route", doc.drug_or_intervention.route))
    entries.append(("schedule.frequency", doc.schedule.frequency))
    entries.append(("schedule.write_in_label", doc.schedule.write_in_label))
    for idx, step in enumerate(doc.schedule.timeline_steps):
        entries.append((f"schedule.timeline_steps[{idx}].label", step.label))
        entries.append((f"schedule.timeline_steps[{idx}].detail", step.detail))
    entries.append(("card_content.privacy_front_label", doc.card_content.privacy_front_label))
    for idx, item in enumerate(doc.card_content.urgent_triggers):
        entries.append((f"card_content.urgent_triggers[{idx}]", item))
    for idx, item in enumerate(doc.card_content.clinic_triggers):
        entries.append((f"card_content.clinic_triggers[{idx}]", item))
    entries.append(("card_content.critical_rule", doc.card_content.critical_rule))
    for idx, field in enumerate(doc.card_content.write_in_fields):
        entries.append((f"card_content.write_in_fields[{idx}].label", field.label))
    for idx, risk in enumerate(doc.common_risks):
        entries.append((f"common_risks[{idx}].label", risk.label))
    for idx, risk in enumerate(doc.rare_serious_risks):
        entries.append((f"rare_serious_risks[{idx}].label", risk.label))
    for idx, item in enumerate(doc.actions.urgent_911):
        entries.append((f"actions.urgent_911[{idx}]", item))
    for idx, item in enumerate(doc.actions.call_clinic):
        entries.append((f"actions.call_clinic[{idx}]", item))
    for idx, item in enumerate(doc.actions.do_not_rules):
        entries.append((f"actions.do_not_rules[{idx}]", item))
    entries.append(("actions.cross_reference_pointer", doc.actions.cross_reference_pointer))
    for idx, prompt in enumerate(doc.teach_back_prompts):
        entries.append((f"teach_back_prompts[{idx}]", prompt))
    return entries


def collect_english_copy(doc: ProtocolDocument) -> list[str]:
    return [loc.en for _, loc in _iter_localized_fields(doc)]


def run_compliance_checks(
    doc: ProtocolDocument,
    readability: ReadabilityReport,
) -> tuple[AuditFinding, ...]:
    findings: list[AuditFinding] = []
    strict_mode = doc.status == "approved"

    if strict_mode:
        if doc.provenance.reviewer_signoff is None:
            findings.append(
                AuditFinding(
                    code="MISSING_REVIEWER_SIGNOFF",
                    severity="error",
                    field_path="provenance.reviewer_signoff",
                    message="Approved protocol requires reviewer_signoff metadata.",
                )
            )
        if doc.provenance.label_revision_date is None or doc.provenance.source_url is None:
            findings.append(
                AuditFinding(
                    code="INCOMPLETE_PROVENANCE",
                    severity="error",
                    field_path="provenance",
                    message="Approved protocol requires label_revision_date and source_url.",
                )
            )
        if doc.provenance.source_system == "dailymed_spl" and doc.provenance.spl_set_id is None:
            findings.append(
                AuditFinding(
                    code="MISSING_SPL_SET_ID",
                    severity="error",
                    field_path="provenance.spl_set_id",
                    message="DailyMed SPL protocol requires spl_set_id when approved.",
                )
            )
        if doc.provenance.source_system == "irb_protocol" and doc.provenance.irb_approval_date is None:
            findings.append(
                AuditFinding(
                    code="MISSING_IRB_APPROVAL_DATE",
                    severity="error",
                    field_path="provenance.irb_approval_date",
                    message="IRB protocol requires irb_approval_date when approved.",
                )
            )

    for idx, risk in enumerate(doc.common_risks):
        if risk.incidence_percent < 1.0:
            findings.append(
                AuditFinding(
                    code="DUAL_SCALE_COMMON_BELOW_1",
                    severity="error",
                    field_path=f"common_risks[{idx}].incidence_percent",
                    message=f"Risk '{risk.id}' ({risk.incidence_percent}%) belongs in rare_serious_risks.",
                )
            )

    for idx, risk in enumerate(doc.rare_serious_risks):
        if risk.incidence_percent >= 1.0:
            findings.append(
                AuditFinding(
                    code="DUAL_SCALE_RARE_AT_OR_ABOVE_1",
                    severity="error",
                    field_path=f"rare_serious_risks[{idx}].incidence_percent",
                    message=f"Risk '{risk.id}' ({risk.incidence_percent}%) belongs in common_risks.",
                )
            )

    if doc.schedule.dose_mode == "write_in_blank":
        card_fields: list[tuple[str, LocalizedText]] = [
            ("card_content.privacy_front_label", doc.card_content.privacy_front_label),
            ("card_content.critical_rule", doc.card_content.critical_rule),
        ]
        for idx, item in enumerate(doc.card_content.urgent_triggers):
            card_fields.append((f"card_content.urgent_triggers[{idx}]", item))
        for idx, item in enumerate(doc.card_content.clinic_triggers):
            card_fields.append((f"card_content.clinic_triggers[{idx}]", item))
        for idx, field in enumerate(doc.card_content.write_in_fields):
            card_fields.append((f"card_content.write_in_fields[{idx}].label", field.label))
        for path, loc in card_fields:
            for locale in SUPPORTED_LOCALES:
                value = loc.get(locale)
                if value is not None and _DOSE_VALUE_RE.search(value):
                    findings.append(
                        AuditFinding(
                            code="CARD_HARDCODED_DOSE",
                            severity="error",
                            field_path=f"{path}.{locale}",
                            message="Hardcoded dosage detected on write_in_blank wallet card copy.",
                        )
                    )

    for path, loc in _iter_localized_fields(doc):
        for locale in ("en", "es"):
            value = loc.get(locale)
            if value is None:
                continue
            for word in _ALL_CAPS_RE.findall(value):
                if word not in _ALLOWED_ACRONYMS:
                    findings.append(
                        AuditFinding(
                            code="ALL_CAPS_TEXT",
                            severity="warning",
                            field_path=f"{path}.{locale}",
                            message=f"Avoid all-caps word '{word}'; use bold emphasis instead.",
                        )
                    )
        for locale in SUPPORTED_LOCALES:
            if loc.get(locale) is None:
                findings.append(
                    AuditFinding(
                        code="MISSING_TRANSLATION",
                        severity="error" if strict_mode else "warning",
                        field_path=f"{path}.{locale}",
                        message=f"Missing '{locale}' translation.",
                    )
                )

    if readability.textstat_status != "ok":
        findings.append(
            AuditFinding(
                code="READABILITY_SECOND_SCORER_SKIPPED",
                severity="error" if strict_mode else "warning",
                field_path="readability.textstat_status",
                message=f"Secondary textstat scorer status: {readability.textstat_status}.",
            )
        )

    if not readability.passed:
        findings.append(
            AuditFinding(
                code="READABILITY_ABOVE_MAX",
                severity="error",
                field_path="readability",
                message=(
                    f"Effective FK grade {readability.effective_fk:.2f} exceeds "
                    f"limit {readability.max_grade:.1f}."
                ),
            )
        )

    for path, loc in _iter_localized_fields(doc):
        if len(loc.en.split()) < _FIELD_MIN_WORDS:
            continue
        field_report = evaluate_readability([loc.en], max_grade=_FIELD_MAX_GRADE)
        if not field_report.passed:
            findings.append(
                AuditFinding(
                    code="FIELD_READABILITY_ABOVE_MAX",
                    severity="error",
                    field_path=f"{path}.en",
                    message=(
                        f"Field FK grade {field_report.effective_fk:.2f} exceeds "
                        f"per-field limit {_FIELD_MAX_GRADE:.1f}."
                    ),
                )
            )

    if has_scorer_disagreement(readability):
        findings.append(
            AuditFinding(
                code="READABILITY_SCORER_DISAGREEMENT",
                severity="warning",
                field_path="readability",
                message=(
                    f"pure_py={readability.pure_py_fk:.2f} vs "
                    f"textstat={readability.textstat_fk:.2f} differ by "
                    f"{readability.disagreement:.2f} grades."
                ),
            )
        )

    return tuple(findings)
