# Extraction evaluation (POST /extract, unmodified extractor)

Runs: 3. Score = correct / (correct + wrong + missing + extra); N/A if empty.

| Field | Run 1 | Run 2 | Run 3 | Min | Max |
|---|---|---|---|---|---|
| receipt_date | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| reporter_type | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| patient_age | 0.889 | 0.889 | 0.889 | 0.889 | 0.889 |
| term | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| serious | 0.947 | 1.000 | 0.895 | 0.895 | 1.000 |
| onset_date | 0.895 | 0.895 | 0.895 | 0.895 | 0.895 |
| pooled | 0.953 | 0.965 | 0.942 | 0.942 | 0.965 |

## Counts per run (pooled)

| Run | correct | wrong | missing | extra | absent |
|---|---|---|---|---|---|
| 1 | 82 | 3 | 1 | 0 | 1 |
| 2 | 83 | 3 | 0 | 0 | 1 |
| 3 | 81 | 3 | 2 | 0 | 1 |

## High-confidence wrong or extra predictions

| Run | Report | Field | Kind | Event | Expected | Actual |
|---|---|---|---|---|---|---|
| 1 | doc-05.txt | onset_date | wrong | Hepatic enzyme increased | "2026-02-03" | "2026-03-02" |
| 1 | doc-08.txt | onset_date | wrong | Muscle pain | "2026-06-05" | "2026-05-06" |
| 1 | doc-09.txt | patient_age | wrong |  | 0 | 8 |
| 2 | doc-05.txt | onset_date | wrong | Hepatic enzyme increased | "2026-02-03" | "2026-03-02" |
| 2 | doc-08.txt | onset_date | wrong | Muscle pain | "2026-06-05" | "2026-05-06" |
| 2 | doc-09.txt | patient_age | wrong |  | 0 | 8 |
| 3 | doc-05.txt | onset_date | wrong | Hepatic enzyme increased | "2026-02-03" | "2026-03-02" |
| 3 | doc-08.txt | onset_date | wrong | Muscle pain | "2026-06-05" | "2026-05-06" |
| 3 | doc-09.txt | patient_age | wrong |  | 0 | 8 |

## Gate

- receipt_date=1.0
- reporter_type=1.0
- term=1.0
- pooled=0.90
- all gates passed
