"""Turn untrusted values into clean text and numbers, or raise ValidationError."""

from __future__ import annotations

import re
from collections.abc import Collection, Iterable
from typing import Final

from heatshield_api.shared.errors import ValidationError

SINGLE_LINE_BAD: Final = re.compile(r"[\x00-\x1f\x7f]")
MULTI_LINE_BAD: Final = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")
#: The largest id SQLite can store (a signed 64-bit integer). A larger number would make the
#: database driver raise OverflowError, which surfaces as a 500 instead of a client error.
MAX_ID: Final = 2**63 - 1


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


def positive_int(value: object, field: str) -> int:
    """Accept a JSON whole number of 1 or more, such as a record id.

    Text such as ``"2"`` and decimals are refused rather than converted, so clients must send
    real numbers. ``True`` and ``False`` are refused too: Python treats ``bool`` as a subclass of
    ``int``, so without the explicit check ``true`` would be accepted as the id 1. Numbers above
    :data:`MAX_ID` are refused because the database cannot store them.

    Args:
        value: The untrusted value from a JSON body.
        field: The field name, used in the error message.

    Returns:
        The value, unchanged.

    Raises:
        ValidationError: The value is not a whole number from 1 to :data:`MAX_ID`.
    """
    if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= MAX_ID:
        raise ValidationError(f"{field} must be a positive whole number")
    return value


def reject_unknown_fields(data: Iterable[str], allowed: Collection[str]) -> None:
    """Refuse any field an endpoint does not accept.

    Without this, a misspelt field (``"centreid"``) would be silently ignored and the client
    would think the change had been made.

    Args:
        data: The field names sent by the client (a dict works directly).
        allowed: The field names the endpoint accepts.

    Raises:
        ValidationError: Naming the first field that is not allowed.
    """
    for field in data:
        if field not in allowed:
            raise ValidationError(f"Unknown field: {field}")
