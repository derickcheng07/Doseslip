from __future__ import annotations

import re
from collections.abc import Sequence
from pathlib import Path

from clarifolio.models import ReadabilityReport

_REPO_ROOT = Path(__file__).resolve().parents[2]
_LOCAL_NLTK_DIR = _REPO_ROOT / "nltk_data"
_WORD_RE = re.compile(r"[A-Za-z0-9']+")
_ABBREV_RE = re.compile(r"\b(?:Dr|Mr|Mrs|Ms|St|vs|e\.g|i\.e)\.", re.IGNORECASE)
_DECIMAL_RE = re.compile(r"(?<=\d)\.(?=\d)")
_SENTENCE_SPLIT_RE = re.compile(r"[.!?]+")
_DISAGREEMENT_THRESHOLD = 0.5


def _count_syllables_rule(word: str) -> int:
    if word.isdigit():
        if word == "911":
            return 3
        return min(3, max(1, len(word)))
    cleaned = re.sub(r"[^a-z]", "", word.lower())
    if not cleaned:
        return 0
    if len(cleaned) <= 3:
        return 1
    trimmed = re.sub(r"(?:[^laeiouy]es|ed|[^laeiouy]e)$", "", cleaned)
    trimmed = re.sub(r"^y", "", trimmed)
    groups = re.findall(r"[aeiouy]{1,2}", trimmed)
    return max(1, len(groups))


def _count_sentences(joined: str, line_count: int) -> int:
    masked = _ABBREV_RE.sub(lambda m: m.group(0).replace(".", ""), joined)
    masked = _DECIMAL_RE.sub("", masked)
    split_count = len([part for part in _SENTENCE_SPLIT_RE.split(masked) if part.strip()])
    return max(1, split_count, line_count)


def _pure_python_fk(lines: Sequence[str]) -> tuple[float, int, int]:
    non_empty = [line.strip() for line in lines if line.strip()]
    if not non_empty:
        return 0.0, 0, 0
    joined = " ".join(non_empty)
    words = _WORD_RE.findall(joined)
    if not words:
        return 0.0, 0, 0
    sentences = _count_sentences(joined, len(non_empty))
    syllables = sum(_count_syllables_rule(word) for word in words)
    grade = 0.39 * (len(words) / sentences) + 11.8 * (syllables / len(words)) - 15.59
    return grade, len(words), sentences


def _run_textstat_fk(text: str) -> tuple[float | None, str]:
    try:
        import nltk
        import textstat
    except ImportError:
        return None, "unavailable"

    if _LOCAL_NLTK_DIR.exists():
        local_path = str(_LOCAL_NLTK_DIR)
        if local_path not in nltk.data.path:
            nltk.data.path.insert(0, local_path)

    try:
        nltk.data.find("corpora/cmudict")
    except LookupError:
        return None, "skipped_missing_cmudict"

    score = float(textstat.flesch_kincaid_grade(text))
    return score, "ok"


def evaluate_readability(lines: Sequence[str], max_grade: float = 6.0) -> ReadabilityReport:
    non_empty = [line.strip() for line in lines if line.strip()]
    pure_fk, word_count, sentence_count = _pure_python_fk(non_empty)
    if word_count == 0:
        return ReadabilityReport(
            pure_py_fk=0.0,
            textstat_fk=None,
            effective_fk=0.0,
            max_grade=max_grade,
            word_count=0,
            sentence_count=0,
            disagreement=None,
            passed=False,
            textstat_status="skipped_empty",
        )

    joined = " ".join(
        line if line.endswith((".", "!", "?")) else f"{line}."
        for line in non_empty
    )
    textstat_fk, textstat_status = _run_textstat_fk(joined)
    if textstat_fk is not None:
        effective_fk = max(pure_fk, textstat_fk)
        disagreement = abs(pure_fk - textstat_fk)
    else:
        effective_fk = pure_fk
        disagreement = None

    return ReadabilityReport(
        pure_py_fk=pure_fk,
        textstat_fk=textstat_fk,
        effective_fk=effective_fk,
        max_grade=max_grade,
        word_count=word_count,
        sentence_count=sentence_count,
        disagreement=disagreement,
        passed=effective_fk <= max_grade,
        textstat_status=textstat_status,
    )


def has_scorer_disagreement(report: ReadabilityReport) -> bool:
    return report.disagreement is not None and report.disagreement > _DISAGREEMENT_THRESHOLD
