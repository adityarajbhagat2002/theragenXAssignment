# Risk map

| # | Risk | Requirement | Key tests | Level | Result |
|---|------|-------------|-----------|-------|--------|
| R1 | A save loses or corrupts data | Brief: siblings and untouched values survive | `test_reg_001`, `test_reg_002`, `test_ui_006`, `test_ui_007` | API, browser | C fixed, passes. B still fails. |
| R2 | A Reader can change a case | `openapi.yaml`: 403; README: Reader is read-only | `test_role_004`, `test_role_005` | API | Reader PATCH returns 200 (D). Fails. |
| R3 | Invalid values saved or valid ones rejected | `catalog.json`; brief: invalid value gives 422 | `test_bound_001`, `test_api_013` | API | Age 120 rejected (A). Create accepts a future date (E). Fail. |
| R4 | Stored value differs from what is shown | Brief: UI, API and SQLite agree | `test_stor_001`, `test_ui_002`, `test_bound_009` | Storage, browser, API | Pass. |

**Coverage:** 4 of 4 risks have an automated assertion. 1 of 4 passes fully (R4). R1 to R3 each have an open defect listed in `FINDINGS.md`.

## Biggest remaining gap
A wrong High-confidence extraction is measured but never checked after the case is created.

**Failure a green build could miss:** doc-05's `03/02/2026` is read as 2 March with High confidence. The reviewer sees no warning and saves a wrong onset date.

**Assertion to add:** create a case from `doc-05` in the browser and assert the onset date is `2026-02-03` or is marked for review. It fails today, so mark it `xfail(strict=True)` and link finding X1.