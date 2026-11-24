"""
HeatShield — US04a Automated API Tests

Author: Oluwakayode Falana
Student ID: 2525295
User Story: US04a — Heatwave Support Requests

Tests: Creation, retrieval, updates, validation,
persistence and access control.
"""

import pytest


@pytest.fixture
def valid_request():
    """Provide fictional support request data."""
    return {
        "requester_name": "Test Resident",
        "area": "Bolton",
        "description": "Needs assistance reaching a cooling centre",
    }


def test_us04a_t01_create_request(client, staff, valid_request):
    """US04a-T01: Staff can create a support request."""
    response = client.post(
        "/support-requests",
        json=valid_request,
        headers=staff,
    )

    assert response.status_code == 201
    body = response.get_json()
    assert body["requester_name"] == "Test Resident"
    assert body["status"] == "pending"
    assert isinstance(body["id"], int)


def test_us04a_t02_retrieve_request(client, staff, valid_request):
    """US04a-T02: Retrieve a previously created request."""
    created = client.post("/support-requests", json=valid_request, headers=staff).get_json()

    response = client.get(
        f"/support-requests/{created['id']}",
        headers=staff,
    )

    assert response.status_code == 200
    assert response.get_json()["id"] == created["id"]


def test_us04a_t03_update_status(client, staff, valid_request):
    """US04a-T03: Staff can update a request's status."""
    created = client.post("/support-requests", json=valid_request, headers=staff).get_json()

    response = client.patch(
        f"/support-requests/{created['id']}",
        json={"status": "in_progress"},
        headers=staff,
    )

    assert response.status_code == 200
    assert response.get_json()["status"] == "in_progress"


def test_us04a_t04_missing_required_field(client, staff):
    """US04a-T04: Reject missing required fields."""
    response = client.post(
        "/support-requests",
        json={"requester_name": "Test Resident", "area": "Bolton"},
        headers=staff,
    )

    assert response.status_code == 400


def test_us04a_t05_invalid_status(client, staff, valid_request):
    """US04a-T05: Reject unsupported status values."""
    created = client.post("/support-requests", json=valid_request, headers=staff).get_json()

    response = client.patch(
        f"/support-requests/{created['id']}",
        json={"status": "unknown"},
        headers=staff,
    )

    assert response.status_code == 400


def test_us04a_t06_nonexistent_request(client, staff):
    """US04a-T06: Return 404 for an unknown request."""
    response = client.get("/support-requests/999999", headers=staff)
    assert response.status_code == 404


def test_us04a_t07_request_persistence(client, staff, valid_request):
    """US04a-T07: Saved requests remain available across API calls."""
    created = client.post("/support-requests", json=valid_request, headers=staff).get_json()

    response = client.get("/support-requests", headers=staff)

    assert response.status_code == 200
    assert any(item["id"] == created["id"] for item in response.get_json())


def test_us04a_t08_unauthenticated_request(client):
    """US04a-T08: Reject requests without authentication."""
    response = client.get("/support-requests")
    assert response.status_code == 401


def test_us04a_t09_non_staff_cannot_create(client, non_staff, valid_request):
    """US04a-T09: Non-staff cannot create support requests."""
    response = client.post(
        "/support-requests",
        json=valid_request,
        headers=non_staff,
    )

    assert response.status_code == 403


def test_us04a_t10_non_staff_cannot_update(client, staff, non_staff, valid_request):
    """US04a-T10: Non-staff cannot update support requests."""
    created = client.post("/support-requests", json=valid_request, headers=staff).get_json()

    response = client.patch(
        f"/support-requests/{created['id']}",
        json={"status": "completed"},
        headers=non_staff,
    )

    assert response.status_code == 403


def test_us04a_t11_name_too_long(client, staff, valid_request):
    """Reject requester names exceeding 120 characters."""
    valid_request["requester_name"] = "A" * 121

    response = client.post("/support-requests", json=valid_request, headers=staff)

    assert response.status_code == 400


def test_us04a_t12_wrong_data_type(client, staff, valid_request):
    """Reject non-string requester names."""
    valid_request["requester_name"] = 12345

    response = client.post("/support-requests", json=valid_request, headers=staff)

    assert response.status_code == 400


def test_us04a_t13_control_characters(client, staff, valid_request):
    """Reject hidden control characters in requester names."""
    valid_request["requester_name"] = "Test\x00Resident"

    response = client.post("/support-requests", json=valid_request, headers=staff)

    assert response.status_code == 400


def test_us04a_t14_newline_in_name(client, staff, valid_request):
    """Reject multiline requester names."""
    valid_request["requester_name"] = "Test\nResident"

    response = client.post("/support-requests", json=valid_request, headers=staff)

    assert response.status_code == 400


def test_us04a_t15_unknown_post_field(client, staff, valid_request):
    """Reject unexpected fields during creation."""
    valid_request["unknown_field"] = "invalid"

    response = client.post("/support-requests", json=valid_request, headers=staff)

    assert response.status_code == 400


def test_us04a_t16_unknown_patch_field(client, staff, valid_request):
    """Reject unexpected fields during updates."""
    created = client.post("/support-requests", json=valid_request, headers=staff).get_json()

    response = client.patch(
        f"/support-requests/{created['id']}",
        json={"unknown_field": "invalid"},
        headers=staff,
    )

    assert response.status_code == 400


def test_us04a_t17_empty_patch(client, staff, valid_request):
    """Reject empty update requests."""
    created = client.post("/support-requests", json=valid_request, headers=staff).get_json()

    response = client.patch(
        f"/support-requests/{created['id']}",
        json={},
        headers=staff,
    )

    assert response.status_code == 400


def test_us04a_t18_update_nonexistent_request(client, staff):
    """Return 404 when updating a nonexistent request."""
    response = client.patch(
        "/support-requests/999999",
        json={"status": "in_progress"},
        headers=staff,
    )

    assert response.status_code == 404


def test_us04a_t19_non_staff_cannot_list(client, non_staff):
    """Prevent non-staff from viewing the request list."""
    response = client.get("/support-requests", headers=non_staff)

    assert response.status_code == 403


def test_us04a_t20_non_staff_cannot_retrieve(client, staff, non_staff, valid_request):
    """Prevent non-staff from viewing individual requests."""
    created = client.post("/support-requests", json=valid_request, headers=staff).get_json()

    response = client.get(
        f"/support-requests/{created['id']}",
        headers=non_staff,
    )

    assert response.status_code == 403


def test_us04a_t21_invalid_json_object(client, staff):
    """Reject JSON payloads that are not objects."""
    response = client.post(
        "/support-requests",
        json=["invalid", "payload"],
        headers=staff,
    )

    assert response.status_code == 400
    assert response.get_json()["error"] == "A JSON object is required"
