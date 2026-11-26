"""AI triage suggestions: mock or recorded triage (US08a), kept pending and apart from confirmed records (US08b).

Saving a suggestion never changes a request or books a place. Only a staff decision (US08c) does.
"""

from heatshield_api.features.suggestions.models import STATUSES, Suggestion
from heatshield_api.features.suggestions.routes import create_blueprint
from heatshield_api.features.suggestions.service import create_suggestion, get_suggestion, list_suggestions
from heatshield_api.features.suggestions.triage import (
    CATEGORIES,
    PRIORITIES,
    MockTriageAdapter,
    RecordedTriageAdapter,
    TriageResult,
)

__all__ = [
    "CATEGORIES",
    "PRIORITIES",
    "STATUSES",
    "MockTriageAdapter",
    "RecordedTriageAdapter",
    "Suggestion",
    "TriageResult",
    "create_blueprint",
    "create_suggestion",
    "get_suggestion",
    "list_suggestions",
]
