"""Tests for the mock AI triage (US08a).

Criteria: triage through the recorded-output or mock adapter returns a summary, category,
operational priority, rationale and support option; a request missing its location or the
support needed gets those fields listed as missing; every output says the priority is
operational (not clinical) and whether it is recorded AI output or an authored fixture.

The mock adapter is deterministic keyword rules written by the team (an "authored fixture"), not
a real AI model. The recorded adapter replays AI outputs the team saved in a JSON file; the
recording used here is a test fixture.
"""

import json

import pytest
from booking_helpers import book, new_support_request

from heatshield_api.features.suggestions import CATEGORIES, PRIORITIES, MockTriageAdapter, RecordedTriageAdapter

HEAT_REQUEST = {
    "requester_name": "Test Resident",
    "area": "North",
    "description": "Flat is very hot and the fan has stopped. Feeling dizzy.",
}


def triage(client, staff, request_id):
    response = client.post("/suggestions", json={"support_request_id": request_id}, headers=staff)
    assert response.status_code == 201, response.get_json()
    return response.get_json()


def create_request(client, staff, **fields):
    body = {**HEAT_REQUEST, **fields}
    response = client.post("/support-requests", json=body, headers=staff)
    assert response.status_code == 201, response.get_json()
    return response.get_json()["id"]


# Criterion 1: all the fields come back


def test_triage_returns_summary_category_priority_rationale_and_support_option(client, staff):
    suggestion = triage(client, staff, create_request(client, staff))

    assert suggestion["summary"].startswith("North: Flat is very hot")
    assert suggestion["category"] == "cooling_support"
    assert suggestion["priority"] == "high"
    assert "dizzy" in suggestion["rationale"]
    assert suggestion["support_option"] == "Cooling centre place"
    assert suggestion["missing_fields"] == []


def test_welfare_request_is_categorised_as_a_welfare_check(client, staff):
    request_id = create_request(client, staff, description="Please check on my neighbour, she lives alone.")

    suggestion = triage(client, staff, request_id)

    assert suggestion["category"] == "welfare_check"
    assert suggestion["support_option"] == "Welfare check call"
    assert suggestion["centre_id"] is None


def test_cooling_request_suggests_an_open_centre_with_space_in_its_area(client, staff, riverside):
    suggestion = triage(client, staff, create_request(client, staff, area="North"))

    assert suggestion["centre_id"] == riverside


def test_full_or_closed_centres_are_never_suggested(client, staff, old_mill, chapel):
    book(client, staff, old_mill, new_support_request(client, staff))
    book(client, staff, old_mill, new_support_request(client, staff))

    east = triage(client, staff, create_request(client, staff, area="East"))  # Old Mill (East) is full
    west = triage(client, staff, create_request(client, staff, area="West"))  # Station Road Chapel is closed

    assert east["centre_id"] not in (None, old_mill)
    assert west["centre_id"] not in (None, chapel)


def test_suggested_values_are_ones_the_support_request_endpoint_accepts(client, staff):
    """Every category and priority the triage can suggest is accepted by the support-request endpoint."""
    for category in CATEGORIES:
        for priority in PRIORITIES:
            response = create_request(client, staff, category=category, priority=priority)
            assert isinstance(response, int)


# Criterion 2: missing information is listed


def test_unknown_location_is_listed_as_missing(client, staff):
    suggestion = triage(client, staff, create_request(client, staff, area="unknown"))

    assert "location" in suggestion["missing_fields"]
    assert suggestion["centre_id"] is None


def test_request_without_a_recognisable_need_lists_support_needed_as_missing(client, staff):
    suggestion = triage(client, staff, create_request(client, staff, description="Please call me back."))

    assert suggestion["category"] == "other"
    assert "support_needed" in suggestion["missing_fields"]


# Criterion 3: labelling


def test_priority_is_labelled_operational_not_clinical(client, staff):
    suggestion = triage(client, staff, create_request(client, staff))

    assert suggestion["priority_type"] == "operational"
    assert "not a clinical assessment" in suggestion["rationale"]


