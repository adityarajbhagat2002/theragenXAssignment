# MiniCase: automated test suite

[![ci](https://github.com/adityarajbhagat2002/theragenXAssignment/actions/workflows/ci.yml/badge.svg)](https://github.com/adityarajbhagat2002/theragenXAssignment/actions/workflows/ci.yml)

Automated checks for **MiniCase**, a local web app for reviewing fictional drug-safety reports. The suite covers the browser workflow, the HTTP API, stored data and the report extractor, and runs with one command.

| | |
|---|---|
| **Tests** | 68: 61 pass, 7 are expected failures that track open defects |
| **Browser** | Playwright (Chromium): create, edit, add and delete events, reload, compare with the API |
| **Defects** | 1 found, fixed and proven; 5 more documented and kept visible as strict expected failures |
| **Extraction eval** | 10 reports, 3 runs, pooled score 0.94 to 0.97, with every High-confidence error listed |

## Quick start

Requires Python 3.12, git, and network access for pip and the Chromium download.

```sh
python3.12 -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\Activate.ps1
pip install -r app/requirements.txt -r requirements-test.txt
python -m playwright install chromium
bash scripts/run_all.sh
```

`scripts/run_all.sh` starts the service on a free port with a **temporary** database (your `data/minicase.db` is never touched), runs the tests and the three-run extraction evaluation, stops the service, and writes everything to `test-results/`.

| Output | Contents |
|---|---|
| `test-results/pytest.txt`, `junit.xml` | Test results |
| `test-results/eval/` | Evaluation summaries and per-report audit files |
| `test-results/server.log` | Service log |

GitHub Actions runs the same command on every push and pull request, and uploads `test-results/` whether the run passes or fails (`.github/workflows/ci.yml`).

## What is tested

| Area | Files | What it checks |
|---|---|---|
| Browser workflow | `tests/test_browser_workflow.py` | An action in the page survives a reload, matches an independent API read, and leaves untouched values alone |
| API contract | `tests/test_api_contract.py` | Status codes, JSON content type and response shape against `openapi.yaml` |
| Roles | `tests/test_api_roles.py` | 401 without a valid token; Reader is denied write routes |
| Boundaries | `tests/test_api_boundaries.py` | `catalog.json` limits (age 0 to 120, term length, onset date, receipt date); a rejected edit keeps saved data |
| Storage | `tests/test_storage.py` | The SQLite file (opened read-only) equals a fresh API response |
| Regression | `tests/test_regression_events.py` | Saves that combine event changes with other changes |
| Scorer | `tests/test_eval_scoring.py` | The evaluation scoring logic, on synthetic data |
| Extraction eval | `evals/` | The real `POST /extract` scored against `expected/` |

## Defects

**Fixed**

| ID | Defect | Proof |
|---|---|---|
| C | Deleting one event and editing another in one save overwrote a *different* event. The API returned 200, so nothing signalled it. | `evidence/defect-C-before.txt` (fails on the starter), `evidence/defect-C-after.txt` (passes after the fix), `evidence/DEFECT-C.md` |

**Open.** Each has a test marked `xfail(strict=True)`, so the build stays green while the defect stays visible. If one is fixed, its test passes unexpectedly, the strict marker fails the run, and the marker must be removed.

| ID | Defect | Impact | Tests |
|---|---|---|---|
| A | Age 120 is rejected, but the catalog says 0 to 120 inclusive | Medium: a valid value cannot be saved | `test_bound_001_age_accepted[120]` |
| B | An age edit is silently dropped when the same save also includes events | High: a reviewer's edit is lost | `test_reg_002`, `test_ui_007` |
| D | A Reader token can edit a case (`PATCH`), but the contract says 403 | High: authorization bypass | `test_role_005`, `test_role_006` |
| E1 | `POST /cases` accepts a future receipt date | Medium: invalid data stored | `test_api_013` |
| E2 | `POST /cases` accepts an unknown reporter code and stores null | Medium: a supplied value is silently discarded | `test_api_014` |
| G | The page allows 500 characters for a term; the catalog limit is 255 | Low: the server still rejects it | not tested |

All findings, including the three extractor findings, are in `evidence/FINDINGS.md`.

## Extraction evaluation

The extractor is unchanged. Each report is sent to `POST /extract` three times and scored against `expected/`. Events are matched by term in any order; `false`, `0` and `null` are treated as different values. Full rules and thresholds are in `evals/README.md`.

| Field | Run 1 | Run 2 | Run 3 |
|---|---|---|---|
| receipt_date | 1.000 | 1.000 | 1.000 |
| reporter_type | 1.000 | 1.000 | 1.000 |
| patient_age | 0.889 | 0.889 | 0.889 |
| term | 1.000 | 1.000 | 1.000 |
| serious | 0.947 | 1.000 | 0.895 |
| onset_date | 0.895 | 0.895 | 0.895 |
| **pooled** | **0.953** | **0.965** | **0.942** |

Only `serious` varies between runs. The three **High-confidence errors** are the same every time:

| Report | Field | Expected | Extracted | Cause |
|---|---|---|---|---|
| doc-05 | onset date | 2026-02-03 | 2026-03-02 | `03/02/2026` read as month/day |
| doc-08 | onset date | 2026-06-05 | 2026-05-06 | `05/06/2026` read as month/day |
| doc-09 | patient age | 0 | 8 | "8 months" read as 8 years |

## When the run fails

The command exits nonzero if any of these happen:

- a test fails or errors;
- a strict expected failure unexpectedly passes (a known defect was fixed);
- the evaluator cannot run, with exit code 2 (service unreachable, bad response, missing label);
- a stable gate is missed, with exit code 1: `receipt_date`, `reporter_type` or `term` below 1.0, or pooled below 0.90;
- the service is not healthy within 30 seconds.

## Where to look

| What | Where |
|---|---|
| Risk map: four risks, results, biggest gap | `evidence/RISK-MAP.md` |
| Defect C: evidence and fix | `evidence/DEFECT-C.md` |
| All findings | `evidence/FINDINGS.md` |
| Evaluation method and thresholds | `evals/README.md` |
| The three evaluation runs | `evals/results/run-1/`, `run-2/`, `run-3/`, combined in `evals/results/eval-summary.md` |

## Assumptions, limits and next step

**Assumptions**
- An invalid *supplied* value on `POST /cases` returns 422 and creates no case; a null value is allowed. I tested a future receipt date and an unknown reporter code against that rule.
- `POST /test-api/seed` is treated as a write route, so a Reader is expected to get 403 (the starter already does this).
- Evaluation pairing is by normalised term only; a term that differs in punctuation counts as one missing plus one extra.

**Not done**
- Backend statement and branch coverage was not measured.
- Finding G has no test.
- The browser test for a wrong High-confidence extraction saved without review (the biggest gap in `RISK-MAP.md`) is described but not written. **It is the first check I would add next.**

**AI use.** I used Claude to help plan the work, write the test and evaluation code, and draft the documents, and I ran every command myself. One independent check: each regression test was run against the unmodified starter first and its failing output saved (`evidence/defect-C-before.txt`) before the fix, then run again after it (`evidence/defect-C-after.txt`).

**Approximate active time: about 5 hours over 2 sessions.**
- Session 1 (about 2.5 h): read the brief and code; set up git, venv and Playwright; API contract, role, boundary and storage tests; browser tests; found defects A to E.
- Session 2 (about 2.5 h): defect C fix with before and after evidence; extraction scorer and three evaluation runs; risk map; `run_all.sh` and GitHub Actions; README and findings.

---

<details>
<summary><strong>Original starter instructions (unchanged)</strong></summary>

Read **MiniCase-SDET-Exercise.pdf** in this directory for the assignment and scoring. MiniCase is a local web app for reviewing fictional drug-safety reports. Its extractor runs locally with no model account or API key.

### Run the starter

Run commands from the directory containing this README. Use either setup below. The review page is at http://127.0.0.1:8000/ and the health check is at http://127.0.0.1:8000/health. Both methods use `data/minicase.db` in this directory by default.

**Docker Compose**

```sh
docker compose up --build
```

Stop with Ctrl+C. To remove the exercise container and network after stopping, run `docker compose down`. The SQLite file lives in the host-side `data/` directory.

**Local Python** (Python 3.12 is the verified version)

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r app/requirements.txt
python -m uvicorn minicase.main:app --app-dir app --host 127.0.0.1 --port 8000
```

On Windows, use `py -3.12 -m venv .venv` and activate with `.venv\Scripts\Activate.ps1` in PowerShell. Continue with the same pip and Uvicorn commands. To select a separate SQLite file, set `MINICASE_DB` to its absolute path before starting the local server.

### Explore the workflow

1. Open the review page as Reviewer. Paste the contents of `documents/doc-01.txt`, select **Extract**, then **Create case**.
2. Read the case ID. Edit a field, select **Save**, reload and reopen the case. Events can be added and removed in the editor.
3. Compare the result with a fresh API read. To inspect storage, open the host file read-only from the starter directory, for example `sqlite3 "file:data/minicase.db?mode=ro"`.

The API uses `Authorization: Bearer <token>` for the operations in `openapi.yaml` except `GET /health`. The public web page includes the two fictional demo tokens in its role selector.

| Role | Sandbox token | Intended access |
| --- | --- | --- |
| Reviewer | `reviewer-token-7f3a` | Read and write |
| Reader | `reader-token-2c9d` | Read only |

| Resource | Purpose |
| --- | --- |
| `openapi.yaml` | Versioned HTTP contract. Interactive generated docs are at `/docs`. |
| `catalog.json` | Field meanings, limits, required values and code IDs. |
| `documents/`, `expected/` | Ten synthetic input reports and independently supplied reference values. |
| `app/`, `web/` | FastAPI service, local extractor and browser UI. |
| `tests/`, `pyproject.toml` | Test directory and suggested test dependencies. |
| `POST /test-api/seed` | Set up an independently identifiable valid case; returns the generated case and IDs. |
| `POST /test-api/reset` | Clears the **whole** instance. Use only on a disposable instance you own, outside concurrent tests. |

For Python-based browser testing, one starting point is `python -m pip install pytest pytest-playwright requests pyyaml`, followed by `python -m playwright install chromium`.

</details>