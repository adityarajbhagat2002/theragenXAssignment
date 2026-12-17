"""Scoring of extraction output against labels. Pure functions, no I/O, no network.

Rules (also documented in evals/README.md):
  * Scalar fields: receipt_date, reporter_type (compared by id), patient_age.
  * Event fields: term, serious, onset_date.
  * Per value:   label present & output present & equal   -> correct
                 label present & output present & differs -> wrong
                 label present & output null/absent       -> missing
                 label null/absent & output present       -> extra
                 both null/absent                         -> absent (counted separately, not scored)
  * Equality is strict about type: False != 0 != None, and True != 1.
    Numbers compare numerically (54 == 54.0); strings compare exactly (no case folding of values).
  * Events are paired one-to-one by NORMALISED TERM, irrespective of order.
    Normalisation: Unicode NFKC, collapse whitespace, strip, casefold. Punctuation is preserved
    ("Grade 3/4" != "Grade 34"; "Hepatic enzyme increased" != "Hepatic enzyme increased.").
  * Duplicates: a label event is paired with the first still-unused output event with the same
    normalised term (label order x output order). Surplus copies on either side stay unmatched.
  * Unmatched LABEL event: each non-null label value (term, serious, onset_date) counts as MISSING.
    Unmatched OUTPUT event: each non-null output value counts as EXTRA. Null values of an unmatched
    event are not counted (there is no counterpart to be "absent" against).
  * Score = correct / (correct + wrong + missing + extra); "N/A" when that denominator is 0.
"""
import unicodedata
from collections import defaultdict

SCALAR_FIELDS = ["receipt_date", "reporter_type", "patient_age"]
EVENT_FIELDS = ["term", "serious", "onset_date"]
ALL_FIELDS = SCALAR_FIELDS + EVENT_FIELDS
KINDS = ["correct", "wrong", "missing", "extra", "absent"]


def new_counts():
    return {f: {k: 0 for k in KINDS} for f in ALL_FIELDS}


def normalize_term(term):
    if term is None:
        return None
    key = " ".join(unicodedata.normalize("NFKC", str(term)).split()).casefold()
    return key or None


def values_equal(a, b):
    if isinstance(a, bool) or isinstance(b, bool):
        return isinstance(a, bool) and isinstance(b, bool) and a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return a == b
    return type(a) is type(b) and a == b


def classify(label_value, output_value):
    if label_value is None and output_value is None:
        return "absent"
    if output_value is None:
        return "missing"
    if label_value is None:
        return "extra"
    return "correct" if values_equal(label_value, output_value) else "wrong"


def _field(obj, name):
    """Output fields look like {"value": x, "confidence": "High"}; return (value, confidence)."""
    node = (obj or {}).get(name) or {}
    return node.get("value"), node.get("confidence")


def pair_events(label_events, output_events):
    """Returns (pairs, unmatched_label_indexes, unmatched_output_indexes)."""
    available = defaultdict(list)
    for j, ev in enumerate(output_events):
        key = normalize_term(_field(ev, "term")[0])
        if key is not None:
            available[key].append(j)
    pairs, used = [], set()
    for i, ev in enumerate(label_events):
        key = normalize_term(ev.get("term"))
        if key is not None and available.get(key):
            j = available[key].pop(0)
            pairs.append((i, j))
            used.add(j)
    matched_labels = {p[0] for p in pairs}
    unmatched_label = [i for i in range(len(label_events)) if i not in matched_labels]
    unmatched_output = [j for j in range(len(output_events)) if j not in used]
    return pairs, unmatched_label, unmatched_output


def score_report(document, label, output):
    """label: expected/doc-xx.json content. output: the object returned by POST /extract.
    Returns {"counts": {...}, "high_confidence_errors": [...]}."""
    counts = new_counts()
    errors = []
    fields = (output or {}).get("fields", {})

    def record(field, kind, expected, actual, confidence, event=None):
        counts[field][kind] += 1
        if kind in ("wrong", "extra") and actual is not None and confidence == "High":
            errors.append({"report": document, "field": field, "kind": kind, "event": event,
                           "expected": expected, "actual": actual})

    for name in SCALAR_FIELDS:
        actual, confidence = _field(fields, name)
        expected = label.get(name)
        record(name, classify(expected, actual), expected, actual, confidence)

    label_events = label.get("events") or []
    output_events = fields.get("events") or []
    pairs, miss_label, extra_output = pair_events(label_events, output_events)

    for i, j in pairs:
        term = label_events[i]["term"]
        for name in EVENT_FIELDS:
            actual, confidence = _field(output_events[j], name)
            expected = label_events[i].get(name)
            kind = "correct" if name == "term" else classify(expected, actual)  # term matched by construction
            record(name, kind, expected, actual, confidence, event=term)
    for i in miss_label:
        for name in EVENT_FIELDS:
            expected = label_events[i].get(name)
            if expected is not None:
                record(name, "missing", expected, None, None, event=label_events[i]["term"])
    for j in extra_output:
        shown = _field(output_events[j], "term")[0]
        for name in EVENT_FIELDS:
            actual, confidence = _field(output_events[j], name)
            if actual is not None:
                record(name, "extra", None, actual, confidence, event=shown)
    return {"counts": counts, "high_confidence_errors": errors}


def merge_counts(counts_list):
    total = new_counts()
    for counts in counts_list:
        for f in ALL_FIELDS:
            for k in KINDS:
                total[f][k] += counts[f][k]
    return total


def score_of(c):
    """c has correct/wrong/missing/extra. Returns a float or the string 'N/A'."""
    denom = c["correct"] + c["wrong"] + c["missing"] + c["extra"]
    return "N/A" if denom == 0 else c["correct"] / denom


def pooled(counts):
    return {k: sum(counts[f][k] for f in ALL_FIELDS) for k in KINDS}


def summarize(counts):
    return {
        "fields": {f: {**counts[f], "score": score_of(counts[f])} for f in ALL_FIELDS},
        "pooled": {**pooled(counts), "score": score_of(pooled(counts))},
    }
