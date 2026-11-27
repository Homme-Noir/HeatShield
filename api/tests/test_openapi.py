"""The API description must match the API: every documented path exists and every route is documented."""

import re

import pytest

from heatshield_api import Settings, create_app
from heatshield_api.shared.security import ACTOR_HEADER, ROLE_HEADER, TOKEN_HEADER

# Routes that exist but are not documented yet. Keep this empty: document the route instead.
UNDOCUMENTED: set[str] = set()
NOT_API = {"/docs", "/openapi.json", "/static/<path:filename>"}


def flask_path(rule: str) -> str:
    return rule.replace("{", "<").replace("}", ">")  # /x/{id} in OpenAPI is /x/<id> in Flask (converters ignored)


def without_converters(rule: str) -> str:
    """Drop Flask converters so routes compare with OpenAPI paths: /x/<int:id> becomes /x/<id>."""
    return re.sub(r"<(?:[^:<>]+:)?([^<>]+)>", r"<\1>", rule)


def implemented_paths(app):
    return {without_converters(r.rule) for r in app.url_map.iter_rules() if r.rule not in NOT_API}


def test_without_converters():
    assert without_converters("/support-requests/<int:request_id>") == "/support-requests/<request_id>"
    assert without_converters("/centres") == "/centres"


def test_spec_is_served_in_development(client):
    resp = client.get("/openapi.json")
    assert resp.status_code == 200
    spec = resp.get_json()
    assert spec["info"]["title"] == "HeatShield API"
    assert spec["openapi"].startswith("3.")


def test_documented_paths_all_exist(app, client):
    documented = {flask_path(p) for p in client.get("/openapi.json").get_json()["paths"]}
    assert documented <= implemented_paths(app)


def test_every_route_is_documented(app, client):
    documented = {flask_path(p) for p in client.get("/openapi.json").get_json()["paths"]}
    assert implemented_paths(app) - documented - UNDOCUMENTED == set()


def test_centres_is_documented_with_security_and_errors(client):
    op = client.get("/openapi.json").get_json()["paths"]["/centres"]["get"]
    assert set(op["responses"]) >= {"200", "401"}
    assert op["security"] == [{"ServiceToken": [], "Actor": [], "ActorRole": []}]


def test_health_needs_no_credentials_in_the_description(client):
    op = client.get("/openapi.json").get_json()["paths"]["/health"]["get"]
    assert "security" not in op


def test_security_schemes_use_the_real_header_names(client):
    schemes = client.get("/openapi.json").get_json()["components"]["securitySchemes"]
    names = {s["name"] for s in schemes.values()}
    assert names == {TOKEN_HEADER, ACTOR_HEADER, ROLE_HEADER}


def test_errors_keep_the_error_json_shape(client):
    resp = client.get("/centres")
    assert resp.status_code == 401
    assert resp.get_json() == {"error": "authentication required"}


def test_swagger_ui_page_and_its_csp(client):
    resp = client.get("/docs")
    assert resp.status_code == 200
    assert b"swagger" in resp.data.lower()
    csp = resp.headers["Content-Security-Policy"]
    assert "cdn.jsdelivr.net" in csp
    assert client.get("/health").headers["Content-Security-Policy"] == "default-src 'none'"


@pytest.mark.parametrize("docs_enabled, expected", [(False, 404), (True, 200)])
def test_docs_are_hidden_in_production_unless_enabled(tmp_path, docs_enabled, expected):
    settings = Settings(
        database_url=f"sqlite:///{tmp_path / 'p.sqlite3'}",
        env="production",
        service_token="a-long-random-secret-123",
        docs_enabled=docs_enabled,
    )
    client = create_app(settings).test_client()
    assert client.get("/openapi.json").status_code == expected
    assert client.get("/docs").status_code == expected
    assert client.get("/health").status_code == 200
