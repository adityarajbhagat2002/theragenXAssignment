"""API contract tests: status, content type and response schema from openapi.yaml.  (Risk R3)"""
import pytest
import json
from pathlib import Path

from contract import assert_contract
from conftest import make_extraction, recent

DOC = Path(__file__).resolve().parents[1] / "documents" / "doc-01.txt"


def test_api_001_health_ok(api):
    resp = api.get("/health")
    assert_contract(resp, "/health", "GET")
    assert resp.json() == {"status": "ok"}


def test_api_002_seed_returns_case_matching_schema(seed_case):
    case = seed_case()
    assert case["case_id"].startswith("MC-")
    assert len(case["events"]) == 2


def test_api_003_get_case_matches_schema(api, reader, seed_case):
    case = seed_case()
    resp = api.get(f"/cases/{case['case_id']}", reader)
    assert_contract(resp, "/cases/{case_id}", "GET")
    assert resp.json() == case


def test_api_004_list_cases_matches_schema_and_contains_case(api, reader, seed_case):
    case = seed_case()
    resp = api.get("/cases", reader)
    assert_contract(resp, "/cases", "GET")
    row = next(c for c in resp.json() if c["case_id"] == case["case_id"])
    assert row["event_count"] == 2


def test_api_005_unknown_case_is_404_errors_shape(api, reader):
    resp = api.get("/cases/MC-9999", reader)
    assert_contract(resp, "/cases/{case_id}", "GET")
    assert resp.status_code == 404


def test_api_006_codelist_ok_and_unknown_404(api, reader):
    ok = api.get("/codelists/reporter_types", reader)
    assert_contract(ok, "/codelists/{name}", "GET")
    assert {e["id"] for e in ok.json()} == {1, 2, 3, 4, 5}
    missing = api.get("/codelists/nope", reader)
    assert_contract(missing, "/codelists/{name}", "GET")
    assert missing.status_code == 404


def test_api_007_extract_success_matches_schema(api, reviewer):
    resp = api.post("/extract", reviewer, {"text": DOC.read_text()})
    assert_contract(resp, "/extract", "POST")
    assert resp.status_code == 200


def test_api_008_extract_blank_text_rejected_422(api, reviewer):
    resp = api.post("/extract", reviewer, {"text": "   "})
    assert_contract(resp, "/extract", "POST")
    assert resp.status_code == 422


def test_api_009_extract_missing_text_rejected_422(api, reviewer):
    resp = api.post("/extract", reviewer, {})
    assert_contract(resp, "/extract", "POST")
    assert resp.status_code == 422


def test_api_010_create_case_success_matches_schema(api, reviewer):
    body = make_extraction(events=[("Nausea", False, recent(5))])
    resp = api.post("/cases", reviewer, body)
    assert_contract(resp, "/cases", "POST")
    assert resp.status_code == 201
    case = resp.json()
    assert case["reporter_type"] == 1 and case["patient_age"] == 40
    assert [e["term"] for e in case["events"]] == ["Nausea"]


def test_api_011_create_case_allows_null_required_value(api, reviewer):
    """Brief: a value the extractor could not determine may be null, even if required."""
    body = make_extraction(age=None, reporter=None)
    body["extraction"]["fields"]["receipt_date"] = {"value": None, "confidence": None}
    resp = api.post("/cases", reviewer, body)
    assert_contract(resp, "/cases", "POST")
    assert resp.status_code == 201
    assert resp.json()["receipt_date"] is None and resp.json()["reporter_type"] is None


def test_api_012_create_case_structurally_invalid_rejected_and_not_created(api, reviewer, reader):
    before = [c["case_id"] for c in api.get("/cases", reader).json()]
    resp = api.post("/cases", reviewer, {"extraction": {}})
    assert_contract(resp, "/cases", "POST")
    assert resp.status_code == 422
    assert [c["case_id"] for c in api.get("/cases", reader).json()] == before


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="Finding E1: open defect, see evidence/FINDINGS.md")
def test_api_013_create_case_future_receipt_date_rejected_and_not_created(api, reviewer, reader):
    """Brief: an invalid supplied value returns 422 and creates no case."""
    before = [c["case_id"] for c in api.get("/cases", reader).json()]
    resp = api.post("/cases", reviewer, make_extraction(receipt_date="2999-01-01"))
    assert resp.status_code == 422, f"got {resp.status_code}: {resp.text}"
    assert_contract(resp, "/cases", "POST")
    assert [c["case_id"] for c in api.get("/cases", reader).json()] == before


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="Finding E2: open defect, see evidence/FINDINGS.md")
def test_api_014_create_case_unknown_reporter_code_rejected(api, reviewer):
    resp = api.post("/cases", reviewer, make_extraction(reporter=(99, "Nobody")))
    assert resp.status_code == 422, f"got {resp.status_code}: {resp.text}"
