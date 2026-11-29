"""Who may change what. Call these inside a route that has @jwt_required()."""
from flask_jwt_extended import get_jwt_identity

from .errors import ApiError
from .extensions import db
from .models import User


def current_user():
    user = db.session.get(User, int(get_jwt_identity()))
    if user is None:
        raise ApiError(401, "Your session is invalid. Please log in again.")
    return user


def require_club_owner(club):
    if current_user().id != club.owner_id:
        raise ApiError(403, "Only the club's owner can do that.")


def require_event_manager(event):
    """The event's creator or the owner of its club."""
    user = current_user()
    if user.id not in (event.created_by, event.club.owner_id):
        raise ApiError(
            403, "Only the event's creator or the club's owner can do that."
        )