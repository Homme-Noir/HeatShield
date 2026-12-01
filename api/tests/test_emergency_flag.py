"""
HeatShield — US10e Emergency-language flag: automated API tests

Author: Iwegbu Stephen
Student ID: 2528167
User Story: US10e — Emergency-language flag

Written before the feature code (test-first). Acceptance criteria:
  AC1 Request text containing a configured emergency term is flagged for escalation when saved,
      and the flag is visible in the support request list.
  AC2 Staff opening a flagged request see the simulated protocol steps, loaded from configuration.
  AC3 A request with no listed term is not flagged.
  AC4 The flag is recorded in the audit trail (US06b).

The flag only marks wording for a person to act on. It is not a medical assessment.
All data is fictional.
"""

import json

import pytest

from heatshield_api import Settings, create_app
from heatshield_api.features.support_requests import load_emergency_protocol

TOKEN = "test-service-token"


def new_request(client, staff, description, **extra):
    body = {"requester_name": "Test Resident", "area": "Bolton", "description": description, **extra}
    return client.post("/support-requests", json=body, headers=staff)


def audit_actions(client, staff, request_id):
    entries = client.get(f"/audit?item_type=support_request&item_id={request_id}", headers=staff).get_json()
    return [(e["action"], e["old_value"], e["new_value"], e["actor"]) for e in entries]


# ---------- AC1: flagged when an emergency term is present ----------


def test_us10e_request_with_emergency_term_is_flagged(client, staff):
    response = new_request(client, staff, "My neighbour has collapsed in the heat")

    assert response.status_code == 201
    body = response.get_json()
    assert body["emergency_flag"] is True
    assert body["emergency_terms"] == ["collapsed"]


def test_us10e_matching_ignores_upper_and_lower_case(client, staff):
    body = new_request(client, staff, "He is NOT BREATHING properly").get_json()

    assert body["emergency_flag"] is True
    assert body["emergency_terms"] == ["not breathing"]


def test_us10e_phrase_matches_across_extra_spaces_and_line_breaks(client, staff):
    body = new_request(client, staff, "She has   chest\npain since lunch").get_json()

    assert body["emergency_flag"] is True
    assert body["emergency_terms"] == ["chest pain"]


@pytest.mark.parametrize("apostrophe", ["\u2019", "\u2018", "\u02bc"])
def test_us10e_curly_apostrophe_matches_a_straight_one(client, staff, apostrophe):
    """Phone keyboards type "can't" with a curly apostrophe (U+2019); it must still be flagged."""
    body = new_request(client, staff, f"I can{apostrophe}t breathe properly").get_json()

    assert body["emergency_flag"] is True
    assert body["emergency_terms"] == ["can't breathe"]


def test_us10e_curly_apostrophe_in_the_file_matches_typed_text(tmp_path):
    protocol = tmp_path / "protocol.json"
    protocol.write_text(json.dumps({"terms": ["won\u2019t wake"], "protocol_steps": ["Step A"]}))

    loaded = load_emergency_protocol(protocol)

    assert loaded.terms == ("won't wake",)
    assert loaded.find_terms("He won't wake up") == ["won't wake"]


def test_us10e_flag_is_shown_when_one_request_is_read(client, staff):
    created = new_request(client, staff, "Resident is unconscious on the floor").get_json()

    body = client.get(f"/support-requests/{created['id']}", headers=staff).get_json()

    assert body["emergency_flag"] is True
    assert body["emergency_terms"] == ["unconscious"]


def test_us10e_list_can_show_only_flagged_or_only_unflagged_requests(client, staff):
    flagged = new_request(client, staff, "Resident is unconscious on the floor").get_json()
    ordinary = new_request(client, staff, "Needs a lift to the cooling centre").get_json()

    everything = client.get("/support-requests", headers=staff).get_json()
    only_flagged = client.get("/support-requests?emergency=true", headers=staff).get_json()
    only_unflagged = client.get("/support-requests?emergency=false", headers=staff).get_json()

    assert [r["emergency_flag"] for r in everything] == [True, False]
    assert [r["id"] for r in only_flagged] == [flagged["id"]]
    assert [r["id"] for r in only_unflagged] == [ordinary["id"]]


