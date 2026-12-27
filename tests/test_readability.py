from __future__ import annotations

from clarifolio.readability import evaluate_readability


def test_plain_language_passes_both_scorers():
    lines = [
        "Take 1 pill, 2 times a day.",
        "Do not stop on your own.",
        "Call 911 if bleeding will not stop.",
        "Call your clinic for bad bruising.",
    ]
    report = evaluate_readability(lines, max_grade=6.0)
    assert report.passed is True
    assert report.pure_py_fk <= 6.0
    assert report.textstat_fk is not None
    assert report.textstat_fk <= 6.0
    assert report.effective_fk == max(report.pure_py_fk, report.textstat_fk)


def test_dense_medical_jargon_fails_gate():
    lines = [
        "Discontinuation of anticoagulant pharmacotherapy precipitates thromboembolic complications requiring immediate hospitalization.",
        "Concomitant administration of nonsteroidal anti-inflammatory medications substantially exacerbates gastrointestinal hemorrhage susceptibility.",
    ]
    report = evaluate_readability(lines, max_grade=6.0)
    assert report.passed is False
    assert report.effective_fk > 6.0


def test_empty_text_fails_safely():
    report = evaluate_readability([], max_grade=6.0)
    assert report.passed is False
    assert report.word_count == 0


def test_decimals_and_abbreviations_do_not_split_sentences():
    report = evaluate_readability(["Dr. Lee said call if bleeding lasts over 2.5 hours."], max_grade=6.0)
    assert report.sentence_count == 1
