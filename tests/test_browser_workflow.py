"""Reviewer workflow in a real browser.  (Risk R1)

Every test follows the same pattern: act in the page -> reload and reopen the case ->
assert what is displayed -> read the same case through the API -> check an untouched value survives.
"""

import pytest
from playwright.sync_api import expect

from conftest import ROOT
from pages import (assert_ui_matches_api, created_case_id, event_row, open_case, reload_and_reopen,
                   save)

DOC_01 = ROOT / "documents" / "doc-01.txt"


def api_case(api, reviewer, case_id):
    resp = api.get(f"/cases/{case_id}", reviewer)
    assert resp.status_code == 200
    return resp.json()


def test_ui_001_create_case_from_report_survives_reload(page, api, reviewer):
    page.goto("/")
    page.locator("#report-text").fill(DOC_01.read_text())
    page.get_by_role("button", name="Extract").click()
    expect(page.get_by_test_id("extract-result")).to_contain_text("Events found")
    page.get_by_role("button", name="Create case").click()
    expect(page.get_by_test_id("extract-result")).to_contain_text("Created MC-")
    case_id = created_case_id(page)

    reload_and_reopen(page, case_id)
    case = api_case(api, reviewer, case_id)
    assert case["events"], "the report should have produced at least one event"
    assert_ui_matches_api(page, case)


def test_ui_002_edit_scalar_survives_reload_and_untouched_values_survive(page, api, reviewer, seed_case):
    case = seed_case()
    cid = case["case_id"]
    open_case(page, cid)

    page.locator("#patient_age").fill("63")
    save(page)

    reload_and_reopen(page, cid)
    assert page.locator("#patient_age").input_value() == "63"
    fresh = api_case(api, reviewer, cid)
    assert fresh["patient_age"] == 63
    # untouched values and sibling events are exactly as seeded
    assert fresh["receipt_date"] == case["receipt_date"]
    assert fresh["reporter_type"] == case["reporter_type"]
    assert fresh["events"] == case["events"]
    assert_ui_matches_api(page, fresh)


def test_ui_003_change_reporter_type_survives_reload(page, api, reviewer, seed_case):
    case = seed_case(reporter_type=1)
    cid = case["case_id"]
    open_case(page, cid)

    page.locator("#reporter_type").select_option("5")
    save(page)

    reload_and_reopen(page, cid)
    assert page.locator("#reporter_type").input_value() == "5"
    fresh = api_case(api, reviewer, cid)
    assert fresh["reporter_type"] == 5
    assert fresh["patient_age"] == case["patient_age"]
    assert_ui_matches_api(page, fresh)


def test_ui_004_add_event_survives_reload_and_siblings_untouched(page, api, reviewer, seed_case):
    case = seed_case()
    cid = case["case_id"]
    original_ids = [e["record_id"] for e in case["events"]]
    open_case(page, cid)

    page.get_by_role("button", name="Add event").click()
    new_row = page.locator("#events tbody tr").last
    new_row.get_by_label("Reported Term").fill("Added by browser test")
    new_row.get_by_label("Serious").check()
    new_row.get_by_label("Onset Date").fill("2026-02-01")
    save(page)

    reload_and_reopen(page, cid)
    fresh = api_case(api, reviewer, cid)
    assert len(fresh["events"]) == 3
    added = [e for e in fresh["events"] if e["record_id"] not in original_ids]
    assert len(added) == 1
    assert (added[0]["term"], added[0]["serious"], added[0]["onset_date"]) == \
           ("Added by browser test", True, "2026-02-01")
    assert fresh["events"][:2] == case["events"]            # siblings untouched, same stored IDs
    assert_ui_matches_api(page, fresh)


def test_ui_005_delete_event_survives_reload_and_siblings_untouched(page, api, reviewer, seed_case):
    case = seed_case(events=[
        {"term": "keep-one", "serious": False},
        {"term": "keep-two", "serious": True},
        {"term": "remove-me", "serious": False},
    ])
    cid = case["case_id"]
    e1, e2, e3 = case["events"]
    open_case(page, cid)

    event_row(page, e3["record_id"]).get_by_role("button", name="Delete").click()
    save(page)

    reload_and_reopen(page, cid)
    expect(event_row(page, e3["record_id"])).to_have_count(0)
    fresh = api_case(api, reviewer, cid)
    assert fresh["events"] == [e1, e2]
    assert_ui_matches_api(page, fresh)


def test_ui_006_edit_one_event_and_delete_another_in_one_save(page, api, reviewer, seed_case):
    """UI-level proof of defect C: the edit must land on e2 and e1 must stay untouched."""
    case = seed_case(events=[
        {"term": "first", "serious": False},
        {"term": "second", "serious": False},
        {"term": "third", "serious": False},
    ])
    cid = case["case_id"]
    e1, e2, e3 = case["events"]
    open_case(page, cid)

    event_row(page, e2["record_id"]).get_by_label("Reported Term").fill("second-EDITED")
    event_row(page, e3["record_id"]).get_by_role("button", name="Delete").click()
    save(page)

    reload_and_reopen(page, cid)
    fresh = {e["record_id"]: e for e in api_case(api, reviewer, cid)["events"]}
    assert set(fresh) == {e1["record_id"], e2["record_id"]}
    assert fresh[e1["record_id"]]["term"] == "first", "sibling event was overwritten"
    assert fresh[e2["record_id"]]["term"] == "second-EDITED"
    assert_ui_matches_api(page, api_case(api, reviewer, cid))


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="Finding B: open defect, see evidence/FINDINGS.md")
def test_ui_007_age_and_new_event_saved_together(page, api, reviewer, seed_case):
    """UI-level proof of defect B: both edits in one save must persist."""
    case = seed_case()
    cid = case["case_id"]
    open_case(page, cid)

    page.locator("#patient_age").fill("52")
    page.get_by_role("button", name="Add event").click()
    page.locator("#events tbody tr").last.get_by_label("Reported Term").fill("with-age-change")
    save(page)

    reload_and_reopen(page, cid)
    fresh = api_case(api, reviewer, cid)
    assert fresh["patient_age"] == 52, "age edit was silently dropped"
    assert "with-age-change" in [e["term"] for e in fresh["events"]]


def test_ui_008_rejected_save_shows_error_and_keeps_saved_data(page, api, reviewer, seed_case):
    case = seed_case()
    cid = case["case_id"]
    open_case(page, cid)

    page.locator("#patient_age").fill("500")
    page.get_by_role("button", name="Save").click()
    expect(page.locator("#message")).to_contain_text("Save failed")

    reload_and_reopen(page, cid)
    assert page.locator("#patient_age").input_value() == str(case["patient_age"])
    fresh = api_case(api, reviewer, cid)
    fresh.pop("updated_at"), case.pop("updated_at")
    assert fresh == case
