"""
HeatShield — Support Requests API
Author: Oluwakayode Falana
Student ID: 2525295
User Story: US04a
"""

from __future__ import annotations

from flask import Blueprint, jsonify, request

from heatshield_api.features.support_requests.models import SupportRequest
from heatshield_api.shared.db import db
from heatshield_api.shared.security import require_actor


def create_blueprint() -> Blueprint:
    """Create and register the support request API routes."""
    bp = Blueprint("support_requests", __name__)

    @bp.post("/support-requests")
    @require_actor(staff=True)
    def create_support_request():
        data = request.get_json(silent=True)

        if not isinstance(data, dict):
            return jsonify({"error": "A JSON object is required"}), 400

        required_fields = ("requester_name", "area", "description")

        for field in required_fields:
            value = data.get(field)
            if not isinstance(value, str) or not value.strip():
                return jsonify({"error": f"{field} is required"}), 400

        limits = {"requester_name": 120, "area": 80, "description": 500}

        for field, limit in limits.items():
            if len(data[field].strip()) > limit:
                return jsonify({"error": f"{field} exceeds {limit} characters"}), 400
        category = data.get("category", "other")
        priority = data.get("priority", "medium")

        if category not in ("welfare_check", "cooling_support", "other"):
            return jsonify({"error": "Invalid category"}), 400

        if priority not in ("low", "medium", "high"):
            return jsonify({"error": "Invalid priority"}), 400
        support_request = SupportRequest(
            requester_name=data["requester_name"].strip(),
            area=data["area"].strip(),
            description=data["description"].strip(),
            status="pending",
            category=category,
            priority=priority,
        )

        db.session.add(support_request)
        db.session.commit()

        return jsonify(support_request.to_dict()), 201

    @bp.get("/support-requests")
    @require_actor()
    def list_support_requests():
        area = request.args.get("area", "").strip()
        status = request.args.get("status", "").strip()
        query = db.select(SupportRequest).order_by(SupportRequest.id)

        if area:
            query = query.where(SupportRequest.area == area)

        if status:
            if status not in {"pending", "in_progress", "completed"}:
                return jsonify({"error": "Invalid status"}), 400
            query = query.where(SupportRequest.status == status)
        category = request.args.get("category", "").strip()
        priority = request.args.get("priority", "").strip()

        if category:
            if category not in ("welfare_check", "cooling_support", "other"):
                return jsonify({"error": "Invalid category"}), 400
            query = query.where(SupportRequest.category == category)

        if priority:
            if priority not in ("low", "medium", "high"):
                return jsonify({"error": "Invalid priority"}), 400
            query = query.where(SupportRequest.priority == priority)
        records = db.session.scalars(query).all()
        return jsonify([record.to_dict() for record in records])

    @bp.get("/support-requests/<int:request_id>")
    @require_actor()
    def get_support_request(request_id: int):
        record = db.session.get(SupportRequest, request_id)

        if record is None:
            return jsonify({"error": "Support request not found"}), 404

        return jsonify(record.to_dict())

    @bp.patch("/support-requests/<int:request_id>")
    @require_actor(staff=True)
    def update_support_request(request_id: int):
        record = db.session.get(SupportRequest, request_id)

        if record is None:
            return jsonify({"error": "Support request not found"}), 404

        data = request.get_json(silent=True)

        if not isinstance(data, dict) or not data:
            return jsonify({"error": "A non-empty JSON object is required"}), 400

        allowed_fields = {
            "requester_name": 120,
            "area": 80,
            "description": 500,
            "status": 20,
        }

        for field, value in data.items():
            if field not in allowed_fields:
                return jsonify({"error": f"Unknown field: {field}"}), 400

            if not isinstance(value, str) or not value.strip():
                return jsonify({"error": f"Invalid value for {field}"}), 400

            value = value.strip()

            if len(value) > allowed_fields[field]:
                return jsonify({"error": f"{field} is too long"}), 400

            if field == "status" and value not in {"pending", "in_progress", "completed"}:
                return jsonify({"error": "Invalid status"}), 400

        for field, value in data.items():
            setattr(record, field, value.strip())

        db.session.commit()

        return jsonify(record.to_dict())

    return bp
