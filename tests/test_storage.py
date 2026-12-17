"""Stored value (SQLite, read-only) must equal a fresh API response.  (Risk R4)"""
from conftest import unique


def test_stor_001_scalar_edit_is_stored_and_matches_api(api, reviewer, seed_case, stored_row):
    case = seed_case()
    cid = case["case_id"]
    assert api.patch(f"/cases/{cid}", reviewer, {"patient_age": 61, "reporter_type": 2}).status_code == 200

    fresh = api.get(f"/cases/{cid}", reviewer).json()
    row, _ = stored_row(cid)
    assert row["patient_age"] == fresh["patient_age"] == 61
    assert int(row["reporter_type"]) == fresh["reporter_type"] == 2
    assert row["receipt_date"] == fresh["receipt_date"]


def test_stor_002_added_event_is_stored_and_siblings_untouched(api, reviewer, seed_case, stored_row):
    case = seed_case()
    cid = case["case_id"]
    term = unique("added")
    resp = api.patch(f"/cases/{cid}", reviewer, {"events": [{"term": term, "serious": True, "onset_date": "2026-01-02"}]})
    assert resp.status_code == 200

    fresh = api.get(f"/cases/{cid}", reviewer).json()
    _, rows = stored_row(cid)
    assert [r["record_id"] for r in rows] == [e["record_id"] for e in fresh["events"]]
    assert [r["term"] for r in rows] == [e["term"] for e in fresh["events"]]
    assert term in [r["term"] for r in rows]
    for before, row in zip(case["events"], rows):          # the two seeded events are unchanged
        assert (row["record_id"], row["term"], bool(row["serious"]), row["onset_date"]) == \
               (before["record_id"], before["term"], before["serious"], before["onset_date"])


def test_stor_003_deleted_event_is_gone_from_db_and_api(api, reviewer, seed_case, stored_row):
    case = seed_case()
    cid = case["case_id"]
    gone, kept = case["events"]
    assert api.patch(f"/cases/{cid}", reviewer, {"deleted_record_ids": [gone["record_id"]]}).status_code == 200
    _, rows = stored_row(cid)
    assert [r["record_id"] for r in rows] == [kept["record_id"]]
    assert [e["record_id"] for e in api.get(f"/cases/{cid}", reviewer).json()["events"]] == [kept["record_id"]]


    