def test_mock_output_is_labelled_as_an_authored_fixture(client, staff):
    suggestion = triage(client, staff, create_request(client, staff))

    assert suggestion["provenance"] == "authored_fixture"
    assert suggestion["source_label"] == "Authored fixture (mock adapter, not real AI output)"
    assert suggestion["ai_generated"] is True


# The adapters directly


def test_mock_adapter_is_deterministic():
    request = {"area": "North", "description": HEAT_REQUEST["description"]}
    first = MockTriageAdapter().triage(request, centres=[])
    second = MockTriageAdapter().triage(request, centres=[])

    assert first == second


def test_recorded_adapter_replays_a_saved_output_and_labels_it(tmp_path):
    recording = {
        "description": HEAT_REQUEST["description"],
        "output": {
            "summary": "Test fixture summary",
            "category": "cooling_support",
            "priority": "medium",
            "rationale": "Test fixture rationale",
            "support_option": "Cooling centre place",
            "missing_fields": [],
        },
    }
    path = tmp_path / "recordings.json"
    path.write_text(json.dumps([recording]), encoding="utf-8")

    result = RecordedTriageAdapter(path).triage({"area": "North", "description": HEAT_REQUEST["description"]}, [])

    assert result is not None
    assert result.summary == "Test fixture summary"
    assert result.provenance == "recorded_ai_output"


def test_recorded_adapter_returns_none_when_nothing_was_recorded(tmp_path):
    path = tmp_path / "recordings.json"
    path.write_text("[]", encoding="utf-8")

    assert RecordedTriageAdapter(path).triage({"area": "North", "description": "Anything"}, []) is None


@pytest.mark.parametrize(
    "output",
    [{"category": "medical"}, {"priority": "urgent"}, {"summary": ""}, {"missing_fields": ["age"]}],
)
def test_recorded_adapter_rejects_recordings_with_invalid_values(tmp_path, output):
    good = {
        "summary": "s",
        "category": "other",
        "priority": "low",
        "rationale": "r",
        "support_option": "o",
        "missing_fields": [],
    }
    path = tmp_path / "recordings.json"
    path.write_text(json.dumps([{"description": "d", "output": {**good, **output}}]), encoding="utf-8")

    with pytest.raises(ValueError):
        RecordedTriageAdapter(path)


def test_app_uses_recordings_when_configured_and_falls_back_to_mock(tmp_path, staff):
    from flask_migrate import upgrade

    from heatshield_api import Settings, create_app
    from heatshield_api.features.centres import seed_centres

    path = tmp_path / "recordings.json"
    output = {
        "summary": "Recorded summary",
        "category": "cooling_support",
        "priority": "medium",
        "rationale": "Recorded rationale",
        "support_option": "Cooling centre place",
        "missing_fields": [],
    }
    path.write_text(json.dumps([{"description": HEAT_REQUEST["description"], "output": output}]), encoding="utf-8")
    settings = Settings(
        database_url=f"sqlite:///{tmp_path / 'r.sqlite3'}",
        service_token="test-service-token",
        testing=True,
        triage_recordings=str(path),
    )
    app = create_app(settings)
    with app.app_context():
        upgrade()
        seed_centres()
    client = app.test_client()

    recorded = triage(client, staff, create_request(client, staff))
    mocked = triage(client, staff, create_request(client, staff, description="Please check on my dad."))

    assert recorded["provenance"] == "recorded_ai_output"
    assert recorded["source_label"] == "Recorded AI output"
    assert mocked["provenance"] == "authored_fixture"


def test_long_descriptions_are_shortened_in_the_summary():
    request = {"area": "North", "description": "It is hot " + "and very humid " * 20}

    summary = MockTriageAdapter().triage(request, centres=[]).summary

    assert summary.startswith("North: It is hot and very humid")
    assert summary.endswith("...")
    assert len(summary) <= len("North: ") + 140


def test_list_filter_needs_a_positive_whole_number_request_id(client, staff):
    for bad in ("abc", "0", "-1"):
        assert client.get(f"/suggestions?support_request_id={bad}", headers=staff).status_code == 400
