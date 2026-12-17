# MiniCase

Read **MiniCase-SDET-Exercise.pdf** in this directory for the assignment and scoring. MiniCase is a local web app for reviewing fictional drug-safety reports. Its extractor runs locally with no model account or API key.

## Run the starter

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

## Explore the workflow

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
| `tests/`, `pyproject.toml` | Empty test directory and suggested test dependencies. |
| `POST /test-api/seed` | Set up an independently identifiable valid case; returns the generated case and IDs. |
| `POST /test-api/reset` | Clears the **whole** instance. Use only on a disposable instance you own, outside concurrent tests. |

For Python-based browser testing, one starting point is `python -m pip install pytest pytest-playwright requests pyyaml`, followed by `python -m playwright install chromium`. Add the exact setup and verification commands for your submission here. The starter intentionally contains no candidate tests or workflow.
---

# SDET submission

## Where to look
| What | Where |
|---|---|
| Risk map (4 risks, results, biggest gap) | `evidence/RISK-MAP.md` |
| Proven defect, fix and before/after output | `evidence/DEFECT-C.md`, `evidence/defect-C-before.txt`, `evidence/defect-C-after.txt` |
| All findings with impact and status | `evidence/FINDINGS.md` |
| Extraction eval: method, thresholds | `evals/README.md` |
| Extraction eval: the three run summaries | `evals/results/run-1/summary.json`, `run-2/`, `run-3/`, combined in `evals/results/eval-summary.md` |
| Tests | `tests/` |

## Run everything with one command
Prerequisites: Python 3.12, git, and network access for pip and the Chromium download.
```sh
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r app/requirements.txt -r requirements-test.txt
python -m playwright install chromium
bash scripts/run_all.sh
```
`scripts/run_all.sh` starts the service on a free port with a temporary SQLite file (it never touches `data/minicase.db`),
runs pytest and then the three-run extraction eval, stops the service, and writes everything to `test-results/`
(`pytest.txt`, `junit.xml`, `eval/`, `server.log`). GitHub Actions runs the same command on every push and pull request
and uploads `test-results/` on success and on failure (`.github/workflows/ci.yml`).

## What makes the run fail (nonzero exit)
- A pytest test fails or errors.
- A test marked `xfail(strict=True)` unexpectedly passes. This means a known defect was fixed and its marker must be removed.
- The evaluator cannot run (service unreachable, bad response, missing label): exit 2.
- A stable eval gate is missed: `receipt_date`, `reporter_type` and `term` below 1.0, or pooled below 0.90: exit 1.
- The service does not become healthy within 30 seconds.

Seven tests are retained as strict expected failures for open defects A, B, D and E (see `evidence/FINDINGS.md`).

## Assumptions and ambiguities
- The brief says an invalid *supplied* value on `POST /cases` returns 422 and creates no case; a null value is allowed. I tested
  both a future receipt date and an unknown reporter code against that rule.
- `POST /test-api/seed` is treated as a write route, so a Reader is expected to get 403 (the starter already does this).
- Event pairing in the eval is by normalised term only; a term that differs in punctuation counts as one missing plus one extra.

## Not done
- Backend statement and branch coverage was not measured (optional in the brief).
- Finding G (UI allows 500 characters, catalog says 255) is listed but has no test.
- The browser test for the biggest remaining gap in `RISK-MAP.md` (a wrong High-confidence extraction saved without review) is described but not written.

## AI use
I used Claude to help plan the work, write the test and eval code, and draft the documents. I ran every command myself.
One independent check: each regression test was run against the unmodified starter first and its failing assertion
saved (`evidence/defect-C-before.txt`) before the fix, then run again after the fix (`evidence/defect-C-after.txt`).

## Time and next check
 - Approximate active time: about 5 hours over 2 sessions
  - Session 1 (about 2.5 h): read the brief and code; set up git, venv and Playwright; API contract, role,
    boundary and storage tests; browser workflow tests; found defects A to E
  - Session 2 (about 2.5 h): defect C fix with before/after evidence; extraction scorer and three eval runs;
    risk map; run_all.sh and GitHub Actions; README and findings
- First check I would add next: the browser test for a wrong High-confidence extraction described in `evidence/RISK-MAP.md`.