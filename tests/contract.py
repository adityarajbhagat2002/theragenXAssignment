"""Validates HTTP responses against openapi.yaml (status, content type, schema)."""
from pathlib import Path

import yaml
from jsonschema import Draft7Validator, FormatChecker

SPEC = yaml.safe_load((Path(__file__).resolve().parents[1] / "openapi.yaml").read_text())


def _convert(node):
    """OpenAPI 3.0 -> JSON Schema: turn `nullable: true` into a type union."""
    if isinstance(node, list):
        return [_convert(n) for n in node]
    if not isinstance(node, dict):
        return node
    node = {k: _convert(v) for k, v in node.items()}
    if node.pop("nullable", False) and "type" in node:
        t = node["type"]
        node["type"] = (t if isinstance(t, list) else [t]) + ["null"]
    return node


COMPONENTS = _convert(SPEC["components"])


def assert_contract(resp, path, method):
    """Checks that the response status is documented and the JSON body matches its schema."""
    responses = SPEC["paths"][path][method.lower()]["responses"]
    status = str(resp.status_code)
    assert status in responses, f"{method} {path}: status {status} not in contract {sorted(responses)}"
    spec_resp = responses[status]
    if "$ref" in spec_resp:  # e.g. #/components/responses/Forbidden
        spec_resp = SPEC["components"]["responses"][spec_resp["$ref"].split("/")[-1]]
    content = spec_resp.get("content")
    if content is None:
        assert resp.content == b"", f"{method} {path} {status}: expected an empty body"
        return
    assert resp.headers.get("content-type", "").startswith("application/json"), resp.headers
    schema = content["application/json"]["schema"]
    root = {"components": COMPONENTS, **_convert(schema)}
    errors = sorted(Draft7Validator(root, format_checker=FormatChecker()).iter_errors(resp.json()),
                    key=lambda e: list(e.path))
    assert not errors, f"{method} {path} {status} schema mismatch: " + "; ".join(
        f"{'/'.join(map(str, e.path)) or '<root>'}: {e.message}" for e in errors[:5])

