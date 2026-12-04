"""Additional validation and security tests for US13b."""

from unittest.mock import patch

import pytest
import requests

from heatshield_api.features.suggestions.live import GroqTriageAdapter


def valid_output():
    return {
        "summary": "Fictional resident reports excessive heat.",
        "category": "cooling_support",
        "priority": "high",
        "rationale": "Staff assessment is required.",
        "support_option": "Refer to staff for assessment.",
        "missing_fields": [],
    }


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("category", "invalid_category"),
        ("priority", "critical"),
        ("summary", "x" * 301),
        ("rationale", "x" * 501),
        ("support_option", "x" * 121),
        ("missing_fields", ["invalid_field"]),
        ("missing_fields", "location"),
        ("summary", ""),
        ("rationale", None),
        ("support_option", "   "),
    ],
)
def test_invalid_live_output_is_rejected(field, value):
    output = valid_output()
    output[field] = value

    result = GroqTriageAdapter._map_output(output, "North", [])

    assert result is None


def test_provider_exception_does_not_log_api_key():
    fake_key = "fictional-test-secret"
    adapter = GroqTriageAdapter(
        api_key=fake_key,
        model="test-model",
    )

    request = {
        "area": "North",
        "description": ("Flat is very hot and the fan has stopped. Feeling dizzy."),
    }

    module = "heatshield_api.features.suggestions.live"

    with (
        patch(f"{module}.requests.post") as post,
        patch(f"{module}.logger.warning") as warning,
    ):
        post.side_effect = requests.ConnectionError(f"Connection failed with {fake_key}")

        assert adapter.triage(request, []) is None

        warning.assert_called_once()
        assert fake_key not in str(warning.call_args)


def test_live_ai_cannot_downgrade_urgent_request():
    import json

    output = valid_output()
    output["priority"] = "low"

    adapter = GroqTriageAdapter(
        api_key="fictional-test-secret",
        model="test-model",
    )

    request = {
        "area": "North",
        "description": ("Flat is very hot and the fan has stopped. Feeling dizzy."),
    }

    with patch("heatshield_api.features.suggestions.live.requests.post") as post:
        post.return_value.status_code = 200
        post.return_value.json.return_value = {"choices": [{"message": {"content": json.dumps(output)}}]}

        result = adapter.triage(request, [])

    assert result is not None
    assert result.priority == "high"
    assert result.provenance == "live_ai_output"


def test_live_ai_uses_controlled_operational_guidance():
    output = valid_output()
    output["summary"] = "Patient has heat exhaustion."
    output["rationale"] = "Patient requires medical treatment."
    output["support_option"] = "Administer medication."

    result = GroqTriageAdapter._map_output(output, "North", [])

    assert result is not None
    assert result.summary != output["summary"]
    assert result.rationale != output["rationale"]
    assert result.support_option != output["support_option"]
    assert result.provenance == "live_ai_output"
