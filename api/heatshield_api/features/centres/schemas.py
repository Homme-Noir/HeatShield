"""How a centre looks in API replies. Used for validation and for the OpenAPI description."""

import marshmallow as ma


class CentreSchema(ma.Schema):
    id = ma.fields.Integer(required=True, metadata={"example": 1})
    name = ma.fields.String(required=True, metadata={"example": "Elm Street Library"})
    area = ma.fields.String(required=True, metadata={"example": "Central"})
    capacity = ma.fields.Integer(required=True, metadata={"example": 15})
    is_open = ma.fields.Boolean(required=True)


class CentreOpenSchema(ma.Schema):
    """Body for closing or reopening a centre (centre-closure change request)."""

    is_open = ma.fields.Boolean(required=True, metadata={"description": "false closes the centre, true reopens it."})
