"""Regression tests for saves that combine event changes with other changes.  (Risk R1)"""

import pytest



def test_reg_001_delete_one_event_and_edit_another_keeps_siblings(api, reviewer, seed_case):
    """Defect C. Three events e1,e2,e3. One save: edit e2 and delete e3.
    Expected: e1 untouched, e2 has the edit, e3 gone."""
    case = seed_case(events=[
        {"term": "first", "serious": False},
        {"term": "second", "serious": False},
        {"term": "third", "serious": False},
    ])
    e1, e2, e3 = case["events"]
    resp = api.patch(f"/cases/{case['case_id']}", reviewer, {
        "events": [{"record_id": e2["record_id"], "term": "second-EDITED", "serious": True}],
        "deleted_record_ids": [e3["record_id"]],
    })
    assert resp.status_code == 200, resp.text
    saved = {e["record_id"]: e for e in api.get(f"/cases/{case['case_id']}", reviewer).json()["events"]}
    assert set(saved) == {e1["record_id"], e2["record_id"]}
    assert saved[e1["record_id"]]["term"] == "first", "sibling event e1 was overwritten"
    assert saved[e1["record_id"]]["serious"] is False
    assert saved[e2["record_id"]]["term"] == "second-EDITED"
    assert saved[e2["record_id"]]["serious"] is True


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="Finding B: open defect, see evidence/FINDINGS.md")
def test_reg_002_age_edit_saved_together_with_new_event(api, reviewer, seed_case):
    """Defect B. Changing age and adding an event in the same save must persist both."""
    case = seed_case()
    resp = api.patch(f"/cases/{case['case_id']}", reviewer, {
        "patient_age": 41, "events": [{"term": "new-one", "serious": False}]})
    assert resp.status_code == 200
    saved = api.get(f"/cases/{case['case_id']}", reviewer).json()
    assert saved["patient_age"] == 41, "age edit was silently dropped"
    assert "new-one" in [e["term"] for e in saved["events"]]


def test_reg_003_edit_event_alone_does_not_touch_siblings(api, reviewer, seed_case):
    """Nearby behaviour that is correct today: editing one event with no delete leaves the other alone."""
    case = seed_case()
    e1, e2 = case["events"]
    api.patch(f"/cases/{case['case_id']}", reviewer,
              {"events": [{"record_id": e2["record_id"], "term": "e2-edited", "serious": False}]})
    saved = {e["record_id"]: e for e in api.get(f"/cases/{case['case_id']}", reviewer).json()["events"]}
    assert saved[e1["record_id"]]["term"] == e1["term"]
    assert saved[e2["record_id"]]["term"] == "e2-edited"
