"""
HeatShield — Support Requests API
Author: Oluwakayode Falana
Student ID: 2525295
User Story: US04a
"""

from __future__ import annotations

from typing import Any

from flask import request
from flask_smorest import Blueprint

from heatshield_api.features import audit
from heatshield_api.features.support_requests import service
from heatshield_api.features.support_requests.models import SupportRequest
from heatshield_api.features.support_requests.schemas import (
    CATEGORIES,
    PRIORITIES,
    STATUSES,
    RequestCountsSchema,
    SupportRequestCreateSchema,
    SupportRequestSchema,
    SupportRequestUpdateSchema,
)
from heatshield_api.shared.db import db
from heatshield_api.shared.errors import NotFoundError, ValidationError
from heatshield_api.shared.openapi import AUTH_REQUIRED, ApiErrorSchema
from heatshield_api.shared.security import current_actor, require_actor
from heatshield_api.shared.validation import require_text


def create_blueprint() -> Blueprint:
    """Create and register the support request API routes."""
    bp = Blueprint("support_requests", __name__, description="Heatwave support requests")

    @bp.post("/support-requests")
    @bp.doc(
        summary="Create a support request",
        security=AUTH_REQUIRED,
        requestBody={"required": True, "content": {"application/json": {"schema": SupportRequestCreateSchema}}},
    )
    @bp.response(201, SupportRequestSchema)
    @bp.alt_response(400, schema=ApiErrorSchema, description="Invalid, missing or unknown fields")
    @bp.alt_response(401, schema=ApiErrorSchema, description="Missing or invalid service token or actor headers")
    @bp.alt_response(403, schema=ApiErrorSchema, description="Caller is not staff")
    @require_actor(staff=True)
    def create_support_request() -> dict[str, Any]:
        data = request.get_json(silent=True)

        if not isinstance(data, dict):
            raise ValidationError("A JSON object is required")

        allowed_fields = {"requester_name", "area", "description", "category", "priority"}

        for field in data:
            if field not in allowed_fields:
                raise ValidationError(f"Unknown field: {field}")

        category = data.get("category", "other")
        priority = data.get("priority", "medium")

        if category not in CATEGORIES:
            raise ValidationError("Invalid category")

        if priority not in PRIORITIES:
            raise ValidationError("Invalid priority")

        support_request = SupportRequest(
            requester_name=require_text(data.get("requester_name"), "requester_name", 120),
            area=require_text(data.get("area"), "area", 80),
            description=require_text(data.get("description"), "description", 500, multiline=True),
            status="pending",
            category=category,
            priority=priority,
        )

        db.session.add(support_request)
        db.session.commit()

        return support_request.to_dict()

    @bp.get("/support-requests")
    @bp.doc(
        summary="List support requests",
        description="Oldest first. Filters can be combined (US05a).",
        security=AUTH_REQUIRED,
        parameters=[
            {"name": "area", "in": "query", "schema": {"type": "string"}},
            {"name": "status", "in": "query", "schema": {"type": "string", "enum": list(STATUSES)}},
            {"name": "category", "in": "query", "schema": {"type": "string", "enum": list(CATEGORIES)}},
            {"name": "priority", "in": "query", "schema": {"type": "string", "enum": list(PRIORITIES)}},
        ],
    )
    @bp.alt_response(400, schema=ApiErrorSchema, description="Unsupported filter value")
    @bp.response(200, SupportRequestSchema(many=True))
    @bp.alt_response(401, schema=ApiErrorSchema, description="Missing or invalid service token or actor headers")
    @bp.alt_response(403, schema=ApiErrorSchema, description="Caller is not staff")
    @require_actor(staff=True)
    def list_support_requests() -> list[dict[str, Any]]:
        area = request.args.get("area", "").strip()
        status = request.args.get("status", "").strip()
        category = request.args.get("category", "").strip()
        priority = request.args.get("priority", "").strip()
        query = db.select(SupportRequest).order_by(SupportRequest.id)

        if area:
            query = query.where(SupportRequest.area == area)

        if status:
            if status not in STATUSES:
                raise ValidationError("Invalid status")
            query = query.where(SupportRequest.status == status)

        if category:
            if category not in CATEGORIES:
                raise ValidationError("Invalid category")
            query = query.where(SupportRequest.category == category)

        if priority:
            if priority not in PRIORITIES:
                raise ValidationError("Invalid priority")
            query = query.where(SupportRequest.priority == priority)

        return [record.to_dict() for record in db.session.scalars(query).all()]

    @bp.get("/support-requests/counts")
    @bp.doc(summary="Count outstanding and completed support requests (US07b)", security=AUTH_REQUIRED)
    @bp.response(200, RequestCountsSchema)
    @bp.alt_response(401, schema=ApiErrorSchema, description="Missing or invalid service token or actor headers")
    @bp.alt_response(403, schema=ApiErrorSchema, description="Caller is not staff")
    @require_actor(staff=True)
    def count_support_requests() -> dict[str, int]:
        """Return how many requests are outstanding and completed, and the total (US07b)."""
        return service.request_counts()

    @bp.get("/support-requests/<int:request_id>")
    @bp.doc(summary="Get one support request", security=AUTH_REQUIRED)
    @bp.response(200, SupportRequestSchema)
    @bp.alt_response(401, schema=ApiErrorSchema, description="Missing or invalid service token or actor headers")
    @bp.alt_response(403, schema=ApiErrorSchema, description="Caller is not staff")
    @bp.alt_response(404, schema=ApiErrorSchema, description="No support request has this id")
    @require_actor(staff=True)
    def get_support_request(request_id: int) -> dict[str, Any]:
        record = db.session.get(SupportRequest, request_id)

        if record is None:
            raise NotFoundError("Support request not found")

        return record.to_dict()

    @bp.patch("/support-requests/<int:request_id>")
    @bp.doc(
        summary="Update a support request",
        security=AUTH_REQUIRED,
        requestBody={"required": True, "content": {"application/json": {"schema": SupportRequestUpdateSchema}}},
    )
    @bp.response(200, SupportRequestSchema)
    @bp.alt_response(400, schema=ApiErrorSchema, description="Invalid, missing or unknown fields")
    @bp.alt_response(401, schema=ApiErrorSchema, description="Missing or invalid service token or actor headers")
    @bp.alt_response(403, schema=ApiErrorSchema, description="Caller is not staff")
    @bp.alt_response(404, schema=ApiErrorSchema, description="No support request has this id")
    @require_actor(staff=True)
    def update_support_request(request_id: int) -> dict[str, Any]:
        record = db.session.get(SupportRequest, request_id)

        if record is None:
            raise NotFoundError("Support request not found")

        data = request.get_json(silent=True)

        if not isinstance(data, dict) or not data:
            raise ValidationError("A non-empty JSON object is required")

        allowed_fields = {
            "requester_name": 120,
            "area": 80,
            "description": 500,
            "status": 20,
        }

        validated_data = {}

        for field, value in data.items():
            if field not in allowed_fields:
                raise ValidationError(f"Unknown field: {field}")

            cleaned_value = require_text(
                value,
                field,
                allowed_fields[field],
                multiline=field == "description",
            )

            if field == "status" and cleaned_value not in {
                "pending",
                "in_progress",
                "completed",
            }:
                raise ValidationError("Invalid status")

            validated_data[field] = cleaned_value

        old_status = record.status
        for field, value in validated_data.items():
            setattr(record, field, value)

        if record.status != old_status:  # US06b: status changes go in the audit trail, in the same commit
            audit.record(
                actor=current_actor().username,
                item_type="support_request",
                item_id=record.id,
                action="status_changed",
                old={"status": old_status},
                new={"status": record.status},
            )

        db.session.commit()

        return record.to_dict()

    return bp