def test_us10e_emergency_filter_combines_with_other_filters(client, staff):
    new_request(client, staff, "Person collapsed outside", area="Horwich")
    bolton = new_request(client, staff, "Person collapsed outside", area="Bolton").get_json()

    response = client.get("/support-requests?emergency=true&area=Bolton", headers=staff)

    assert [r["id"] for r in response.get_json()] == [bolton["id"]]


def test_us10e_invalid_emergency_filter_is_400(client, staff):
    response = client.get("/support-requests?emergency=maybe", headers=staff)

    assert response.status_code == 400
    assert response.get_json() == {"error": "emergency must be true or false"}


def test_us10e_editing_the_description_rechecks_the_flag(client, staff):
    created = new_request(client, staff, "Needs a fan delivered").get_json()
    assert created["emergency_flag"] is False

    flagged = client.patch(
        f"/support-requests/{created['id']}", json={"description": "Now having a seizure"}, headers=staff
    ).get_json()
    cleared = client.patch(
        f"/support-requests/{created['id']}", json={"description": "Seen by family, needs a fan"}, headers=staff
    ).get_json()

    assert flagged["emergency_flag"] is True
    assert flagged["emergency_terms"] == ["seizure"]
    assert cleared["emergency_flag"] is False
    assert cleared["emergency_terms"] == []


@pytest.mark.parametrize("field", ["emergency_flag", "emergency_terms"])
def test_us10e_flag_cannot_be_set_by_hand(client, staff, field):
    """The flag always comes from the wording, so staff cannot switch it off (or on) directly."""
    created = new_request(client, staff, "Person collapsed outside").get_json()

    on_create = new_request(client, staff, "Needs water", **{field: False})
    on_update = client.patch(f"/support-requests/{created['id']}", json={field: "false"}, headers=staff)

    assert on_create.status_code == 400
    assert on_update.status_code == 400


# ---------- AC2: simulated protocol steps, from configuration ----------


def test_us10e_flagged_request_shows_the_configured_protocol_steps(app, client, staff):
    created = new_request(client, staff, "Person collapsed outside").get_json()

    response = client.get(f"/support-requests/{created['id']}/escalation", headers=staff)

    assert response.status_code == 200
    body = response.get_json()
    assert body["support_request_id"] == created["id"]
    assert body["emergency_flag"] is True
    assert body["emergency_terms"] == ["collapsed"]
    assert body["simulated"] is True
    assert body["protocol_steps"] == list(app.config["HEATSHIELD_EMERGENCY_PROTOCOL"].steps)
    assert body["protocol_steps"]


def test_us10e_unflagged_request_shows_no_protocol_steps(client, staff):
    created = new_request(client, staff, "Needs bottled water").get_json()

    body = client.get(f"/support-requests/{created['id']}/escalation", headers=staff).get_json()

    assert body["emergency_flag"] is False
    assert body["protocol_steps"] == []


def test_us10e_escalation_for_unknown_request_is_404(client, staff):
    response = client.get("/support-requests/999/escalation", headers=staff)

    assert response.status_code == 404
    assert response.get_json() == {"error": "Support request not found"}


def test_us10e_escalation_needs_staff(client, non_staff):
    created_id = 1

    assert client.get(f"/support-requests/{created_id}/escalation").status_code == 401
    assert client.get(f"/support-requests/{created_id}/escalation", headers=non_staff).status_code == 403


def test_us10e_terms_and_steps_come_from_the_configured_file(tmp_path, staff):
    """Changing the file changes the behaviour, with no code change (configured, not hard-coded)."""
    protocol = tmp_path / "protocol.json"
    protocol.write_text(json.dumps({"terms": ["red alert"], "protocol_steps": ["Step A", "Step B"]}))
    app = create_app(
        Settings(
            database_url=f"sqlite:///{tmp_path / 'p.sqlite3'}",
            service_token=TOKEN,
            testing=True,
            emergency_protocol=str(protocol),
        )
    )
    with app.app_context():
        from flask_migrate import upgrade

        upgrade()
    client = app.test_client()

    custom = new_request(client, staff, "This is a RED  alert").get_json()
    default_word = new_request(client, staff, "Person collapsed outside").get_json()
    steps = client.get(f"/support-requests/{custom['id']}/escalation", headers=staff).get_json()

    assert custom["emergency_terms"] == ["red alert"]
    assert default_word["emergency_flag"] is False
    assert steps["protocol_steps"] == ["Step A", "Step B"]


# ---------- AC3: not flagged when no term is present ----------


