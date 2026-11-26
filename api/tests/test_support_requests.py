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


def test_us05a_filters_support_requests_by_area(client, staff, valid_request):
    north = client.post("/support-requests", json={**valid_request, "area": "North"}, headers=staff)
    south = client.post("/support-requests", json={**valid_request, "area": "South"}, headers=staff)
    assert north.status_code == 201
    assert south.status_code == 201

    response = client.get("/support-requests?area=North", headers=staff)

    assert response.status_code == 200
    assert [item["id"] for item in response.get_json()] == [north.get_json()["id"]]


def test_us05a_filters_support_requests_by_status(client, staff, valid_request):
    pending = client.post("/support-requests", json=valid_request, headers=staff)
    second = client.post("/support-requests", json=valid_request, headers=staff)
    assert pending.status_code == 201
    assert second.status_code == 201

    second_id = second.get_json()["id"]
    updated = client.patch(
        f"/support-requests/{second_id}",
        json={"status": "completed"},
        headers=staff,
    )
    assert updated.status_code == 200

    response = client.get("/support-requests?status=pending", headers=staff)

    assert response.status_code == 200
    assert [item["id"] for item in response.get_json()] == [pending.get_json()["id"]]


def test_us05a_combines_area_and_status_filters(client, staff, valid_request):
    north_pending = client.post("/support-requests", json={**valid_request, "area": "North"}, headers=staff)
    north_to_complete = client.post("/support-requests", json={**valid_request, "area": "North"}, headers=staff)
    south_pending = client.post("/support-requests", json={**valid_request, "area": "South"}, headers=staff)
    assert north_pending.status_code == 201
    assert north_to_complete.status_code == 201
    assert south_pending.status_code == 201

    completed_id = north_to_complete.get_json()["id"]
    updated = client.patch(
        f"/support-requests/{completed_id}",
        json={"status": "completed"},
        headers=staff,
    )
    assert updated.status_code == 200

    response = client.get("/support-requests?area=North&status=pending", headers=staff)

    assert response.status_code == 200
    returned_ids = [item["id"] for item in response.get_json()]
    assert returned_ids == [north_pending.get_json()["id"]]


def test_us05a_returns_empty_list_when_area_has_no_matches(client, staff, valid_request):
    created = client.post("/support-requests", json={**valid_request, "area": "North"}, headers=staff)
    assert created.status_code == 201

    response = client.get("/support-requests?area=South", headers=staff)

    assert response.status_code == 200
    assert response.get_json() == []


def test_us05a_rejects_unsupported_status_filter(client, staff):
    response = client.get("/support-requests?status=banana", headers=staff)

    assert response.status_code == 400
    assert response.get_json()["error"] == "Invalid status"


def test_us05a_saves_category_and_priority(client, staff, valid_request):
    request_data = {
        **valid_request,
        "category": "welfare_check",
        "priority": "high",
    }
    created = client.post("/support-requests", json=request_data, headers=staff)
    assert created.status_code == 201

    request_id = created.get_json()["id"]
    response = client.get(f"/support-requests/{request_id}", headers=staff)
    assert response.status_code == 200

    saved_request = response.get_json()
    assert saved_request["category"] == "welfare_check"
    assert saved_request["priority"] == "high"


def test_us05a_filters_by_category_and_priority(client, staff, valid_request):
    welfare = client.post(
        "/support-requests",
        json={**valid_request, "category": "welfare_check", "priority": "low"},
        headers=staff,
    )
    cooling = client.post(
        "/support-requests",
        json={**valid_request, "category": "cooling_support", "priority": "high"},
        headers=staff,
    )
    assert welfare.status_code == 201
    assert cooling.status_code == 201

    by_category = client.get("/support-requests?category=welfare_check", headers=staff)
    by_priority = client.get("/support-requests?priority=high", headers=staff)

    assert by_category.status_code == 200
    assert by_priority.status_code == 200
    assert [item["id"] for item in by_category.get_json()] == [welfare.get_json()["id"]]
    assert [item["id"] for item in by_priority.get_json()] == [cooling.get_json()["id"]]


def test_us05a_rejects_invalid_category(client, staff):
    response = client.get("/support-requests?category=banana", headers=staff)

    assert response.status_code == 400
    assert response.get_json()["error"] == "Invalid category"


def test_us05a_rejects_invalid_priority(client, staff):
    response = client.get("/support-requests?priority=banana", headers=staff)

    assert response.status_code == 400
    assert response.get_json()["error"] == "Invalid priority"
