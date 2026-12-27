from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal

Locale = Literal["en", "es", "zh"]
DocumentStatus = Literal["draft", "approved"]
DocumentType = Literal["patient_handout", "trial_consent_aid", "surgery_prep", "non_medical_safety"]
SourceSystem = Literal["dailymed_spl", "fda_prescribing_info", "irb_protocol"]
DoseMode = Literal["write_in_blank", "fixed_protocol"]
RiskTier = Literal["mild_info", "call_clinic", "urgent_rare"]
FindingSeverity = Literal["warning", "error"]

CONTRACT_VERSION = "1.0"
UNTRANSLATED_PLACEHOLDER = "[UNTRANSLATED]"
SUPPORTED_LOCALES: tuple[Locale, ...] = ("en", "es", "zh")


@dataclass(frozen=True, slots=True)
class LocalizedText:
    en: str
    es: str | None
    zh: str | None

    def get(self, locale: Locale) -> str | None:
        raw = getattr(self, locale)
        if raw is None:
            return None
        cleaned = raw.strip()
        return cleaned if cleaned else None

    def resolve(self, locale: Locale) -> str:
        value = self.get(locale)
        return value if value is not None else UNTRANSLATED_PLACEHOLDER


@dataclass(frozen=True, slots=True)
class ReviewerSignoff:
    reviewer_name: str
    credentials: str
    reviewed_date: str


@dataclass(frozen=True, slots=True)
class Provenance:
    source_system: SourceSystem
    spl_set_id: str | None
    label_revision_date: str | None
    source_url: str | None
    irb_approval_date: str | None
    reviewer_signoff: ReviewerSignoff | None


@dataclass(frozen=True, slots=True)
class InterventionInfo:
    generic_name: str
    brand_name: str | None
    category: LocalizedText
    route: LocalizedText


@dataclass(frozen=True, slots=True)
class TimelineStep:
    id: str
    label: LocalizedText
    detail: LocalizedText


@dataclass(frozen=True, slots=True)
class Schedule:
    dose_mode: DoseMode
    frequency: LocalizedText
    write_in_label: LocalizedText
    timeline_steps: tuple[TimelineStep, ...]


@dataclass(frozen=True, slots=True)
class WriteInField:
    field_id: str
    label: LocalizedText


@dataclass(frozen=True, slots=True)
class CardContent:
    privacy_front_label: LocalizedText
    urgent_triggers: tuple[LocalizedText, ...]
    clinic_triggers: tuple[LocalizedText, ...]
    critical_rule: LocalizedText
    write_in_fields: tuple[WriteInField, ...]
    offline_complete: bool
    qr_secondary_url: str | None


@dataclass(frozen=True, slots=True)
class RiskEntry:
    id: str
    label: LocalizedText
    incidence_percent: float
    tier: RiskTier
    source_section: str


@dataclass(frozen=True, slots=True)
class Actions:
    urgent_911: tuple[LocalizedText, ...]
    call_clinic: tuple[LocalizedText, ...]
    do_not_rules: tuple[LocalizedText, ...]
    cross_reference_pointer: LocalizedText


@dataclass(frozen=True, slots=True)
class ProtocolDocument:
    schema_version: str
    protocol_id: str
    document_type: DocumentType
    status: DocumentStatus
    title: LocalizedText
    summary: LocalizedText | None
    drug_or_intervention: InterventionInfo
    provenance: Provenance
    schedule: Schedule
    card_content: CardContent
    common_risks: tuple[RiskEntry, ...]
    rare_serious_risks: tuple[RiskEntry, ...]
    actions: Actions
    teach_back_prompts: tuple[LocalizedText, ...]
    glossary_refs: tuple[str, ...]
    match_code: str | None


@dataclass(frozen=True, slots=True)
class ReadabilityReport:
    pure_py_fk: float
    textstat_fk: float | None
    effective_fk: float
    max_grade: float
    word_count: int
    sentence_count: int
    disagreement: float | None
    passed: bool
    textstat_status: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "pure_py_fk": round(self.pure_py_fk, 2),
            "textstat_fk": round(self.textstat_fk, 2) if self.textstat_fk is not None else None,
            "effective_fk": round(self.effective_fk, 2),
            "max_grade": self.max_grade,
            "word_count": self.word_count,
            "sentence_count": self.sentence_count,
            "disagreement": round(self.disagreement, 2) if self.disagreement is not None else None,
            "passed": self.passed,
            "textstat_status": self.textstat_status,
        }


@dataclass(frozen=True, slots=True)
class AuditFinding:
    code: str
    severity: FindingSeverity
    field_path: str
    message: str

    def to_dict(self) -> dict[str, str]:
        return {
            "code": self.code,
            "severity": self.severity,
            "field_path": self.field_path,
            "message": self.message,
        }


@dataclass(frozen=True, slots=True)
class DraftBadge:
    required: bool
    asset_key: str
    label: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "required": self.required,
            "asset_key": self.asset_key,
            "label": self.label,
        }


@dataclass(frozen=True, slots=True)
class ContentChunk:
    section_id: str
    heading: str
    paragraphs: tuple[str, ...]
    metadata: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {
            "section_id": self.section_id,
            "heading": self.heading,
            "paragraphs": list(self.paragraphs),
            "metadata": dict(self.metadata),
        }


@dataclass(frozen=True, slots=True)
class CompiledDocument:
    contract_version: str
    protocol_id: str
    document_type: DocumentType
    status: DocumentStatus
    locale: Locale
    version_hash: str
    print_allowed: bool
    draft_badge: DraftBadge | None
    readability: ReadabilityReport
    findings: tuple[AuditFinding, ...]
    sections: tuple[ContentChunk, ...]

    def to_payload_dict(self) -> dict[str, Any]:
        return {
            "contract_version": self.contract_version,
            "protocol_id": self.protocol_id,
            "document_type": self.document_type,
            "status": self.status,
            "locale": self.locale,
            "version_hash": self.version_hash,
            "print_allowed": self.print_allowed,
            "draft_badge": self.draft_badge.to_dict() if self.draft_badge is not None else None,
            "readability": self.readability.to_dict(),
            "findings": [item.to_dict() for item in self.findings],
            "sections": [section.to_dict() for section in self.sections],
        }
