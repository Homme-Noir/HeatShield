"""Response shape for the audit trail, used to document the API (US05b)."""

import marshmallow as ma

from heatshield_api.features.audit.models import ITEM_TYPES


class AuditEntrySchema(ma.Schema):
    """One recorded change: who made it, to what, the old and new values, and when."""

    id = ma.fields.Integer(required=True, metadata={"example": 1})
    actor = ma.fields.String(required=True, metadata={"example": "sam"})
    item_type = ma.fields.String(required=True, metadata={"enum": list(ITEM_TYPES), "example": "booking"})
    item_id = ma.fields.Integer(required=True, metadata={"example": 1})
    action = ma.fields.String(required=True, metadata={"example": "cancelled"})
    old_value = ma.fields.Dict(required=True, allow_none=True, metadata={"example": {"status": "active"}})
    new_value = ma.fields.Dict(required=True, allow_none=True, metadata={"example": {"status": "cancelled"}})
    created_at = ma.fields.String(required=True, metadata={"example": "2026-12-04T10:00:00+00:00"})
