"""
HeatShield — Support Requests API
Author: Oluwakayode Falana
Student ID: 2525295
User Story: US04a
"""

from __future__ import annotations

from flask import Blueprint, jsonify, request
from flask.typing import ResponseReturnValue

from heatshield_api.features import audit
from heatshield_api.features.support_requests.models import SupportRequest
from heatshield_api.shared.db import db
from heatshield_api.shared.errors import NotFoundError, ValidationError
from heatshield_api.shared.security import current_actor, require_actor
from heatshield_api.shared.validation import require_text


def create_blueprint() -> Blueprint:
    """Create and register the support request API routes."""
    bp = Blueprint("support_requests", __name__)

    @bp.post("/support-requests")
    @require_actor(staff=True)
    def create_support_request() -> ResponseReturnValue:
        data = request.get_json(silent=True)

        if not isinstance(data, dict):
            raise ValidationError("A JSON object is required")

        allowed_fields = {"requester_name", "area", "description", "category", "priority"}

        for field in data:
            if field not in allowed_fields:
                raise ValidationError(f"Unknown field: {field}")

        category = data.get("category", "other")
        priority = data.get("priority", "medium")

        if category not in ("welfare_check", "cooling_support", "other"):
            raise ValidationError("Invalid category")

        if priority not in ("low", "medium", "high"):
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

        return jsonify(support_request.to_dict()), 201

    @bp.get("/support-requests")
    @require_actor(staff=True)
    def list_support_requests() -> ResponseReturnValue:
        area = request.args.get("area", "").strip()
        status = request.args.get("status", "").strip()
        category = request.args.get("category", "").strip()
        priority = request.args.get("priority", "").strip()
        query = db.select(SupportRequest).order_by(SupportRequest.id)

        if area:
            query = query.where(SupportRequest.area == area)

        if status:
            if status not in {"pending", "in_progress", "completed"}:
                raise ValidationError("Invalid status")
            query = query.where(SupportRequest.status == status)

        if category:
            if category not in ("welfare_check", "cooling_support", "other"):
                raise ValidationError("Invalid category")
            query = query.where(SupportRequest.category == category)

        if priority:
            if priority not in ("low", "medium", "high"):
                raise ValidationError("Invalid priority")
            query = query.where(SupportRequest.priority == priority)

        records = db.session.scalars(query).all()
        return jsonify([record.to_dict() for record in records])

    @bp.get("/support-requests/<int:request_id>")
    @require_actor(staff=True)
    def get_support_request(request_id: int) -> ResponseReturnValue:
        record = db.session.get(SupportRequest, request_id)

        if record is None:
            raise NotFoundError("Support request not found")

        return jsonify(record.to_dict())

    @bp.patch("/support-requests/<int:request_id>")
    @require_actor(staff=True)
    def update_support_request(request_id: int) -> ResponseReturnValue:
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

        return jsonify(record.to_dict())

    return bp
