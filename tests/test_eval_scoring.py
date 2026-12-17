"""Deterministic tests of the scoring logic with synthetic fixtures (no service, no extractor).  (Risk R5)"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from evals.scoring import (merge_counts, normalize_term, pair_events, score_of, score_report,summarize, values_equal)


def label(rd="2026-03-14", rt=1, age=54, events=()):
    return {"receipt_date": rd, "reporter_type": rt, "patient_age": age, "events": list(events)}


def ev(term, serious=False, onset="2026-03-10"):
    return {"term": term, "serious": serious, "onset_date": onset}


def out(rd=("2026-03-14", "High"), rt=(1, "High"), age=(54, "High"), events=()):
    def val(pair):
        return {"value": pair[0], "confidence": pair[1]}
    return {"fields": {"receipt_date": val(rd), "reporter_type": val(rt), "patient_age": val(age),
                       "events": [{"term": val(t), "serious": val(s), "onset_date": val(o)} for t, s, o in events]}}


def oev(term, serious=False, onset="2026-03-10", conf="High"):
    return ((term, conf), (serious, conf), (onset, conf))


def c(result, field):
    return result["counts"][field]


def test_eval_001_perfect_output_is_all_correct():
    r = score_report("d", label(events=[ev("A"), ev("B")]), out(events=[oev("A"), oev("B")]))
    s = summarize(r["counts"])
    assert s["pooled"]["wrong"] == s["pooled"]["missing"] == s["pooled"]["extra"] == 0
    assert s["pooled"]["correct"] == 3 + 6
    assert s["pooled"]["score"] == 1.0 and r["high_confidence_errors"] == []


def test_eval_002_event_order_does_not_matter():
    r = score_report("d", label(events=[ev("A", True), ev("B", False)]),
                     out(events=[oev("B", False), oev("A", True)]))
    assert summarize(r["counts"])["pooled"]["score"] == 1.0


def test_eval_003_false_zero_and_missing_are_distinct():
    r = score_report("d", label(age=0, events=[ev("A", False, None)]),
                     out(age=(None, None), events=[(("A", "High"), (None, None), (None, None))]))
    assert c(r, "patient_age")["missing"] == 1            # label 0, output null: zero is a real value
    assert c(r, "serious")["missing"] == 1                # label False, output null
    assert c(r, "onset_date")["absent"] == 1              # both null


def test_eval_004_zero_and_false_are_correct_when_equal():
    r = score_report("d", label(age=0, events=[ev("A", False)]), out(age=(0, "High"), events=[oev("A", False)]))
    assert c(r, "patient_age")["correct"] == 1 and c(r, "serious")["correct"] == 1


def test_eval_005_bool_and_int_are_not_interchangeable():
    assert not values_equal(False, 0) and not values_equal(True, 1) and not values_equal(0, None)
    assert values_equal(54, 54.0) and values_equal("x", "x") and not values_equal("1", 1)
    r = score_report("d", label(age=1, events=[ev("A", True)]), out(age=(True, "High"), events=[oev("A", 1)]))
    assert c(r, "patient_age")["wrong"] == 1 and c(r, "serious")["wrong"] == 1


def test_eval_006_extra_when_label_is_null_and_output_has_value():
    r = score_report("d", label(age=None), out(age=(33, "High")))
    assert c(r, "patient_age")["extra"] == 1


def test_eval_007_absent_pair_is_counted_separately_and_outside_the_score():
    r = score_report("d", label(age=None), out(age=(None, None)))
    assert c(r, "patient_age")["absent"] == 1
    assert score_of(c(r, "patient_age")) == "N/A"


def test_eval_008_empty_denominator_is_na():
    assert score_of({"correct": 0, "wrong": 0, "missing": 0, "extra": 0}) == "N/A"
    r = score_report("d", label(rd=None, rt=None, age=None),
                     out(rd=(None, None), rt=(None, None), age=(None, None)))
    assert summarize(r["counts"])["pooled"]["score"] == "N/A"


def test_eval_009_term_normalisation_ignores_case_and_whitespace_only():
    assert normalize_term("  Severe   HEADACHE ") == "severe headache"
    assert normalize_term("Grade 3/4") != normalize_term("Grade 34")
    assert normalize_term("Nausea.") != normalize_term("Nausea")
    assert normalize_term(None) is None and normalize_term("   ") is None


def test_eval_010_punctuation_difference_is_unmatched_so_missing_plus_extra():
    r = score_report("d", label(events=[ev("Grade 3/4 rash")]), out(events=[oev("Grade 34 rash")]))
    assert c(r, "term")["missing"] == 1 and c(r, "term")["extra"] == 1 and c(r, "term")["correct"] == 0
    assert c(r, "serious")["missing"] == 1 and c(r, "serious")["extra"] == 1   # False is a value, not absence
    assert c(r, "onset_date")["missing"] == 1 and c(r, "onset_date")["extra"] == 1


def test_eval_011_duplicate_terms_pair_one_to_one():
    pairs, miss, extra = pair_events([ev("Nausea"), ev("Nausea")], [{"term": {"value": "Nausea"}}])
    assert len(pairs) == 1 and miss == [1] and extra == []
    pairs, miss, extra = pair_events([{"term": "N"}], [{"term": {"value": "n"}}, {"term": {"value": "N "}}])
    assert pairs == [(0, 0)] and miss == [] and extra == [1]


def test_eval_012_unmatched_label_event_counts_each_non_null_value_as_missing():
    r = score_report("d", label(events=[ev("Only in label", True, "2026-01-01"), ev("Kept", False, None)]),
                     out(events=[oev("Kept", False, None)]))
    assert c(r, "term")["missing"] == 1 and c(r, "serious")["missing"] == 1 and c(r, "onset_date")["missing"] == 1
    assert c(r, "onset_date")["absent"] == 1        # the matched 'Kept' pair has null on both sides


def test_eval_013_unmatched_output_event_counts_non_null_values_as_extra():
    r = score_report("d", label(events=[]), out(events=[oev("Invented", True, None)]))
    assert c(r, "term")["extra"] == 1 and c(r, "serious")["extra"] == 1 and c(r, "onset_date")["extra"] == 0


def test_eval_014_high_confidence_errors_listed_only_for_wrong_or_extra_non_null_high():
    r = score_report(
        "doc-x",
        label(age=54, events=[ev("A", False, "2026-03-10")]),
        out(age=(45, "High"),                                   # wrong, High -> listed
            events=[oev("A", True, "2026-03-10", conf="Low"),   # wrong but Low -> not listed
                    oev("Ghost", True, None, conf="High")]))    # extra, High -> listed (term + serious)
    listed = {(e["field"], e["kind"]) for e in r["high_confidence_errors"]}
    assert ("patient_age", "wrong") in listed and ("term", "extra") in listed and ("serious", "extra") in listed
    assert ("serious", "wrong") not in listed
    age_err = next(e for e in r["high_confidence_errors"] if e["field"] == "patient_age")
    assert (age_err["report"], age_err["expected"], age_err["actual"]) == ("doc-x", 54, 45)


def test_eval_015_missing_values_are_never_high_confidence_errors():
    r = score_report("d", label(age=54), out(age=(None, "High")))
    assert c(r, "patient_age")["missing"] == 1 and r["high_confidence_errors"] == []


def test_eval_016_pooled_score_formula():
    r1 = score_report("a", label(age=54), out(age=(54, "High")))
    r2 = score_report("b", label(age=54), out(age=(45, "High")))
    s = summarize(merge_counts([r1["counts"], r2["counts"]]))
    assert s["fields"]["patient_age"]["score"] == pytest.approx(0.5)
    assert s["pooled"]["correct"] == 5 and s["pooled"]["wrong"] == 1
    assert s["pooled"]["score"] == pytest.approx(5 / 6)
