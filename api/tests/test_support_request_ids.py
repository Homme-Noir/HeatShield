"""Ids too large for the database are "not found", not a server error (found in the review of #12).

`GET /support-requests/99999999999999999999` raised OverflowError (500). Bookings had the same bug,
fixed in Sprint 1 with a range check; support requests now use the same check.
"""

import pytest

HUGE = 99999999999999999999  # larger than SQLite's 64-bit integer


@pytest.mark.parametrize(
    "method, path",
    [
        ("get", f"/support-requests/{HUGE}"),
        ("patch", f"/support-requests/{HUGE}"),
        ("get", f"/support-requests/{HUGE}/escalation"),
    ],
)
def test_huge_support_request_id_is_404_not_500(client, staff, method, path):
    kwargs = {"json": {"status": "completed"}} if method == "patch" else {}
    response = getattr(client, method)(path, headers=staff, **kwargs)
    assert response.status_code == 404
    assert response.get_json() == {"error": "Support request not found"}


def test_largest_storable_id_that_does_not_exist_is_still_404(client, staff):
    response = client.get(f"/support-requests/{2**63 - 1}", headers=staff)
    assert response.status_code == 404
