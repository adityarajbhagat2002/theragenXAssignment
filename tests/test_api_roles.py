"""Authentication and role behaviour.  (Risk R2)"""
import pytest

from contract import assert_contract
from conftest import make_extraction


def test_role_001_missing_token_is_401(api):
    resp = api.get("/cases")
    assert_contract(resp, "/cases", "GET")
    assert resp.status_code == 401


def test_role_002_invalid_token_is_401(api):
    resp = api.get("/cases", {"Authorization": "Bearer not-a-real-token"})
    assert resp.status_code == 401
    assert "errors" in resp.json()


def test_role_003_reader_can_read(api, reader, seed_case):
    case = seed_case()
    assert api.get(f"/cases/{case['case_id']}", reader).status_code == 200
    assert api.get("/cases", reader).status_code == 200


@pytest.mark.parametrize("method,path,body", [
    ("POST", "/extract", {"text": "x"}),
    ("POST", "/cases", make_extraction()),
    ("POST", "/test-api/seed", {}),
])
def test_role_004_reader_denied_write_routes(api, reader, method, path, body):
    resp = api.call(method, path, reader, body)
    assert resp.status_code == 403, resp.text
    assert_contract(resp, path, method)


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="Finding D: open defect, see evidence/FINDINGS.md")
def test_role_005_reader_cannot_patch_case(api, reader, seed_case):
    case = seed_case()
    resp = api.patch(f"/cases/{case['case_id']}", reader, {"patient_age": 77})
    assert resp.status_code == 403, f"reader PATCH returned {resp.status_code}"
    assert_contract(resp, "/cases/{case_id}", "PATCH")


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="Finding D: open defect, see evidence/FINDINGS.md")
def test_role_006_denied_reader_patch_leaves_data_unchanged(api, reader, reviewer, seed_case):
    case = seed_case()
    api.patch(f"/cases/{case['case_id']}", reader, {"patient_age": 77})
    after = api.get(f"/cases/{case['case_id']}", reviewer).json()
    assert after["patient_age"] == case["patient_age"]


def test_role_007_reviewer_can_patch(api, reviewer, seed_case):
    case = seed_case()
    resp = api.patch(f"/cases/{case['case_id']}", reviewer, {"patient_age": 41})
    assert_contract(resp, "/cases/{case_id}", "PATCH")
    assert resp.status_code == 200 and resp.json()["patient_age"] == 41
