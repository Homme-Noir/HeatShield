"""
HeatShield — US10e Emergency-language flag
Author: Iwegbu Stephen
Student ID: 2528167
User Story: US10e

Finds configured emergency wording in a support request so staff can follow the SIMULATED
escalation protocol. This only flags wording for a person to act on: it makes no medical
assessment and gives no advice.

The terms and protocol steps live in a JSON file (``emergency_protocol.json`` next to this module,
or the file named by ``HEATSHIELD_EMERGENCY_PROTOCOL``), so they can change without a code change.
The file is checked when the app starts: a missing or broken file stops startup, because running
with no emergency check, and nobody noticing, would be unsafe.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Final

DEFAULT_PROTOCOL_PATH: Final = Path(__file__).resolve().parent / "emergency_protocol.json"
#: Curly and modifier apostrophes (U+2018, U+2019, U+02BC; phone keyboards type U+2019) read as a
#: plain ', so "can't" typed on a phone still matches the configured "can't".
_APOSTROPHES: Final = str.maketrans({"\u2018": "'", "\u2019": "'", "\u02bc": "'"})


@dataclass(frozen=True)
class EmergencyProtocol:
    """The configured emergency terms and the simulated steps staff see for a flagged request."""

    terms: tuple[str, ...]
    steps: tuple[str, ...]
    _patterns: tuple[tuple[str, re.Pattern[str]], ...] = field(repr=False, compare=False, default=())

    def find_terms(self, text: str) -> list[str]:
        """Return the configured terms found in ``text``, in the order the file lists them.

        Matching ignores case, needs whole words (``fit`` does not match ``benefit``) and allows
        any spaces or line breaks between the words of a phrase (``chest   pain``). Curly
        apostrophes (U+2019 and similar) count as straight ones.
        """
        text = text.translate(_APOSTROPHES)
        return [term for term, pattern in self._patterns if pattern.search(text)]


def _pattern(term: str) -> re.Pattern[str]:
    words = term.split()
    return re.compile(r"\b" + r"\s+".join(re.escape(word) for word in words) + r"\b", re.IGNORECASE)


def load_emergency_protocol(path: str | Path | None = None) -> EmergencyProtocol:
    """Read and check the protocol file.

    Args:
        path: The JSON file, ``{"terms": [...], "protocol_steps": [...]}``. ``None`` or empty
            means the default file shipped with the code.

    Returns:
        The checked protocol, ready to match text.

    Raises:
        ValueError: The file is missing, is not JSON, or has no usable terms or steps.
    """
    source = Path(path) if path else DEFAULT_PROTOCOL_PATH
    try:
        data = json.loads(source.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise ValueError(f"Cannot read the emergency protocol file {source}: {error}") from error

    terms = data.get("terms") if isinstance(data, dict) else None
    steps = data.get("protocol_steps") if isinstance(data, dict) else None
    if not isinstance(terms, list) or not terms or not all(isinstance(t, str) and t.strip() for t in terms):
        raise ValueError(f"The emergency protocol file {source} needs a non-empty list of text terms")
    if not isinstance(steps, list) or not steps or not all(isinstance(s, str) and s.strip() for s in steps):
        raise ValueError(f"The emergency protocol file {source} needs a non-empty list of text protocol_steps")

    cleaned = tuple(" ".join(term.translate(_APOSTROPHES).lower().split()) for term in terms)
    return EmergencyProtocol(
        terms=cleaned,
        steps=tuple(step.strip() for step in steps),
        _patterns=tuple((term, _pattern(term)) for term in cleaned),
    )
