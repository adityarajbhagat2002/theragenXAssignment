# Findings
| ID | Finding | Evidence (test) | Impact | Status |
|----|---------|-----------------|--------|--------|
| C | Delete + edit in one save overwrites a sibling event | `test_reg_001`, `test_ui_006` | High: silent data corruption | **Fixed**, see DEFECT-C.md |
| A | Age 120 rejected with 422; catalog says 0 to 120 inclusive (`validation.py`, `>= max`) | `test_bound_001_age_accepted[120]` | Medium: valid value cannot be saved | Open |
| B | Age edit is dropped when the same save includes events (`update_case`, UPDATE omits `patient_age`); API returns 200 | `test_reg_002`, `test_ui_007` | High: silent loss of a reviewer edit | Open |
| D | Reader token can PATCH a case (`main.py` uses `current_role`, not `require_reviewer`); contract lists 403 | `test_role_005`, `test_role_006` | High: authorization bypass | Open |
| E1 | `POST /cases` does not validate supplied values: a future receipt date is accepted with 201 | `test_api_013` | Medium: invalid data stored, brief requires 422 and no case | Open |
| E2 | `POST /cases` with an unknown reporter code returns 201 and stores null instead of 422 | `test_api_014` | Medium: a supplied value is silently discarded | Open |
| G | UI limits term input to 500 characters; catalog max is 255 (`web/app.js`) | not yet tested | Low: server rejects it, the user sees an error | Open, untested |
| X1 | Extractor reads `03/02/2026` as month/day with High confidence; the label is day/month (doc-05, doc-08) | `evals/results` (all 3 runs) | High: wrong onset date with no review flag | Open (extractor is fixed baseline) |
| X2 | Extractor reads "8 months" as age 8 with High confidence; label is 0 (doc-09) | `evals/results` (all 3 runs) | High: infant recorded as 8 years old | Open (extractor is fixed baseline) |
| X3 | `serious` is chosen randomly between true and null at Low confidence (doc-03, doc-07) | `serious` score varied 0.895 to 1.000 across runs | Low: flagged as Low, but it makes runs vary | Open (extractor is fixed baseline) |

Open defects A, B, D, E1 and E2 are kept as tests marked `xfail(strict=True, raises=AssertionError)` with the finding ID in the reason, so a normal run stays green while the bug stays visible. If one of them is fixed, its test passes unexpectedly, the strict marker fails the run, and the marker must be removed. Findings X1 to X3 come from the extraction eval, not from a pytest test.