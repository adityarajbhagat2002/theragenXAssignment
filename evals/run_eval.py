"""Runs every report in documents/ through POST /extract N times and scores it against expected/.

Exit codes: 0 ok | 1 a stable gate failed | 2 the evaluator itself broke (HTTP/JSON/label problem)

Usage:  python -m evals.run_eval --url http://127.0.0.1:8000 --runs 3 --out evals/results \
            --gate receipt_date=1.0 --gate pooled=0.60
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

import requests

from evals.scoring import ALL_FIELDS, merge_counts, score_report, summarize

ROOT = Path(__file__).resolve().parents[1]
TOKEN = "reviewer-token-7f3a"


class EvalError(Exception):
    pass


def extract(url, text):
    try:
        resp = requests.post(f"{url}/extract", json={"text": text}, timeout=15,
                             headers={"Authorization": f"Bearer {TOKEN}"})
    except requests.RequestException as exc:
        raise EvalError(f"POST /extract failed: {exc}") from exc
    if resp.status_code != 200:
        raise EvalError(f"POST /extract returned {resp.status_code}: {resp.text[:200]}")
    try:
        body = resp.json()
    except ValueError as exc:
        raise EvalError("POST /extract did not return JSON") from exc
    if "fields" not in body or "events" not in body["fields"]:
        raise EvalError(f"unexpected /extract response shape: {str(body)[:200]}")
    return body


def fmt(score):
    return score if isinstance(score, str) else f"{score:.3f}"


def run_once(url, run_no, out_dir):
    run_dir = out_dir / f"run-{run_no}"
    (run_dir / "reports").mkdir(parents=True, exist_ok=True)
    docs = sorted((ROOT / "documents").glob("doc-*.txt"))
    if len(docs) != 10:
        raise EvalError(f"expected 10 documents, found {len(docs)}")
    per_report, all_counts, high_errors = {}, [], []
    for doc in docs:
        label_path = ROOT / "expected" / f"{doc.stem}.json"
        if not label_path.exists():
            raise EvalError(f"missing label file {label_path}")
        label = json.loads(label_path.read_text())
        text = doc.read_text()
        response = extract(url, text)
        scored = score_report(doc.name, label, response)
        per_report[doc.name] = summarize(scored["counts"])["pooled"]
        all_counts.append(scored["counts"])
        high_errors += [{**e, "run": run_no} for e in scored["high_confidence_errors"]]
        (run_dir / "reports" / f"{doc.stem}.json").write_text(json.dumps({
            "document": doc.name, "endpoint": "POST /extract",
            "input_sha256": hashlib.sha256(text.encode()).hexdigest(),
            "label": label, "response": response,            # prediction and confidence kept intact
            "counts": scored["counts"], "high_confidence_errors": scored["high_confidence_errors"],
        }, indent=2))
    summary = {"run": run_no, **summarize(merge_counts(all_counts)),
               "per_report_pooled": per_report, "high_confidence_errors": high_errors}
    (run_dir / "summary.json").write_text(json.dumps(summary, indent=2))
    return summary


def write_report(summaries, out_dir, gates, failures):
    lines = ["# Extraction evaluation (POST /extract, unmodified extractor)", "",
             f"Runs: {len(summaries)}. Score = correct / (correct + wrong + missing + extra); N/A if empty.", "",
             "| Field | " + " | ".join(f"Run {s['run']}" for s in summaries) + " | Min | Max |",
             "|---|" + "---|" * (len(summaries) + 2)]
    for name in ALL_FIELDS + ["pooled"]:
        scores = [s["pooled"]["score"] if name == "pooled" else s["fields"][name]["score"] for s in summaries]
        nums = [x for x in scores if not isinstance(x, str)]
        lo, hi = (fmt(min(nums)), fmt(max(nums))) if nums else ("N/A", "N/A")
        lines.append(f"| {name} | " + " | ".join(fmt(x) for x in scores) + f" | {lo} | {hi} |")
    lines += ["", "## Counts per run (pooled)", "",
              "| Run | correct | wrong | missing | extra | absent |", "|---|---|---|---|---|---|"]
    for s in summaries:
        p = s["pooled"]
        lines.append(f"| {s['run']} | {p['correct']} | {p['wrong']} | {p['missing']} | {p['extra']} | {p['absent']} |")
    lines += ["", "## High-confidence wrong or extra predictions", "",
              "| Run | Report | Field | Kind | Event | Expected | Actual |", "|---|---|---|---|---|---|---|"]
    for s in summaries:
        for e in s["high_confidence_errors"]:
            lines.append(f"| {e['run']} | {e['report']} | {e['field']} | {e['kind']} | {e['event'] or ''} | "
                         f"{json.dumps(e['expected'])} | {json.dumps(e['actual'])} |")
    if not any(s["high_confidence_errors"] for s in summaries):
        lines.append("| - | none | | | | | |")
    lines += ["", "## Gate", ""]
    lines += [f"- {g}" for g in (gates or ["(none configured)"])]
    lines += [f"- FAILED: {f}" for f in failures] or ["- all gates passed"]
    (out_dir / "eval-summary.md").write_text("\n".join(lines) + "\n")
    (out_dir / "eval-summary.json").write_text(json.dumps(
        {"runs": [{k: v for k, v in s.items() if k != "per_report_pooled"} for s in summaries],
         "gates": gates, "failures": failures}, indent=2))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://127.0.0.1:8000")
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--out", default=str(ROOT / "evals" / "results"))
    ap.add_argument("--gate", action="append", default=[], help="NAME=MIN, NAME is a field or 'pooled'; "
                    "checked against the LOWEST score over all runs")
    args = ap.parse_args(argv)
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    try:
        summaries = [run_once(args.url.rstrip("/"), n, out_dir) for n in range(1, args.runs + 1)]
    except EvalError as exc:
        print(f"EVALUATOR ERROR: {exc}", file=sys.stderr)
        return 2
    failures = []
    for gate in args.gate:
        name, minimum = gate.split("=")
        scores = [s["pooled"]["score"] if name == "pooled" else s["fields"][name]["score"] for s in summaries]
        nums = [x for x in scores if not isinstance(x, str)]
        if not nums or min(nums) < float(minimum):
            failures.append(f"{name}: lowest score {fmt(min(nums)) if nums else 'N/A'} < required {minimum}")
    write_report(summaries, out_dir, args.gate, failures)
    print((out_dir / "eval-summary.md").read_text())
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
