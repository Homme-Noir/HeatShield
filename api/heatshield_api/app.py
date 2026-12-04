"""Composition root: settings, database, error handling and every slice's blueprint, wired in one place."""

from __future__ import annotations

from pathlib import Path

import click
from flask import Flask, Response, request

from heatshield_api.features import audit, bookings, centres, suggestions, support_requests
from heatshield_api.settings import Settings
from heatshield_api.shared.db import db, migrate
from heatshield_api.shared.errors import register_error_handlers
from heatshield_api.shared.openapi import DOCS_CSP, DOCS_PATH, init_openapi

MIGRATIONS = Path(__file__).resolve().parent.parent / "migrations"


def create_app(settings: Settings | None = None) -> Flask:
    settings = (settings or Settings.from_env()).validated()
    app = Flask("heatshield_api")
    app.config.update(
        TESTING=settings.testing,
        MAX_CONTENT_LENGTH=settings.max_body_bytes,
        SQLALCHEMY_DATABASE_URI=settings.database_url,
        HEATSHIELD_SERVICE_TOKEN=settings.service_token,
        HEATSHIELD_TRIAGE_RECORDINGS=settings.triage_recordings,
        HEATSHIELD_LIVE_AI_ENABLED=settings.live_ai_enabled,
        HEATSHIELD_LIVE_AI_API_KEY=settings.live_ai_api_key,
        HEATSHIELD_LIVE_AI_MODEL=settings.live_ai_model,
        HEATSHIELD_FICTIONAL_DEMO=settings.fictional_demo,
        HEATSHIELD_LIVE_AI_TIMEOUT=settings.live_ai_timeout,
        # US10e: checked now, so a missing or broken protocol file stops startup instead of reaching staff.
        HEATSHIELD_EMERGENCY_PROTOCOL=support_requests.load_emergency_protocol(settings.emergency_protocol),
    )
    if settings.database_url.startswith("sqlite:///"):
        Path(settings.database_url.removeprefix("sqlite:///")).parent.mkdir(parents=True, exist_ok=True)
    db.init_app(app)
    migrate.init_app(app, db, directory=str(MIGRATIONS), render_as_batch=True)
    api = init_openapi(app, docs_visible=settings.docs_visible)
    register_error_handlers(app)  # after the API setup, so our JSON error shape wins

    @app.after_request
    def security_headers(response: Response) -> Response:
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Cache-Control"] = "no-store"
        response.headers["Content-Security-Policy"] = DOCS_CSP if request.path == DOCS_PATH else "default-src 'none'"
        return response

    @app.cli.command("seed-centres")
    def seed_centres_command() -> None:
        """Load the fictional cooling centres (safe to repeat)."""
        click.echo(f"Added {centres.seed_centres()} centres.")

    api.register_blueprint(centres.create_blueprint())
    api.register_blueprint(support_requests.create_blueprint())
    api.register_blueprint(bookings.create_blueprint())
    api.register_blueprint(audit.create_blueprint())
    api.register_blueprint(suggestions.create_blueprint())
    return app
