"""Tests for the US13b live AI adapter."""

from unittest.mock import Mock, patch

from heatshield_api.features.suggestions.live import GroqTriageAdapter

FICTIONAL_REQUEST = {
    "area": "North",
    "description": "Flat is very hot and the fan has stopped. Feeling dizzy.",
}


def make_adapter():
    return GroqTriageAdapter(
        api_key="fictional-test-key",
        model="test-model",
        timeout=10,
    )


def test_missing_api_key_does_not_call_provider():
    adapter = GroqTriageAdapter(
        api_key="",
        model="test-model",
        timeout=10,
    )

    with patch("requests.post") as post:
        assert adapter.triage(FICTIONAL_REQUEST, []) is None
        post.assert_not_called()


def test_unapproved_payload_does_not_call_provider():
    with patch("requests.post") as post:
        result = make_adapter().triage(
            {"area": "North", "description": "Unapproved request"},
            [],
        )

        assert result is None
        post.assert_not_called()


def test_malformed_response_returns_none():
    response = Mock()
    response.status_code = 200
    response.json.return_value = {"invalid": "response"}

    with patch("requests.post", return_value=response):
        assert make_adapter().triage(FICTIONAL_REQUEST, []) is None


def test_valid_response_maps_to_live_suggestion():
    import json

    output = {
        "summary": "Fictional cooling support request",
        "category": "cooling_support",
        "priority": "high",
        "rationale": "Operational priority only.",
        "support_option": "Cooling centre place",
        "missing_fields": [],
    }

    response = Mock()
    response.status_code = 200
    response.json.return_value = {"choices": [{"message": {"content": json.dumps(output)}}]}

    with patch("requests.post", return_value=response) as post:
        result = make_adapter().triage(FICTIONAL_REQUEST, [])

        assert result is not None
        assert result.provenance == "live_ai_output"
        assert result.category == "cooling_support"
        assert result.priority == "high"
        assert result.summary == "North: Flat is very hot and the fan has stopped"
        assert result.summary != output["summary"]
        assert result.support_option == "Urgent staff review required"
        assert result.rationale == (
            "Urgent wording detected by application rules. Follow applicable staff escalation procedures."
        )
        assert result.centre_id is None
        assert result.centre_id is None
        assert post.call_args.kwargs["timeout"] == 10
        assert post.call_args.kwargs["allow_redirects"] is False


def test_provider_timeout_returns_none():
    import requests

    with patch("requests.post", side_effect=requests.Timeout):
        assert make_adapter().triage(FICTIONAL_REQUEST, []) is None


def test_provider_connection_failure_returns_none():
    import requests

    with patch("requests.post", side_effect=requests.ConnectionError):
        assert make_adapter().triage(FICTIONAL_REQUEST, []) is None


def test_provider_rate_limit_returns_none():
    response = Mock()
    response.status_code = 429

    with patch("requests.post", return_value=response):
        assert make_adapter().triage(FICTIONAL_REQUEST, []) is None


def test_only_approved_fields_are_transmitted():
    import json

    request = {
        **FICTIONAL_REQUEST,
        "requester_name": "Private Test Name",
        "id": 123,
        "phone": "Private Test Number",
    }

    response = Mock()
    response.status_code = 200
    response.json.return_value = {}

    with patch("requests.post", return_value=response) as post:
        make_adapter().triage(request, [])

        payload = post.call_args.kwargs["json"]
        transmitted = json.loads(payload["messages"][1]["content"])

        assert transmitted == FICTIONAL_REQUEST
