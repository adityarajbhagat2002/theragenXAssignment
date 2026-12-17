# Extraction evaluation
 
The extractor (`app/minicase/extractor.py`) is unchanged. Every run calls the real `POST /extract`.
 
## Run it
```sh
python -m evals.run_eval --url http://127.0.0.1:8000 --runs 3 --out evals/results \
  --gate receipt_date=1.0 --gate reporter_type=1.0 --gate term=1.0 --gate pooled=0.90
cd tests && python -m pytest test_eval_scoring.py -q     # scoring logic, no service needed
```
Exit code 0 = ok, 1 = a gate was missed, 2 = the evaluator broke (service down, bad response, missing label).
 
## Evidence
- `evals/results/eval-summary.md`: the three runs side by side.
- `evals/results/run-N/reports/doc-XX.json`: input hash, label, raw `/extract` response (values and confidence), counts.
 
## Matching rules
- Events are paired one-to-one by term, in any order. Case and extra spaces are ignored; punctuation is kept.
- **Duplicates:** each expected event takes the first unused output event with the same term. Surplus copies stay unmatched.
- **Unmatched events:** each non-null value of an unmatched expected event counts as *missing*; of an unmatched output event, *extra*.
- `false`, `0` and `null` are different values. A pair of nulls is counted as *absent* and left out of the score.
- Per value: *correct* (equal), *wrong* (both present, different), *missing* (label only), *extra* (output only).
- Score = correct / (correct + wrong + missing + extra), `N/A` if that is 0.
 
## Results (3 runs, 10 reports)
| Field | Run 1 | Run 2 | Run 3 | Range |
|---|---|---|---|---|
| receipt_date | 1.000 | 1.000 | 1.000 | stable |
| reporter_type | 1.000 | 1.000 | 1.000 | stable |
| patient_age | 0.889 | 0.889 | 0.889 | stable |
| term | 1.000 | 1.000 | 1.000 | stable |
| serious | 0.947 | 1.000 | 0.895 | 0.895 to 1.000 |
| onset_date | 0.895 | 0.895 | 0.895 | stable |
| **pooled** | 0.953 | 0.965 | 0.942 | 0.942 to 0.965 |
 
Only `serious` varies: on two Low-confidence events the extractor picks randomly between true and null.
 
**High-confidence errors** (the same in all 3 runs):
| Report | Field | Expected | Actual |
|---|---|---|---|
| doc-05 | onset_date | 2026-02-03 | 2026-03-02 |
| doc-08 | onset_date | 2026-06-05 | 2026-05-06 |
| doc-09 | patient_age | 0 | 8 |
 
Causes: `03/02/2026` and `05/06/2026` are read as month/day (the labels are day/month), and "8 months" is read as 8 years.
 
## Thresholds
- **CI gate:** `receipt_date`, `reporter_type`, `term` = 1.0 and pooled >= 0.90. These never varied, and even if both random values come back null pooled is 0.930, so the gate cannot flake. Trade-off: it will not catch a small drop in `serious` or `onset_date`.
- **Release bar (not met today):** pooled >= 0.95 in every run and no High-confidence errors. A High-confidence error is not flagged for review, so it costs more than its share of the score. Trade-off: this blocks release until date-format and age-unit handling are fixed.
 