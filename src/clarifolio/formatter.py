from __future__ import annotations

import json

from clarifolio.models import CompiledDocument


def render_json(compiled: CompiledDocument) -> str:
    return json.dumps(compiled.to_payload_dict(), indent=2, ensure_ascii=False)


def render_terminal(compiled: CompiledDocument) -> str:
    lines: list[str] = [
        "=" * 72,
        f"CLARIFOLIO COMPILED OUTPUT | {compiled.protocol_id} | {compiled.locale.upper()}",
        f"CONTRACT: v{compiled.contract_version} | HASH: {compiled.version_hash} | STATUS: {compiled.status.upper()}",
        f"PRINT ALLOWED: {'YES' if compiled.print_allowed else 'NO'}",
    ]
    if compiled.draft_badge is not None:
        lines.append(
            f"BADGE SLOT [{compiled.draft_badge.asset_key}]: {compiled.draft_badge.label}"
        )
    lines.append("=" * 72)

    rb = compiled.readability
    ts_display = f"{rb.textstat_fk:.2f}" if rb.textstat_fk is not None else rb.textstat_status
    disagree_display = f"{rb.disagreement:.2f}" if rb.disagreement is not None else "n/a"
    lines.extend(
        [
            "",
            "[Readability Gate]",
            (
                f"  pure_py_fk={rb.pure_py_fk:.2f} | textstat_fk={ts_display} | "
                f"effective_fk={rb.effective_fk:.2f} / max {rb.max_grade:.1f} | "
                f"diff={disagree_display} | {'PASS' if rb.passed else 'FAIL'}"
            ),
            f"  words={rb.word_count} | sentences={rb.sentence_count}",
        ]
    )

    for section in compiled.sections:
        lines.extend(["", f"[{section.heading}]"])
        for paragraph in section.paragraphs:
            lines.append(f"  {paragraph}")

    lines.extend(["", "[Compliance Findings]"])
    if not compiled.findings:
        lines.append("  None.")
    else:
        for item in compiled.findings:
            lines.append(
                f"  - [{item.severity.upper()}] {item.code} ({item.field_path}): {item.message}"
            )

    lines.append("")
    return "\n".join(lines)
