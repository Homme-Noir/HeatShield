"""Tests for configurable triage adapter fallback (US13a)."""

import json

import pytest
from test_ai_triage import create_request, triage

from heatshield_api.features.suggestions import routes


def test_missing_recording_file_falls_back_to_mock(client, staff, tmp_path, monkeypatch):
    """An unavailable recording must not prevent triage."""

    missing_path = tmp_path / "missing_recordings.json"

    monkeypatch.setitem(
        client.application.config,
        "HEATSHIELD_TRIAGE_RECORDINGS",
        str(missing_path),
    )

    request_id = create_request(client, staff)
    suggestion = triage(client, staff, request_id)

    assert suggestion["provenance"] == "authored_fixture"
    assert suggestion["category"] == "cooling_support"
    assert suggestion["priority"] == "high"


def test_corrupted_recording_file_falls_back_to_mock(client, staff, tmp_path, monkeypatch):
    """Malformed JSON must not prevent triage."""

    path = tmp_path / "corrupted_recordings.json"
    path.write_text("{invalid json", encoding="utf-8")

    monkeypatch.setitem(
        client.application.config,
        "HEATSHIELD_TRIAGE_RECORDINGS",
        str(path),
    )

    request_id = create_request(client, staff)
    suggestion = triage(client, staff, request_id)

    assert suggestion["provenance"] == "authored_fixture"
    assert suggestion["category"] == "cooling_support"
    assert suggestion["priority"] == "high"


@pytest.mark.parametrize(
    "records",
    [
        None,
        {},
        [{"description": "Test request"}],
        [{"description": "Test request", "output": None}],
        [{"description": "Test request", "output": []}],
        [
            {
                "description": "Test request",
                "output": {
                    "summary": "Test summary",
                    "category": "medical",
                    "priority": "high",
                    "rationale": "Test rationale",
                    "support_option": "Staff review",
                    "missing_fields": [],
                },
            }
        ],
    ],
    ids=[
        "null-root",
        "invalid-root-type",
        "missing-output",
        "null-output",
        "invalid-output-type",
        "unsupported-category",
    ],
)
def test_invalid_recording_structure_falls_back_to_mock(client, staff, tmp_path, monkeypatch, records):
    """Invalid recording structures must not prevent triage."""

    path = tmp_path / "invalid_recordings.json"
    path.write_text(json.dumps(records), encoding="utf-8")

    monkeypatch.setitem(
        client.application.config,
        "HEATSHIELD_TRIAGE_RECORDINGS",
        str(path),
    )

    request_id = create_request(client, staff)
    suggestion = triage(client, staff, request_id)

    assert suggestion["provenance"] == "authored_fixture"
    assert suggestion["category"] == "cooling_support"
    assert suggestion["priority"] == "high"


def test_adapter_timeout_falls_back_to_mock(client, staff, monkeypatch):
    """An adapter timeout must not prevent triage."""

    class FailingAdapter:
        def triage(self, request, centres):
            raise TimeoutError("Simulated adapter timeout")

    monkeypatch.setattr(
        routes,
        "_adapters",
        lambda: [FailingAdapter()],
    )

    request_id = create_request(client, staff)
    suggestion = triage(client, staff, request_id)

    assert suggestion["provenance"] == "authored_fixture"
    assert suggestion["category"] == "cooling_support"
    assert suggestion["priority"] == "high"
    assert suggestion["status"] == "pending"


def test_invalid_utf8_recording_falls_back_to_mock(client, staff, tmp_path, monkeypatch):
    """Invalid file encoding must not prevent triage."""
    path = tmp_path / "invalid_encoding.json"
    path.write_bytes(b"\xff\xfe\xff")

    monkeypatch.setitem(
        client.application.config,
        "HEATSHIELD_TRIAGE_RECORDINGS",
        str(path),
    )

    request_id = create_request(client, staff)
    suggestion = triage(client, staff, request_id)

    assert suggestion["provenance"] == "authored_fixture"
    assert suggestion["status"] == "pending"


def test_nested_missing_fields_falls_back_to_mock(client, staff, tmp_path, monkeypatch):
    """Invalid nested missing fields must not prevent triage."""
    path = tmp_path / "invalid_missing_fields.json"

    records = [
        {
            "description": "Test request",
            "output": {
                "summary": "Test summary",
                "category": "cooling_support",
                "priority": "high",
                "rationale": "Test rationale",
                "support_option": "Staff review",
                "missing_fields": [{"invalid": "value"}],
            },
        }
    ]

    path.write_text(json.dumps(records), encoding="utf-8")

    monkeypatch.setitem(
        client.application.config,
        "HEATSHIELD_TRIAGE_RECORDINGS",
        str(path),
    )

    request_id = create_request(client, staff)
    suggestion = triage(client, staff, request_id)

    assert suggestion["provenance"] == "authored_fixture"
    assert suggestion["status"] == "pending"
