"""Values shared by more than one feature, defined once.

Support requests accept these categories and priorities (US05a), and the AI triage may only
suggest these (US08a). The database's check constraint on support_requests repeats them in SQL.
"""

from typing import Final

CATEGORIES: Final = ("welfare_check", "cooling_support", "other")
PRIORITIES: Final = ("low", "medium", "high")
