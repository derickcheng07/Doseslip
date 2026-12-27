from __future__ import annotations

from collections.abc import Mapping

from clarifolio.checks import (
    collect_english_copy,
    compute_version_hash,
    run_compliance_checks,
)
from clarifolio.errors import PrintBlockedError, ReleaseGateError
from clarifolio.models import (
    CONTRACT_VERSION,
    CompiledDocument,
    ContentChunk,
    DraftBadge,
    Locale,
    LocalizedText,
    ProtocolDocument,
)
from clarifolio.readability import evaluate_readability


def _build_sections(
    doc: ProtocolDocument,
    glossary: Mapping[str, LocalizedText],
    locale: Locale,
) -> tuple[ContentChunk, ...]:
    disclaimer = glossary["supplemental_disclaimer"].resolve(locale)
    see_full = glossary["see_full_guide"].resolve(locale)
    call_911_heading = glossary["call_911_heading"].resolve(locale)
    call_clinic_heading = glossary["call_clinic_heading"].resolve(locale)
    do_not_heading = glossary["do_not_heading"].resolve(locale)
    teach_back_heading = glossary["teach_back_heading"].resolve(locale)

    header_lines = [doc.title.resolve(locale)]
    if doc.summary is not None:
        header_lines.append(doc.summary.resolve(locale))
    header_lines.append(disclaimer)

    schedule_lines = [
        doc.schedule.frequency.resolve(locale),
        doc.schedule.write_in_label.resolve(locale),
    ]
    for step in doc.schedule.timeline_steps:
        schedule_lines.append(f"{step.label.resolve(locale)} {step.detail.resolve(locale)}")

    common_lines = [
        f"{risk.label.resolve(locale)} ({risk.incidence_percent:g}% | {risk.tier} | {risk.source_section})"
        for risk in doc.common_risks
    ] or ["None listed in common range (>= 1%)."]

    rare_lines = [
        f"{risk.label.resolve(locale)} ({risk.incidence_percent:g}% | {risk.tier} | {risk.source_section})"
        for risk in doc.rare_serious_risks
    ] or ["None listed in rare range (< 1%)."]

    action_lines = [
        f"{call_911_heading}: " + " ".join(item.resolve(locale) for item in doc.actions.urgent_911),
        f"{call_clinic_heading}: " + " ".join(item.resolve(locale) for item in doc.actions.call_clinic),
        f"{do_not_heading}: " + " ".join(item.resolve(locale) for item in doc.actions.do_not_rules),
        doc.actions.cross_reference_pointer.resolve(locale),
        see_full,
    ]

    card_lines = [
        f"Front (discreet): {doc.card_content.privacy_front_label.resolve(locale)}",
        "Urgent: " + " ".join(item.resolve(locale) for item in doc.card_content.urgent_triggers),
        "Clinic: " + " ".join(item.resolve(locale) for item in doc.card_content.clinic_triggers),
        f"Rule: {doc.card_content.critical_rule.resolve(locale)}",
        "Write-in: " + " | ".join(field.label.resolve(locale) for field in doc.card_content.write_in_fields),
    ]

    teach_back_lines = tuple(prompt.resolve(locale) for prompt in doc.teach_back_prompts)

    return (
        ContentChunk(
            section_id="overview",
            heading="Overview & Compliance Banner",
            paragraphs=tuple(header_lines),
            metadata={
                "generic_name": doc.drug_or_intervention.generic_name,
                "brand_name": doc.drug_or_intervention.brand_name,
                "category": doc.drug_or_intervention.category.resolve(locale),
                "route": doc.drug_or_intervention.route.resolve(locale),
                "source_system": doc.provenance.source_system,
                "spl_set_id": doc.provenance.spl_set_id,
                "label_revision_date": doc.provenance.label_revision_date,
                "match_code": doc.match_code,
            },
        ),
        ContentChunk(
            section_id="schedule",
            heading="Schedule & Routine",
            paragraphs=tuple(schedule_lines),
            metadata={"dose_mode": doc.schedule.dose_mode},
        ),
        ContentChunk(
            section_id="common_risks",
            heading="Common Risks (>= 1%)",
            paragraphs=tuple(common_lines),
            metadata={"scale": "10x10", "count": len(doc.common_risks)},
        ),
        ContentChunk(
            section_id="rare_serious_risks",
            heading="Rare Serious Risks (< 1%)",
            paragraphs=tuple(rare_lines),
            metadata={"scale": "1000-dot", "count": len(doc.rare_serious_risks)},
        ),
        ContentChunk(
            section_id="actions",
            heading="What To Do & Cross-Reference",
            paragraphs=tuple(action_lines),
            metadata={},
        ),
        ContentChunk(
            section_id="wallet_card",
            heading="Wallet Card Copy (Layout Deferred)",
            paragraphs=tuple(card_lines),
            metadata={
                "offline_complete": doc.card_content.offline_complete,
                "qr_secondary_url": doc.card_content.qr_secondary_url,
            },
        ),
        ContentChunk(
            section_id="teach_back",
            heading=f"Teach-Back Prompts - {teach_back_heading}",
            paragraphs=teach_back_lines,
            metadata={"count": len(teach_back_lines)},
        ),
    )


def compile_protocol(
    doc: ProtocolDocument,
    glossary: Mapping[str, LocalizedText],
    locale: Locale = "en",
    release: bool = False,
) -> CompiledDocument:
    readability = evaluate_readability(collect_english_copy(doc), max_grade=6.0)
    findings = run_compliance_checks(doc, readability)
    errors = [item for item in findings if item.severity == "error"]
    print_allowed = doc.status == "approved" and not errors

    draft_badge = (
        DraftBadge(
            required=True,
            asset_key="status-draft",
            label=glossary["draft_banner"].resolve(locale),
        )
        if doc.status == "draft"
        else None
    )

    compiled = CompiledDocument(
        contract_version=CONTRACT_VERSION,
        protocol_id=doc.protocol_id,
        document_type=doc.document_type,
        status=doc.status,
        locale=locale,
        version_hash=compute_version_hash(doc, glossary),
        print_allowed=print_allowed,
        draft_badge=draft_badge,
        readability=readability,
        findings=findings,
        sections=_build_sections(doc, glossary, locale),
    )

    if release and not compiled.print_allowed:
        reasons = [f"status={compiled.status}"] + [
            f"{item.code}@{item.field_path}" for item in errors
        ]
        raise ReleaseGateError(f"Release gate failed for {doc.protocol_id}: {', '.join(reasons)}")

    return compiled


def assert_printable(compiled: CompiledDocument) -> None:
    if not compiled.print_allowed:
        error_codes = [item.code for item in compiled.findings if item.severity == "error"]
        detail = f"status={compiled.status}"
        if error_codes:
            detail += f", errors={','.join(error_codes)}"
        raise PrintBlockedError(f"Printing blocked for {compiled.protocol_id} ({detail}).")
