# Defect C: saving "edit one event + delete another" overwrites a sibling event

## Expected behaviour
A reviewer edits event 2 and deletes event 3 in one save. Event 2 gets the edit, event 3 is removed,
and event 1 is not touched.

Supporting requirements
- Brief (page 1): after a save, "check that an untouched value or sibling event survives" and
  "identify events by their stored IDs".
- `openapi.yaml`: `PATCH /cases/{case_id}` takes events with a `record_id`, so an edit is addressed to
  one stored event.

## Observed behaviour (starter)
Seeded events: first, second, third (record_ids e1, e2, e3). One PATCH:
`events: [{record_id: e2, term: "second-EDITED", ...}]`, `deleted_record_ids: [e3]`.
Result: e1.term == "second-EDITED". e2 is unchanged. e3 is deleted.
The API returns 200, so nothing signals the problem.

## Root cause
`app/minicase/cases.py`, `_save_events`: when `deleted` is non-empty, rows were paired with edits by
position (`zip(existing, updates)`) instead of by `record_id`. The first stored row received the first edit.

## Impact
Silent data corruption in a safety case: a different adverse event than the one the reviewer
edited is changed, the intended edit is lost, and the UI shows "Saved." The UI sends only changed rows, so an
ordinary delete-plus-edit reaches this path. High severity, medium likelihood.

## Regression tests
- `tests/test_regression_events.py::test_reg_001_delete_one_event_and_edit_another_keeps_siblings` (API)
- `tests/test_browser_workflow.py::test_ui_006_edit_one_event_and_delete_another_in_one_save` (browser)
- Nearby behaviour that must be preserved: `test_reg_003_edit_event_alone_does_not_touch_siblings`

## Evidence
- Before (starter): `evidence/defect-C-before.txt` -> `AssertionError: sibling event e1 was overwritten`,
  `1 failed`.
- After (fix): `evidence/defect-C-after.txt` -> `2 passed`.
- Command: `cd tests && python -m pytest test_regression_events.py -q --tb=short`

## Fix (focused, `app/minicase/cases.py`)
Update every edited event by its own `record_id`, then delete the requested rows:

```diff
-    if deleted:
-        # Keep the stored rows in step with the list the client sent.
-        for row, ev in zip(existing, updates):
-            _update_event(conn, row["record_id"], ev)
-        conn.executemany("DELETE FROM events WHERE record_id = ?", [(rid,) for rid in deleted])
-    else:
-        for ev in updates:
-            _update_event(conn, ev.record_id, ev)
+    for ev in updates:
+        _update_event(conn, ev.record_id, ev)  # match rows by stored ID, never by position
+    if deleted:
+        conn.executemany("DELETE FROM events WHERE record_id = ?", [(rid,) for rid in deleted])
```