def test_us10e_request_without_emergency_term_is_not_flagged(client, staff):
    body = new_request(client, staff, "Would like a place at the cooling centre").get_json()

    assert body["emergency_flag"] is False
    assert body["emergency_terms"] == []


def test_us10e_term_inside_another_word_does_not_flag(client, staff):
    """'fit' is a listed term (seizure wording), but 'benefit' must not trigger it."""
    body = new_request(client, staff, "Asking about the heat benefit payment").get_json()

    assert body["emergency_flag"] is False


# ---------- AC4: recorded in the audit trail ----------


def test_us10e_flagging_on_create_is_audited(client, staff):
    created = new_request(client, staff, "Person collapsed outside").get_json()

    assert audit_actions(client, staff, created["id"]) == [
        ("emergency_flagged", None, {"emergency_terms": ["collapsed"]}, "sam")
    ]


def test_us10e_unflagged_request_adds_no_audit_entry(client, staff):
    created = new_request(client, staff, "Needs bottled water").get_json()

    assert audit_actions(client, staff, created["id"]) == []


def test_us10e_flag_change_on_update_is_audited(client, staff):
    created = new_request(client, staff, "Needs a fan delivered").get_json()
    url = f"/support-requests/{created['id']}"

    client.patch(url, json={"description": "Now having a seizure"}, headers=staff)
    client.patch(url, json={"description": "Now having a seizure, still"}, headers=staff)  # no flag change
    client.patch(url, json={"description": "Feeling better, needs a fan"}, headers=staff)

    assert audit_actions(client, staff, created["id"]) == [
        (
            "emergency_flag_changed",
            {"emergency_flag": False, "emergency_terms": []},
            {"emergency_flag": True, "emergency_terms": ["seizure"]},
            "sam",
        ),
        (
            "emergency_flag_changed",
            {"emergency_flag": True, "emergency_terms": ["seizure"]},
            {"emergency_flag": False, "emergency_terms": []},
            "sam",
        ),
    ]


# ---------- configuration is checked at startup ----------


def _app_with_protocol(tmp_path, path):
    return create_app(
        Settings(
            database_url=f"sqlite:///{tmp_path / 'x.sqlite3'}",
            service_token=TOKEN,
            testing=True,
            emergency_protocol=str(path),
        )
    )


def test_us10e_missing_protocol_file_stops_startup(tmp_path):
    with pytest.raises(ValueError, match="emergency protocol"):
        _app_with_protocol(tmp_path, tmp_path / "missing.json")


@pytest.mark.parametrize(
    "content",
    [
        "not json",
        json.dumps({"terms": [], "protocol_steps": ["x"]}),
        json.dumps({"terms": ["ok", ""], "protocol_steps": ["x"]}),
        json.dumps({"terms": ["ok"], "protocol_steps": []}),
        json.dumps({"terms": "collapsed", "protocol_steps": ["x"]}),
    ],
)
def test_us10e_broken_protocol_file_stops_startup(tmp_path, content):
    """Running with no emergency check, and nobody noticing, would be unsafe."""
    bad = tmp_path / "bad.json"
    bad.write_text(content)

    with pytest.raises(ValueError, match="emergency protocol"):
        _app_with_protocol(tmp_path, bad)


def test_us10e_migration_works_when_requests_already_exist(tmp_path):
    """Teammates' databases already hold requests: the new columns need defaults, or the upgrade fails."""
    from flask_migrate import upgrade
    from sqlalchemy import text

    from heatshield_api.shared.db import db

    app = _app_with_protocol(tmp_path, "")
    with app.app_context():
        upgrade(revision="57b66e0b9be5")  # the database as it was before US10e
        with db.engine.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO support_requests (requester_name, area, description, status, category, priority) "
                    "VALUES ('Test Resident', 'Bolton', 'Person collapsed outside', 'pending', 'other', 'medium')"
                )
            )
        upgrade()
        with db.engine.connect() as conn:
            row = conn.execute(text("SELECT emergency_flag, emergency_terms FROM support_requests")).one()

    assert tuple(row) == (0, "[]")  # starts unflagged; re-checked when its description is next edited


def test_us10e_settings_read_the_protocol_path_from_the_environment():
    settings = Settings.from_env({"HEATSHIELD_EMERGENCY_PROTOCOL": "config/protocol.json"})

    assert settings.emergency_protocol == "config/protocol.json"
