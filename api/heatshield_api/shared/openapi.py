"""The API's OpenAPI description and the Swagger UI page that shows it (flask-smorest).

Document each route as you build it: use `flask_smorest.Blueprint` instead of Flask's, describe the
reply with a marshmallow schema, and list the error statuses the route can return with
`alt_response`. `/openapi.json` and `/docs` are built from that, so they cannot describe a route
that does not exist. A test fails if a route is missing from the description.

The description and `/docs` are served only in development, or when HEATSHIELD_API_DOCS=1.
"""

from __future__ import annotations

from typing import Final

import marshmallow as ma
from apispec import BasePlugin
from flask import Flask
from flask_smorest import Api, Blueprint

from heatshield_api.shared.security import ACTOR_HEADER, ROLE_HEADER, TOKEN_HEADER

SWAGGER_UI_URL: Final = "https://cdn.jsdelivr.net/npm/swagger-ui-dist@5/"
DOCS_PATH: Final = "/docs"
OPENAPI_PATH: Final = "/openapi.json"
# Swagger UI loads its script and styles from the CDN above and starts itself with an inline script.
DOCS_CSP: Final = (
    "default-src 'none'; script-src https://cdn.jsdelivr.net 'unsafe-inline'; "
    "style-src https://cdn.jsdelivr.net 'unsafe-inline'; img-src data: https://cdn.jsdelivr.net; "
    "connect-src 'self'"
)

# All three headers are needed together (see shared/security.py), so one requirement lists all three.
AUTH_REQUIRED: Final[list[dict[str, list[str]]]] = [{"ServiceToken": [], "Actor": [], "ActorRole": []}]
SECURITY_SCHEMES: Final = {
    "ServiceToken": {"type": "apiKey", "in": "header", "name": TOKEN_HEADER, "description": "Shared service token."},
    "Actor": {"type": "apiKey", "in": "header", "name": ACTOR_HEADER, "description": "Username of the caller."},
    "ActorRole": {
        "type": "apiKey",
        "in": "header",
        "name": ROLE_HEADER,
        "description": "`staff` or `non_staff`. Routes that change records need `staff`.",
    },
}


class ApiErrorSchema(ma.Schema):
    """The body of every error reply (see shared/errors.py). Examples are set per reply below."""

    error = ma.fields.String(required=True)


#: The API's own messages for these, the same on every endpoint (shared/security.py).
FIXED_ERROR_MESSAGES: Final = {"401": "authentication required", "403": "staff role required"}


class ErrorExamplesPlugin(BasePlugin):
    """Give each error reply an example that fits it (US05b).

    One example on the shared schema made every 400, 404 and 409 say "authentication required".
    Now 401 and 403 show the API's real message, and other errors show that endpoint's own
    description of when it happens, for example "Suggestion or centre not found".
    """

    def operation_helper(self, path=None, operations=None, **kwargs):  # type: ignore[no-untyped-def]
        for operation in (operations or {}).values():
            for code, response in operation.get("responses", {}).items():
                content = response.get("content", {}).get("application/json") if isinstance(response, dict) else None
                if str(code)[0] in "45" and content and "ApiError" in str(content.get("schema")):
                    content["example"] = {"error": FIXED_ERROR_MESSAGES.get(str(code), response.get("description", ""))}


class HealthSchema(ma.Schema):
    status = ma.fields.String(required=True, metadata={"example": "ok"})


def health_blueprint() -> Blueprint:
    bp = Blueprint("health", __name__, description="Liveness check")

    @bp.get("/health")
    @bp.doc(summary="Liveness check", description="Needs no credentials.")
    @bp.response(200, HealthSchema)
    def health() -> dict[str, str]:
        return {"status": "ok"}

    return bp


def init_openapi(app: Flask, *, docs_visible: bool) -> Api:
    """Set up the description. Register every documented blueprint through the returned `Api`."""
    app.config.update(API_TITLE="HeatShield API", API_VERSION="0.1.0", OPENAPI_VERSION="3.0.3")
    if docs_visible:
        app.config.update(
            OPENAPI_URL_PREFIX="/",
            OPENAPI_JSON_PATH=OPENAPI_PATH.lstrip("/"),
            OPENAPI_SWAGGER_UI_PATH=DOCS_PATH.lstrip("/"),
            OPENAPI_SWAGGER_UI_URL=SWAGGER_UI_URL,
        )
    api = Api(app, spec_kwargs={"extra_plugins": [ErrorExamplesPlugin()]})
    api.DEFAULT_ERROR_RESPONSE_NAME = None  # our errors are {"error": ...}, not flask-smorest's own shape
    for name, scheme in SECURITY_SCHEMES.items():
        api.spec.components.security_scheme(name, scheme)
    api.register_blueprint(health_blueprint())
    return api
