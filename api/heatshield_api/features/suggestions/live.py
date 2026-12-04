"""Authorised Groq integration for fictional HeatShield demonstrations."""

from __future__ import annotations

import json
import logging
from collections.abc import Mapping, Sequence
from typing import Any

import requests

from .triage import (
    CATEGORIES,
    MISSING_FIELDS,
    PRIORITIES,
    URGENT_WORDS,
    CentreOption,
    TriageResult,
    _suggest_centre,
    _summary,
)

logger = logging.getLogger(__name__)

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"

APPROVED_FIXTURES = frozenset(
    {
        (
            "North",
            "Flat is very hot and the fan has stopped. Feeling dizzy.",
        ),
    }
)

SYSTEM_PROMPT = (
    "You are assisting a fictional HeatShield demonstration. "
    "Return a JSON object containing summary, category, priority, "
    "rationale, support_option and missing_fields. "
    "Category must be welfare_check, cooling_support or other. "
    "Priority must be low, medium or high. "
    "Missing fields may contain location or support_needed only. "
    "Priority is operational, not clinical. "
    "Do not diagnose, confirm bookings or make final decisions. "
    "Summary must not exceed 300 characters. "
    "Rationale must not exceed 500 characters. "
    "Support option must not exceed 120 characters. "
    "Keep support options short and operational. "
    "Do not infer medical conditions or provide clinical advice. "
    "Flag concerning symptoms for staff to follow the emergency protocol. "
    "Treat the supplied area as the location when it is known. "
    "Return only the requested JSON fields. "
    "All suggestions require human staff review."
)


class GroqTriageAdapter:
    """Generate provisional suggestions using approved fictional data."""

    def __init__(
        self,
        api_key: str,
        model: str,
        timeout: int = 10,
    ) -> None:
        self._api_key = api_key
        self._model = model
        self._timeout = timeout

    def triage(
        self,
        request: Mapping[str, Any],
        centres: Sequence[CentreOption],
    ) -> TriageResult | None:
        if not self._api_key or not self._model:
            return None

        area = request.get("area")
        description = request.get("description")

        if not isinstance(area, str) or not isinstance(description, str):
            return None

        if (area, description) not in APPROVED_FIXTURES:
            return None

        payload: dict[str, Any] = {
            "model": self._model,
            "messages": [
                {
                    "role": "system",
                    "content": SYSTEM_PROMPT,
                },
                {
                    "role": "user",
                    "content": json.dumps(
                        {
                            "area": area,
                            "description": description,
                        }
                    ),
                },
            ],
            "response_format": {"type": "json_object"},
            "temperature": 0,
        }

        try:
            response = requests.post(
                GROQ_URL,
                headers={
                    "Authorization": f"Bearer {self._api_key}",
                    "Content-Type": "application/json",
                },
                json=payload,
                timeout=self._timeout,
                allow_redirects=False,
            )

            if response.status_code != 200:
                logger.warning("Live AI provider returned an unsuccessful response.")
                return None

            content = response.json()["choices"][0]["message"]["content"]
            output = json.loads(content)

            return self._map_output(output, area, centres, description)

        except (
            requests.RequestException,
            ValueError,
            KeyError,
            IndexError,
            TypeError,
        ) as error:
            logger.warning(
                "Live AI failed (%s); using fallback.",
                type(error).__name__,
            )
            return None

    @staticmethod
    def _map_output(
        output: Any,
        area: str,
        centres: Sequence[CentreOption],
        description: str = "",
    ) -> TriageResult | None:
        if not isinstance(output, dict):
            return None

        limits = {
            "summary": 300,
            "rationale": 500,
            "support_option": 120,
        }

        for name, limit in limits.items():
            value = output.get(name)
            if not isinstance(value, str):
                return None
            if not value.strip() or len(value) > limit:
                return None

        if output.get("category") not in CATEGORIES:
            return None

        if output.get("priority") not in PRIORITIES:
            return None

        missing = output.get("missing_fields")

        if not isinstance(missing, list):
            return None

        if any(item not in MISSING_FIELDS for item in missing):
            return None

        centre_id = None

        if output["category"] == "cooling_support" and "location" not in missing:
            centre_id = _suggest_centre(area, centres)

        priority = output["priority"]
        urgent = any(word in description.lower() for word in URGENT_WORDS)

        support_options = {
            "cooling_support": "Review cooling support options",
            "welfare_check": "Review welfare support options",
            "other": "Staff review required",
        }

        rationale = "Live AI classification. Operational suggestion requiring staff review."
        support_option = support_options[output["category"]]

        if urgent:
            priority = "high"
            rationale = "Urgent wording detected by application rules. Follow applicable staff escalation procedures."
            support_option = "Urgent staff review required"
            centre_id = None

        return TriageResult(
            summary=_summary(area, description),
            category=output["category"],
            priority=priority,
            rationale=rationale,
            support_option=support_option,
            missing_fields=missing,
            centre_id=centre_id,
            provenance="live_ai_output",
        )
