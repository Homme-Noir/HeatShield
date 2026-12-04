"""Tests for authorised live AI integration (US13b)."""

from heatshield_api.settings import Settings


def test_live_ai_disabled_by_default():
    """Live AI must require explicit activation."""
    settings = Settings.from_env({})

    assert settings.live_ai_enabled is False
    assert settings.live_ai_api_key == ""


def test_live_ai_configuration_from_environment():
    """Provider credentials must come from the environment."""
    settings = Settings.from_env(
        {
            "HEATSHIELD_LIVE_AI_ENABLED": "1",
            "HEATSHIELD_LIVE_AI_API_KEY": "fictional-test-key",
            "HEATSHIELD_LIVE_AI_MODEL": "test-model",
            "HEATSHIELD_FICTIONAL_DEMO": "1",
        }
    )

    assert settings.live_ai_enabled is True
    assert settings.live_ai_api_key == "fictional-test-key"
    assert settings.live_ai_model == "test-model"
    assert settings.fictional_demo is True


def test_api_key_hidden_from_settings_repr():
    """Credentials must not appear in settings representations."""
    settings = Settings.from_env({"HEATSHIELD_LIVE_AI_API_KEY": "fictional-test-key"})

    assert "fictional-test-key" not in repr(settings)


def configure_live_ai(client, **overrides):
    config = {
        "HEATSHIELD_LIVE_AI_ENABLED": True,
        "HEATSHIELD_FICTIONAL_DEMO": True,
        "HEATSHIELD_LIVE_AI_API_KEY": "fictional-test-key",
        "HEATSHIELD_LIVE_AI_MODEL": "test-model",
        "HEATSHIELD_LIVE_AI_TIMEOUT": 10,
    }
    client.application.config.update({**config, **overrides})


def test_live_suggestion_is_saved_pending_approval(client, staff):
    import json
    from unittest.mock import Mock, patch

    from test_ai_triage import create_request, triage

    configure_live_ai(client)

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

    request_id = create_request(client, staff)

    with patch("requests.post", return_value=response) as post:
        suggestion = triage(client, staff, request_id)
        post.assert_called_once()

    assert suggestion["provenance"] == "live_ai_output"
    assert suggestion["source_label"] == "Live AI output (Groq)"
    assert suggestion["status"] == "pending"
    assert suggestion["decided_by"] is None

    saved = client.get(
        f"/suggestions/{suggestion['id']}",
        headers=staff,
    )

    assert saved.status_code == 200
    assert saved.get_json()["provenance"] == "live_ai_output"
    assert saved.get_json()["status"] == "pending"


def test_live_timeout_falls_back_to_mock(client, staff):
    from unittest.mock import patch

    import requests
    from test_ai_triage import create_request, triage

    configure_live_ai(client)
    request_id = create_request(client, staff)

    with patch("requests.post", side_effect=requests.Timeout) as post:
        suggestion = triage(client, staff, request_id)
        post.assert_called_once()

    assert suggestion["provenance"] == "authored_fixture"
    assert suggestion["status"] == "pending"


def test_live_ai_requires_fictional_demo_authorisation(client, staff):
    from unittest.mock import patch

    from test_ai_triage import create_request, triage

    configure_live_ai(
        client,
        HEATSHIELD_FICTIONAL_DEMO=False,
    )

    with patch("requests.post") as post:
        suggestion = triage(client, staff, create_request(client, staff))
        post.assert_not_called()

    assert suggestion["provenance"] == "authored_fixture"


def test_missing_live_key_falls_back_to_mock(client, staff):
    from unittest.mock import patch

    from test_ai_triage import create_request, triage

    configure_live_ai(
        client,
        HEATSHIELD_LIVE_AI_API_KEY="",
    )

    with patch("requests.post") as post:
        suggestion = triage(client, staff, create_request(client, staff))
        post.assert_not_called()

    assert suggestion["provenance"] == "authored_fixture"
