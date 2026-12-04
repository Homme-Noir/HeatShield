"""US05b API documentation: every request and success response has an example, and the examples work.

Criteria 2, 3 and 5: request fields and supported values are described with examples, example
successful JSON responses are documented, and the documented examples are checked against the
implemented API by sending them to it.
"""

import json
import re

import pytest

METHODS = ("get", "post", "patch", "put", "delete")
REF = re.compile(r"#/components/schemas/([A-Za-z0-9_]+)")


@pytest.fixture
def spec(client):
    return client.get("/openapi.json").get_json()


def operations(spec):
    return [
        (method, path, op) for path, item in spec["paths"].items() for method, op in item.items() if method in METHODS
    ]


def has_example(node, schemas, seen=()):
    """True when the node, or a schema it refers to, carries an example."""
    text = json.dumps(node)
    if '"example' in text:
        return True
    return any(
        has_example(schemas[name], schemas, (*seen, name)) for name in set(REF.findall(text)) if name not in seen
    )


def test_every_success_response_has_an_example(spec):
    schemas = spec["components"]["schemas"]
    missing = [
        f"{method.upper()} {path} {code}"
        for method, path, op in operations(spec)
        for code, response in op["responses"].items()
        if code.startswith("2") and not ("content" in response and has_example(response["content"], schemas))
    ]
    assert missing == []


def test_every_write_documents_its_body_with_an_example(spec):
    schemas = spec["components"]["schemas"]
    missing = [
        f"{method.upper()} {path}"
        for method, path, op in operations(spec)
        if method in ("post", "patch", "put") and not ("requestBody" in op and has_example(op["requestBody"], schemas))
    ]
    assert missing == []


def example_body(spec, method, path):
    """The documented request example: the body's own example, or one built from its fields' examples."""
    content = spec["paths"][path][method]["requestBody"]["content"]["application/json"]
    if "example" in content:
        return content["example"]
    schema = content["schema"]
    if "$ref" in schema:
        schema = spec["components"]["schemas"][REF.search(schema["$ref"]).group(1)]
    return {name: field["example"] for name, field in schema.get("properties", {}).items() if "example" in field}


def test_documented_request_examples_work_against_the_api(client, staff, spec):
    """Send each documented example to the API, in an order that creates what the next one needs."""

    def send(method, path, overrides=None, **ids):
        body = {**example_body(spec, method, path), **(overrides or {})}
        response = getattr(client, method)(path.format(**ids), json=body, headers=staff)
        assert response.status_code in (200, 201), (method, path, response.get_json())
        return response.get_json()

    request_id = send("post", "/support-requests")["id"]
    send("patch", "/support-requests/{request_id}", request_id=request_id)
    booking_id = send("post", "/bookings")["id"]
    send("patch", "/bookings/{booking_id}", booking_id=booking_id)

    suggestion_ids = []
    for _ in range(3):  # each suggestion gets its own request, so approving one never double-books another
        new_request = send("post", "/support-requests")["id"]
        suggestion_ids.append(send("post", "/suggestions", {"support_request_id": new_request})["id"])
    approved, edited, rejected = suggestion_ids
    assert send("post", "/suggestions/{suggestion_id}/approve", suggestion_id=approved)["status"] == "approved"
    assert send("post", "/suggestions/{suggestion_id}/edit", suggestion_id=edited)["status"] == "edited"
    assert send("post", "/suggestions/{suggestion_id}/reject", suggestion_id=rejected)["status"] == "rejected"


def test_error_examples_match_their_status_code(spec):
    """Every error example used to say "authentication required", even for 404 or 409."""
    real = {"401": "authentication required", "403": "staff role required"}
    wrong = []
    for method, path, op in operations(spec):
        for code, response in op["responses"].items():
            if code[0] not in "45" or "content" not in response:
                continue
            example = response["content"]["application/json"].get("example", {}).get("error")
            expected = real.get(code, response["description"])
            if example != expected:
                wrong.append(f"{method.upper()} {path} {code}: {example!r}")
    assert wrong == []
