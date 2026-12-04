"""Tests for the support request counts endpoint (``GET /support-requests/counts``).

They cover the API side of user story US07b, acceptance criteria 3 and 4: the dashboard shows how
many requests are outstanding and how many are completed, the two add up to the total, and the
counts change when a request's status changes.

Team decision assumed here: ``pending`` and ``in_progress`` both count as outstanding.
"""

from booking_helpers import new_support_request


def counts(client, staff):
    """Return the counts body as a dictionary."""
    response = client.get("/support-requests/counts", headers=staff)
    assert response.status_code == 200
    return response.get_json()


def test_counts_with_no_requests_are_all_zero(client, staff):
    assert counts(client, staff) == {"outstanding": 0, "completed": 0, "total": 0}


def test_pending_and_in_progress_count_as_outstanding(client, staff):
    new_support_request(client, staff, "pending")
    new_support_request(client, staff, "in_progress")

    assert counts(client, staff) == {"outstanding": 2, "completed": 0, "total": 2}


def test_outstanding_plus_completed_equals_total(client, staff):
    for status in ("pending", "pending", "in_progress", "completed", "completed", "completed"):
        new_support_request(client, staff, status)

    body = counts(client, staff)

    assert body == {"outstanding": 3, "completed": 3, "total": 6}
    assert body["outstanding"] + body["completed"] == body["total"]


def test_counts_change_when_a_request_is_completed(client, staff):
    request_id = new_support_request(client, staff)
    assert counts(client, staff) == {"outstanding": 1, "completed": 0, "total": 1}

    client.patch(f"/support-requests/{request_id}", json={"status": "completed"}, headers=staff)

    assert counts(client, staff) == {"outstanding": 0, "completed": 1, "total": 1}


def test_counts_change_when_a_completed_request_is_reopened(client, staff):
    request_id = new_support_request(client, staff, "completed")

    client.patch(f"/support-requests/{request_id}", json={"status": "in_progress"}, headers=staff)

    assert counts(client, staff) == {"outstanding": 1, "completed": 0, "total": 1}


def test_counts_require_staff(client, non_staff):
    assert client.get("/support-requests/counts", headers=non_staff).status_code == 403


def test_counts_require_sign_in(client):
    assert client.get("/support-requests/counts").status_code == 401
