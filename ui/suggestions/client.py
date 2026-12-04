"""Calls to the suggestions API (US08a to US08c) for the review page. Only ``core.api`` talks HTTP."""

from typing import Any

from django.contrib.auth.models import AbstractBaseUser, AnonymousUser

from core import api

User = AbstractBaseUser | AnonymousUser


def pending_suggestions(user: User) -> list[dict[str, Any]]:
    return api.call("GET", "/suggestions", user=user, params={"status": "pending"})


def support_requests(user: User) -> list[dict[str, Any]]:
    return api.call("GET", "/support-requests", user=user)


def centres(user: User) -> list[dict[str, Any]]:
    return api.call("GET", "/centres", user=user)


def request_suggestion(user: User, *, support_request_id: int) -> dict[str, Any]:
    return api.call("POST", "/suggestions", user=user, json={"support_request_id": support_request_id})


def approve(user: User, suggestion_id: int) -> dict[str, Any]:
    return api.call("POST", f"/suggestions/{suggestion_id}/approve", user=user)


def edit(user: User, suggestion_id: int, *, category: str, priority: str, centre_id: int | None) -> dict[str, Any]:
    body = {"category": category, "priority": priority, "centre_id": centre_id}
    return api.call("POST", f"/suggestions/{suggestion_id}/edit", user=user, json=body)


def reject(user: User, suggestion_id: int, *, reason: str) -> dict[str, Any]:
    body = {"reason": reason} if reason else None
    return api.call("POST", f"/suggestions/{suggestion_id}/reject", user=user, json=body)
