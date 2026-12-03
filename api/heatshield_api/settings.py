"""Settings, read once from the environment and checked at startup."""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Final

DEV_SERVICE_TOKEN: Final = "dev-service-token"  # noqa: S105 - local development default, refused in production
MIN_TOKEN_LENGTH: Final = 16
MAX_BODY_BYTES: Final = 64 * 1024
DEFAULT_DATABASE_URL: Final = f"sqlite:///{Path(__file__).resolve().parent.parent / 'instance' / 'heatshield.sqlite3'}"


class SettingsError(RuntimeError):
    """The app was started with missing or unsafe settings."""


@dataclass(frozen=True, slots=True)
class Settings:
    database_url: str = DEFAULT_DATABASE_URL
    service_token: str = ""
    env: str = "production"
    testing: bool = False
    max_body_bytes: int = MAX_BODY_BYTES
    #: Optional JSON file of recorded AI triage outputs (US08a). Empty means the mock adapter only.
    triage_recordings: str = ""
    docs_enabled: bool = False
    #: JSON file of emergency terms and simulated protocol steps (US10e). Empty means the shipped default.
    emergency_protocol: str = ""

    @property
    def is_development(self) -> bool:
        return self.env == "development" or self.testing

    @property
    def docs_visible(self) -> bool:
        """Serve /openapi.json and /docs. Off in production unless HEATSHIELD_API_DOCS=1."""
        return self.docs_enabled or self.is_development

    @classmethod
    def from_env(cls, environ: Mapping[str, str] | None = None) -> Settings:
        env = os.environ if environ is None else environ
        return cls(
            database_url=env.get("HEATSHIELD_DATABASE_URL", DEFAULT_DATABASE_URL),
            service_token=env.get("HEATSHIELD_SERVICE_TOKEN", ""),
            env=env.get("HEATSHIELD_ENV", "production"),
            triage_recordings=env.get("HEATSHIELD_TRIAGE_RECORDINGS", ""),
            docs_enabled=env.get("HEATSHIELD_API_DOCS", "") == "1",
            emergency_protocol=env.get("HEATSHIELD_EMERGENCY_PROTOCOL", ""),
        )

    def validated(self) -> Settings:
        if self.is_development and not self.service_token:
            return replace(self, service_token=DEV_SERVICE_TOKEN)
        if self.service_token == DEV_SERVICE_TOKEN or len(self.service_token) < MIN_TOKEN_LENGTH:
            raise SettingsError(
                f"Set HEATSHIELD_SERVICE_TOKEN to a secret of at least {MIN_TOKEN_LENGTH} characters, "
                "or set HEATSHIELD_ENV=development for local work."
            )
        return self
