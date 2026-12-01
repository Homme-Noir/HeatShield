"""AI triage suggestions: mock or recorded triage (US08a), kept pending and apart from confirmed records (US08b).

Saving a suggestion never changes a request or books a place.
Only a staff decision (US08c: approve, edit or reject) does.
"""

from heatshield_api.features.suggestions.decisions import approve_suggestion, edit_suggestion, reject_suggestion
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
    "approve_suggestion",
    "create_blueprint",
    "create_suggestion",
    "edit_suggestion",
    "get_suggestion",
    "list_suggestions",
    "reject_suggestion",
]
