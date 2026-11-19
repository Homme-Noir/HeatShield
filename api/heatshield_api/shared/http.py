"""Small helpers for reading a Flask request."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from flask import request

from heatshield_api.shared.errors import ValidationError


def json_object() -> Mapping[str, Any]:
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ValidationError("JSON object body required")
    return data
