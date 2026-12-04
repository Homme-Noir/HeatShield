from typing import Any


def search_requests(
    support_requests: list[dict[str, Any]],
    keyword: str,
) -> list[dict[str, Any]]:
    """Return support requests matching a keyword."""
    keyword = keyword.strip().casefold()

    if not keyword:
        return support_requests

    searchable_fields = (
        "requester_name",
        "description",
        "area",
    )

    return [
        request
        for request in support_requests
        if any(keyword in str(request.get(field, "")).casefold() for field in searchable_fields)
    ]
