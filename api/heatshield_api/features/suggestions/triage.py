"""Triage adapters that turn a support request into a suggestion (US08a).

Two adapters share one result shape:

* :class:`MockTriageAdapter`: deterministic keyword rules written by the team. Its output is an
  *authored fixture*, not AI output, and is labelled that way.
* :class:`RecordedTriageAdapter`: replays outputs from a real AI model that the team saved in a
  JSON file, labelled *recorded AI output*. No recordings ship with the code.

Priority here is *operational* (how soon staff should act), never a clinical judgement.
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Final, Protocol

#: Must match the values support requests accept (US05a); a test checks this.
CATEGORIES: Final = ("welfare_check", "cooling_support", "other")
PRIORITIES: Final = ("low", "medium", "high")
PROVENANCES: Final = ("authored_fixture", "recorded_ai_output", "live_ai_output")
MISSING_FIELDS: Final = ("location", "support_needed")

COOLING_WORDS: Final = ("hot", "heat", "cool", "fan", "air con", "temperature", "overheat")
WELFARE_WORDS: Final = ("check on", "welfare", "alone", "elderly", "vulnerable", "neighbour", "isolated")
# Words that make a request more urgent to act on. Operational, not a medical assessment.
URGENT_WORDS: Final = ("dizzy", "faint", "unwell", "confused", "no water", "baby", "infant", "pregnant")
UNKNOWN_AREAS: Final = ("", "unknown", "n/a", "na", "none", "not known")


@dataclass(frozen=True)
class TriageResult:
    """What a triage adapter suggests for one request. Nothing here is confirmed."""

    summary: str
    category: str
    priority: str
    rationale: str
    support_option: str
    missing_fields: list[str] = field(default_factory=list)
    centre_id: int | None = None
    provenance: str = "authored_fixture"


@dataclass(frozen=True)
class CentreOption:
    """A centre the triage may suggest, with what the bookings slice says about it right now."""

    id: int
    area: str
    can_book: bool


class TriageAdapter(Protocol):
    def triage(self, request: Mapping[str, Any], centres: Sequence[CentreOption]) -> TriageResult | None: ...


def _found(text: str, words: Iterable[str]) -> list[str]:
    return [word for word in words if word in text]


def _summary(area: str, description: str) -> str:
    first_sentence = description.strip().split(". ")[0].rstrip(".")
    if len(first_sentence) > 140:
        first_sentence = first_sentence[:137].rstrip() + "..."
    return f"{area.strip() or 'Unknown area'}: {first_sentence}"


def _suggest_centre(area: str, centres: Sequence[CentreOption]) -> int | None:
    """Prefer an open centre with space in the request's own area, then any open centre with space."""
    bookable = [c for c in centres if c.can_book]
    same_area = [c for c in bookable if c.area.strip().lower() == area.strip().lower()]
    chosen = (same_area or bookable)[:1]
    return chosen[0].id if chosen else None


class MockTriageAdapter:
    """Keyword rules standing in for an AI model. Deterministic, so tests and demos are repeatable."""

    def triage(self, request: Mapping[str, Any], centres: Sequence[CentreOption]) -> TriageResult:
        area = str(request.get("area", ""))
        description = str(request.get("description", ""))
        text = description.lower()

        cooling = _found(text, COOLING_WORDS)
        welfare = _found(text, WELFARE_WORDS)
        urgent = _found(text, URGENT_WORDS)
        location_known = area.strip().lower() not in UNKNOWN_AREAS

        missing = [] if location_known else ["location"]
        if cooling:
            category, support_option = "cooling_support", "Cooling centre place"
        elif welfare:
            category, support_option = "welfare_check", "Welfare check call"
        else:
            category, support_option = "other", "Staff review"
            missing.append("support_needed")

        if urgent:
            priority = "high"
        elif category == "other":
            priority = "low"
        else:
            priority = "medium"

        matched = cooling + welfare + urgent
        reason = f"Matched words: {', '.join(matched)}." if matched else "No keywords matched."
        rationale = f"{reason} Operational priority from keyword rules, not a clinical assessment."
        wants_centre = category == "cooling_support" and location_known
        return TriageResult(
            summary=_summary(area, description),
            category=category,
            priority=priority,
            rationale=rationale,
            support_option=support_option,
            missing_fields=missing,
            centre_id=_suggest_centre(area, centres) if wants_centre else None,
            provenance="authored_fixture",
        )


class RecordingValidationError(ValueError):
    """A recording does not meet the expected triage format."""


class RecordedTriageAdapter:
    """Replays AI outputs saved in a JSON file: ``[{"description": ..., "output": {...}}, ...]``.

    A request is matched by its exact description. Recordings are checked when the file is loaded,
    so invalid recordings are rejected before reaching staff. A recorded output never chooses a
    centre: availability changes, so the centre always comes from current data.
    """

    REQUIRED: Final = ("summary", "category", "priority", "rationale", "support_option")

    def __init__(self, path: str | Path) -> None:
        records = json.loads(Path(path).read_text(encoding="utf-8"))

        if not isinstance(records, list):
            raise RecordingValidationError("Recordings must be a JSON list.")

        self._outputs: dict[str, dict[str, Any]] = {}

        for record in records:
            if not isinstance(record, dict):
                raise RecordingValidationError("Each recording must be an object.")

            description = record.get("description")
            output = record.get("output")

            if not isinstance(description, str) or not description.strip():
                raise RecordingValidationError("Recording requires a valid description.")

            if not isinstance(output, dict):
                raise RecordingValidationError("Recording requires an output object.")

            for key in self.REQUIRED:
                if not isinstance(output.get(key), str) or not output[key].strip():
                    raise RecordingValidationError(f"Recording has an invalid {key} field.")

            if output["category"] not in CATEGORIES:
                raise RecordingValidationError("Recording has an unsupported category.")

            if output["priority"] not in PRIORITIES:
                raise RecordingValidationError("Recording has an unsupported priority.")

            missing_fields = output.get("missing_fields", [])

            if not isinstance(missing_fields, list) or any(
                not isinstance(item, str) or item not in MISSING_FIELDS for item in missing_fields
            ):
                raise RecordingValidationError("Recording has invalid missing fields.")

            self._outputs[description] = output

    def triage(self, request: Mapping[str, Any], centres: Sequence[CentreOption]) -> TriageResult | None:
        output = self._outputs.get(str(request.get("description", "")))
        if output is None:
            return None
        wants_centre = output["category"] == "cooling_support" and "location" not in output.get("missing_fields", [])
        return TriageResult(
            summary=output["summary"],
            category=output["category"],
            priority=output["priority"],
            rationale=output["rationale"],
            support_option=output["support_option"],
            missing_fields=list(output.get("missing_fields", [])),
            centre_id=_suggest_centre(str(request.get("area", "")), centres) if wants_centre else None,
            provenance="recorded_ai_output",
        )
