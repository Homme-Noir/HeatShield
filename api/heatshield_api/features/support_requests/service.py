"""Rules about support requests that are not HTTP, so they can be tested directly.

Implements the request counts for user story US07b (acceptance criteria 3 and 4).
"""

from __future__ import annotations

from typing import Final

from sqlalchemy import func, select

from heatshield_api.features.support_requests.models import SupportRequest
from heatshield_api.shared.db import db

#: Statuses that still need staff action. Team decision: ``in_progress`` counts as outstanding.
OUTSTANDING_STATUSES: Final = frozenset({"pending", "in_progress"})
#: Statuses that need no further action.
COMPLETED_STATUSES: Final = frozenset({"completed"})


def request_counts() -> dict[str, int]:
    """Count outstanding and completed support requests.

    Requests are counted per status in one grouped query. A status with no requests does not
    appear in that result, so it is treated as 0. The two groups cover every status the database
    allows (see the check constraint on ``SupportRequest``), so ``outstanding + completed`` always
    equals ``total``.

    Returns:
        ``{"outstanding": n, "completed": n, "total": n}``.
    """
    query = select(SupportRequest.status, func.count()).group_by(SupportRequest.status)
    by_status = {status: count for status, count in db.session.execute(query)}
    return {
        "outstanding": sum(by_status.get(status, 0) for status in OUTSTANDING_STATUSES),
        "completed": sum(by_status.get(status, 0) for status in COMPLETED_STATUSES),
        "total": sum(by_status.values()),
    }
