"""Turn untrusted values into clean text and numbers, or raise ValidationError."""

from __future__ import annotations

import re
from typing import Final

from heatshield_api.shared.errors import ValidationError

SINGLE_LINE_BAD: Final = re.compile(r"[\x00-\x1f\x7f]")
MULTI_LINE_BAD: Final = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")


def _clean(value: object, limit: int, multiline: bool) -> str | None:
    if not isinstance(value, str):
        return None
    text = value.strip()
    bad = MULTI_LINE_BAD if multiline else SINGLE_LINE_BAD
    if not text or len(text) > limit or bad.search(text):
        return None
    return text


def require_text(value: object, field: str, limit: int, *, multiline: bool = False) -> str:
    text = _clean(value, limit, multiline)
    if text is None:
        shape = "text" if multiline else "one line of text"
        raise ValidationError(f"{field} is required ({shape}, up to {limit} characters)")
    return text


def optional_text(value: object, field: str, limit: int, *, multiline: bool = False) -> str:
    if value is None or value == "":
        return ""
    text = _clean(value, limit, multiline)
    if text is None:
        shape = "text" if multiline else "one line of text"
        raise ValidationError(f"{field} must be {shape} up to {limit} characters")
    return text


def int_param(raw: str | None, name: str, *, default: int, low: int, high: int) -> int:
    if raw is None:
        return default
    try:
        value = int(raw)
    except ValueError:
        raise ValidationError(f"{name} must be a whole number from {low} to {high}") from None
    if not low <= value <= high:
        raise ValidationError(f"{name} must be a whole number from {low} to {high}")
    return value
