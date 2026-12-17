"""Shared fixtures. Every test creates its own records through the API.

Environment variables (all optional):
  MINICASE_URL  base URL of the running service   (default http://127.0.0.1:8000)
  MINICASE_DB   path of the SQLite file the service uses (default data/minicase.db)
"""
import os
import sqlite3
import uuid
from datetime import date, timedelta
from pathlib import Path

import pytest
import requests

ROOT = Path(__file__).resolve().parents[1]
REVIEWER_TOKEN = "reviewer-token-7f3a"
READER_TOKEN = "reader-token-2c9d"


@pytest.fixture(scope="session")
def base_url():
    # Overrides the pytest-base-url fixture used by pytest-playwright.
    return os.environ.get("MINICASE_URL", "http://127.0.0.1:8000").rstrip("/")


@pytest.fixture(scope="session")
def db_file():
    path = Path(os.environ.get("MINICASE_DB", ROOT / "data" / "minicase.db"))
    if not path.exists():
        pytest.fail(f"SQLite file not found: {path}. Set MINICASE_DB to the file the service uses.")
    return path


@pytest.fixture(scope="session")
def reviewer():
    return {"Authorization": f"Bearer {REVIEWER_TOKEN}"}


@pytest.fixture(scope="session")
def reader():
    return {"Authorization": f"Bearer {READER_TOKEN}"}


class Api:
    """Thin wrapper so tests read as: api.get('/cases/MC-0001', reader)."""

    def __init__(self, base_url):
        self.base = base_url
        self.http = requests.Session()

    def call(self, method, path, headers=None, json=None):
        return self.http.request(method, self.base + path, headers=headers, json=json, timeout=10)

    def get(self, path, headers=None):
        return self.call("GET", path, headers)

    def post(self, path, headers=None, json=None):
        return self.call("POST", path, headers, json)

    def patch(self, path, headers=None, json=None):
        return self.call("PATCH", path, headers, json)


@pytest.fixture(scope="session")
def api(base_url):
    return Api(base_url)


def recent(days=30):
    return (date.today() - timedelta(days=days)).isoformat()


def unique(prefix="term"):
    return f"{prefix}-{uuid.uuid4().hex[:8]}"


@pytest.fixture
def seed_case(api, reviewer):
    """Factory: creates an independent, valid case through /test-api/seed."""

    def make(**overrides):
        body = {
            "receipt_date": recent(),
            "reporter_type": 1,
            "patient_age": 40,
            "events": [
                {"term": unique("alpha"), "serious": False, "onset_date": recent(40)},
                {"term": unique("beta"), "serious": True, "onset_date": None},
            ],
        }
        body.update(overrides)
        resp = api.post("/test-api/seed", reviewer, body)
        assert resp.status_code == 201, resp.text
        return resp.json()

    return make


def make_extraction(receipt_date=None, reporter=(1, "Physician"), age=40, events=None, confidence="High"):
    """Builds a structurally valid POST /cases body. Pass None for 'could not determine'."""

    def val(v):
        return {"value": v, "confidence": confidence}

    reporter_field = {"value": reporter[0], "label": reporter[1], "confidence": confidence} if reporter else \
        {"value": None, "label": None, "confidence": None}
    events = [] if events is None else events
    return {"extraction": {"fields": {
        "receipt_date": val(receipt_date if receipt_date is not None else recent()),
        "reporter_type": reporter_field,
        "patient_age": val(age),
        "events": [{"term": val(t), "serious": val(s), "onset_date": val(o)} for t, s, o in events],
    }}}


@pytest.fixture
def stored_row(db_file):
    """Reads one case and its events straight from SQLite, read-only."""

    def read(case_id):
        conn = sqlite3.connect(f"file:{db_file}?mode=ro", uri=True)
        conn.row_factory = sqlite3.Row
        try:
            case = conn.execute("SELECT * FROM cases WHERE case_id = ?", (case_id,)).fetchone()
            events = conn.execute(
                "SELECT * FROM events WHERE case_id = ? ORDER BY record_id", (case_id,)).fetchall()
            return (dict(case) if case else None), [dict(e) for e in events]
        finally:
            conn.close()

    return read