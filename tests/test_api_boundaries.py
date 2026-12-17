"""Catalog rule boundaries and 'a rejected edit keeps saved data'.  (Risk R1 / R3)"""
from datetime import date

import pytest

from contract import assert_contract
from conftest import unique


def _patch(api, reviewer, case_id, body):
    return api.patch(f"/cases/{case_id}", reviewer, body)


# --- patient_age: 0..120 inclusive (catalog.json) -------------------------------------------------
@pytest.mark.parametrize("age", [0, 1, 119, pytest.param(120, marks=pytest.mark.xfail(
    strict=True, raises=AssertionError, reason="Finding A: open defect, see evidence/FINDINGS.md"))])
def test_bound_001_age_accepted(api, reviewer, seed_case, age):
    case = seed_case()
    resp = _patch(api, reviewer, case["case_id"], {"patient_age": age})
    assert resp.status_code == 200, f"age {age} should be accepted: {resp.text}"
    assert resp.json()["patient_age"] == age


@pytest.mark.parametrize("age", [-1, 121])
def test_bound_002_age_rejected(api, reviewer, seed_case, age):
    case = seed_case()
    resp = _patch(api, reviewer, case["case_id"], {"patient_age": age})
    assert resp.status_code == 422
    assert_contract(resp, "/cases/{case_id}", "PATCH")
    assert resp.json()["errors"][0]["field"] == "patient_age"
    assert api.get(f"/cases/{case['case_id']}", reviewer).json()["patient_age"] == 40


def test_bound_003_age_can_be_cleared_to_null(api, reviewer, seed_case):
    case = seed_case()
    resp = _patch(api, reviewer, case["case_id"], {"patient_age": None})
    assert resp.status_code == 200 and resp.json()["patient_age"] is None


# --- event term: max 255 characters ---------------------------------------------------------------
def test_bound_004_term_255_accepted_256_rejected(api, reviewer, seed_case):
    case = seed_case()
    ok = _patch(api, reviewer, case["case_id"], {"events": [{"term": "a" * 255, "serious": False}]})
    assert ok.status_code == 200
    bad = _patch(api, reviewer, case["case_id"], {"events": [{"term": "a" * 256, "serious": False}]})
    assert bad.status_code == 422
    assert bad.json()["errors"][0]["field"] == "events[0].term"


def test_bound_005_blank_term_rejected(api, reviewer, seed_case):
    case = seed_case()
    resp = _patch(api, reviewer, case["case_id"], {"events": [{"term": "  ", "serious": False}]})
    assert resp.status_code == 422


# --- onset date: not before receipt date minus 10 years -----------------------------------------
def test_bound_006_onset_exactly_ten_years_before_receipt_accepted_one_day_earlier_rejected(api, reviewer, seed_case):
    case = seed_case(receipt_date="2026-03-14", events=[])
    cid = case["case_id"]
    ok = _patch(api, reviewer, cid, {"events": [{"term": unique(), "serious": False, "onset_date": "2016-03-14"}]})
    assert ok.status_code == 200, ok.text
    bad = _patch(api, reviewer, cid, {"events": [{"term": unique(), "serious": False, "onset_date": "2016-03-13"}]})
    assert bad.status_code == 422
    assert bad.json()["errors"][0]["field"] == "events[0].onset_date"


# --- receipt date: not in the future --------------------------------------------------------------
def test_bound_007_receipt_today_accepted_tomorrow_rejected(api, reviewer, seed_case):
    case = seed_case()
    cid = case["case_id"]
    today = date.today()
    assert _patch(api, reviewer, cid, {"receipt_date": today.isoformat()}).status_code == 200
    tomorrow = date.fromordinal(today.toordinal() + 1).isoformat()
    bad = _patch(api, reviewer, cid, {"receipt_date": tomorrow})
    assert bad.status_code == 422
    assert bad.json()["errors"][0]["field"] == "receipt_date"


def test_bound_008_unknown_reporter_code_rejected(api, reviewer, seed_case):
    case = seed_case()
    assert _patch(api, reviewer, case["case_id"], {"reporter_type": 5}).status_code == 200
    assert _patch(api, reviewer, case["case_id"], {"reporter_type": 6}).status_code == 422


# --- a rejected edit preserves everything that was saved -----------------------------------------
def test_bound_009_rejected_edit_preserves_saved_data(api, reviewer, seed_case):
    case = seed_case()
    cid = case["case_id"]
    first = case["events"][0]
    resp = _patch(api, reviewer, cid, {
        "reporter_type": 3,                                   # valid on its own
        "patient_age": 500,                                   # invalid -> whole save must be rejected
        "events": [{"record_id": first["record_id"], "term": "CHANGED", "serious": True}],
    })
    assert resp.status_code == 422
    after = api.get(f"/cases/{cid}", reviewer).json()
    after.pop("updated_at"), case.pop("updated_at")
    assert after == case


def test_bound_010_rejected_edit_does_not_change_updated_at(api, reviewer, seed_case):
    case = seed_case()
    _patch(api, reviewer, case["case_id"], {"patient_age": 121})
    assert api.get(f"/cases/{case['case_id']}", reviewer).json()["updated_at"] == case["updated_at"]


def test_bound_011_unknown_event_id_rejected_and_nothing_changes(api, reviewer, seed_case):
    case = seed_case()
    resp = _patch(api, reviewer, case["case_id"], {"patient_age": 50, "events": [
        {"record_id": 999999, "term": "x", "serious": False}]})
    assert resp.status_code == 422
    assert api.get(f"/cases/{case['case_id']}", reviewer).json()["patient_age"] == 40