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

Retained failing tests are marked `xfail(strict=True)` with the finding ID once the CI step is added.