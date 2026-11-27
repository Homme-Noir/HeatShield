import pytest
from flask import jsonify, request

from conftest import TOKEN, headers
from heatshield_api.shared.security import current_actor, require_actor


@pytest.fixture
def guarded(app):
    """A staff-only route registered just for these tests, to show the 401/403 pattern for US06a."""

    @app.post("/_test/staff-only")
    @require_actor(staff=True)
    def staff_only():
        actor = current_actor()
        return jsonify({"by": actor.username})

    return app.test_client()


def test_staff_can_call_staff_route_and_actor_is_known(guarded):
    resp = guarded.post("/_test/staff-only", headers=headers("sam", "staff"))
    assert resp.status_code == 200
    assert resp.get_json() == {"by": "sam"}


def test_non_staff_gets_403(guarded):
    assert guarded.post("/_test/staff-only", headers=headers("vic", "non_staff")).status_code == 403


@pytest.mark.parametrize(
    "hdrs",
    [
        {},
        headers(token="wrong-token"),
        headers(token=""),
        headers(username=""),
        headers(username="   "),
        headers(username="x" * 151),
        headers(role="admin"),
        headers(role=""),
        headers(role="user"),
        {"X-Service-Token": TOKEN, "X-Actor": "sam", "X-Actor-Role": "staff"},
        {"HeatShield-Actor": "sam", "HeatShield-Actor-Role": "staff"},
        headers(token=TOKEN + "é"),
    ],
)
def test_missing_or_bad_credentials_are_401_even_for_staff_role(guarded, hdrs):
    assert guarded.post("/_test/staff-only", headers=hdrs).status_code == 401


def test_security_headers(client):
    resp = client.get("/health")
    assert resp.headers["X-Content-Type-Options"] == "nosniff"
    assert resp.headers["Cache-Control"] == "no-store"
    assert "default-src 'none'" in resp.headers["Content-Security-Policy"]


def test_unknown_route_is_json_404(client):
    resp = client.get("/nope")
    assert resp.status_code == 404
    assert "error" in resp.get_json()


def test_oversized_body_is_413(app):
    """Uses a real POST route, so the 64 KB limit is what rejects the request (not a 405)."""

    @app.post("/_test/echo")
    @require_actor(staff=True)
    def echo():
        return jsonify(request.get_json())

    client = app.test_client()
    small = client.post("/_test/echo", json={"note": "ok"}, headers=headers())
    assert small.status_code == 200
    big = client.post("/_test/echo", json={"note": "x" * (70 * 1024)}, headers=headers())
    assert big.status_code == 413
    assert "error" in big.get_json()


def test_unexpected_error_is_500_without_details(app):
    @app.get("/_test/boom")
    def boom():
        raise RuntimeError("secret internal detail")

    resp = app.test_client().get("/_test/boom")
    assert resp.status_code == 500
    assert resp.get_json() == {"error": "internal error"}
    assert b"secret" not in resp.data
