#!/usr/bin/env bash
# One command: start an isolated MiniCase service, run every required check, stop the service.
#
#   scripts/run_all.sh [extra pytest args]
#
# Isolation: a throw-away SQLite file in a temp dir and a free port, so it never touches data/minicase.db.
# Exit code is nonzero when ANY of these happens (both checks always run, so evidence exists on failure):
#   - a pytest test fails or errors, or an xfail(strict) test unexpectedly passes
#   - the extraction evaluator breaks (exit 2) or a stable gate is missed (exit 1)
#   - the service does not become healthy
# Evidence is written to test-results/ whether the run passes or fails.
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PYTHON="${PYTHON:-python}"
OUT="$ROOT/test-results"
WORK="$(mktemp -d)"
SERVER_PID=""

cleanup() {
  if [[ -n "$SERVER_PID" ]]; then kill "$SERVER_PID" 2>/dev/null; wait "$SERVER_PID" 2>/dev/null; fi
  rm -rf "$WORK"
}
trap cleanup EXIT

rm -rf "$OUT" && mkdir -p "$OUT"

PORT="$("$PYTHON" -c 'import socket; s = socket.socket(); s.bind(("127.0.0.1", 0)); print(s.getsockname()[1])')"
export MINICASE_DB="$WORK/minicase.db"
export MINICASE_URL="http://127.0.0.1:$PORT"

echo "== starting service on $MINICASE_URL with a temporary database"
(cd "$ROOT" && "$PYTHON" -m uvicorn minicase.main:app --app-dir app --host 127.0.0.1 --port "$PORT" \
  >"$OUT/server.log" 2>&1) &
SERVER_PID=$!

# Wait for /health (polls up to 30 s; no fixed sleep before the first request).
if ! "$PYTHON" - "$MINICASE_URL" <<'EOF'
import sys, time, urllib.request
deadline = time.time() + 30
while time.time() < deadline:
    try:
        if urllib.request.urlopen(sys.argv[1] + "/health", timeout=2).status == 200:
            sys.exit(0)
    except Exception:
        time.sleep(0.2)
sys.exit(1)
EOF
then
  echo "FAIL: service did not become healthy; see test-results/server.log" >&2
  exit 3
fi

echo "== pytest (API, storage, browser, scorer unit tests)"
(cd "$ROOT/tests" && "$PYTHON" -m pytest -q -p no:cacheprovider -rxXfE \
  --junitxml="$OUT/junit.xml" "$@") 2>&1 | tee "$OUT/pytest.txt"
PYTEST_STATUS=${PIPESTATUS[0]}

echo "== extraction evaluation (3 runs against POST /extract)"
(cd "$ROOT" && "$PYTHON" -m evals.run_eval --url "$MINICASE_URL" --runs 3 --out "$OUT/eval" \
  --gate receipt_date=1.0 --gate reporter_type=1.0 --gate term=1.0 --gate pooled=0.90) 2>&1 | tee "$OUT/eval.txt"
EVAL_STATUS=${PIPESTATUS[0]}

echo "== result: pytest exit=$PYTEST_STATUS, eval exit=$EVAL_STATUS (evidence in test-results/)"
if [[ $PYTEST_STATUS -ne 0 || $EVAL_STATUS -ne 0 ]]; then exit 1; fi
exit 0
