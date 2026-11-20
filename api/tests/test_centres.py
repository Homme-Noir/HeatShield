"""The worked example: one endpoint, tested through HTTP. Copy this shape for new slices."""

from heatshield_api.features.centres.seed import CENTRES


def test_health_needs_no_login(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.get_json() == {"status": "ok"}


def test_list_centres_returns_seed_data_sorted_by_name(client, non_staff):
    resp = client.get("/centres", headers=non_staff)
    assert resp.status_code == 200
    body = resp.get_json()
    assert [c["name"] for c in body] == sorted(c["name"] for c in CENTRES)
    assert set(body[0]) == {"id", "name", "area", "capacity", "is_open"}


def test_seed_has_a_closed_and_a_nearly_full_centre_for_sprint_stories(client, staff):
    body = client.get("/centres", headers=staff).get_json()
    assert any(not c["is_open"] for c in body)
    assert any(c["capacity"] <= 2 for c in body)


def test_list_centres_without_login_is_401(client):
    resp = client.get("/centres")
    assert resp.status_code == 401
    assert resp.get_json() == {"error": "authentication required"}
