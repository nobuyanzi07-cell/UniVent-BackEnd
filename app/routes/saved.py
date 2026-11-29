"""The logged-in user's saved events.

GET    /api/me/saved               their saved events, newest first
POST   /api/me/saved               {"event_id": 3} -> 201 (200 if already saved)
DELETE /api/me/saved/<event_id>    204, or 404 if it wasn't saved
"""
from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required

from ..errors import ApiError
from ..extensions import db
from ..models import Event, SavedEvent
from ..permissions import current_user

saved_bp = Blueprint("saved", __name__, url_prefix="/api/me/saved")


@saved_bp.get("")
@jwt_required()
def list_saved():
    user = current_user()
    saved = (
        SavedEvent.query.filter_by(user_id=user.id)
        .order_by(SavedEvent.created_at.desc(), SavedEvent.id.desc())
        .all()
    )
    return jsonify([entry.to_dict() for entry in saved])


@saved_bp.post("")
@jwt_required()
def save_event():
    user = current_user()
    data = request.get_json(silent=True)
    event_id = data.get("event_id") if isinstance(data, dict) else None
    if isinstance(event_id, bool) or not isinstance(event_id, int):
        raise ApiError(
            400, "Please fix the highlighted fields.", {"event_id": "Event is required."}
        )
    if db.session.get(Event, event_id) is None:
        raise ApiError(404, "Event not found.")

    entry = SavedEvent.query.filter_by(user_id=user.id, event_id=event_id).first()
    if entry is not None:
        return jsonify(entry.to_dict()), 200

    entry = SavedEvent(user_id=user.id, event_id=event_id)
    db.session.add(entry)
    db.session.commit()
    return jsonify(entry.to_dict()), 201


@saved_bp.delete("/<int:event_id>")
@jwt_required()
def unsave_event(event_id):
    user = current_user()
    entry = SavedEvent.query.filter_by(user_id=user.id, event_id=event_id).first()
    if entry is None:
        raise ApiError(404, "That event isn't in your saved list.")
    db.session.delete(entry)
    db.session.commit()
    return "", 204