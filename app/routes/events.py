"""Event CRUD (docs/API.md, KAN-22).

GET    /api/events?q=&university=&club_id=   list, soonest first
GET    /api/events/<id>                      one event
POST   /api/events                           create (201)
PATCH  /api/events/<id>                      update the fields that are sent
DELETE /api/events/<id>                      204
"""
import re
from datetime import date, datetime

from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required
from sqlalchemy import or_

from app.errors import ApiError
from app.extensions import db
from app.models import Club, Event, University
from app.permissions import current_user, require_event_manager

events_bp = Blueprint("events", __name__, url_prefix="/api/events")

# Same names as the seed data and the frontend's category dropdown.
CATEGORIES = (
    "Academic",
    "Arts",
    "Business",
    "Career",
    "Community",
    "Music",
    "Social",
    "Sports",
    "Tech",
)
FIX_FIELDS = "Please fix the highlighted fields."
URL_RE = re.compile(r"^https?://\S+$")


def _body():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ApiError(400, "Request body must be a JSON object.")
    return data


def _get_event(event_id):
    event = db.session.get(Event, event_id)
    if event is None:
        raise ApiError(404, "Event not found.")
    return event


def _is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def _parse_start(value):
    """'2026-12-20T18:00' (optionally with seconds or a trailing Z) or '2026-12-20'."""
    if not isinstance(value, str) or not value.strip():
        return None
    text = value.strip()
    if text.endswith("Z"):
        text = text[:-1]
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    return parsed.replace(tzinfo=None, microsecond=0)


def _find_university(data):
    """The university the request names ('university' as a name, or 'university_id')."""
    if "university_id" in data:
        raw = data["university_id"]
        return db.session.get(University, raw) if _is_int(raw) else None
    name = data.get("university")
    if isinstance(name, str) and name.strip():
        return University.query.filter_by(name=name).first()
    return None


def _validate(data, event=None):
    """Return (clean values, errors). For PATCH (event given) only sent fields are checked."""
    partial = event is not None
    clean, errors = {}, {}

    def sent(field):
        return field in data or not partial

    if sent("title"):
        title = data.get("title")
        if not isinstance(title, str) or not title.strip():
            errors["title"] = "Title is required."
        elif len(title.strip()) > 200:
            errors["title"] = "Title must be 200 characters or fewer."
        else:
            clean["title"] = title.strip()

    if sent("category"):
        category = data.get("category")
        if not category:
            errors["category"] = "Choose a category."
        elif category not in CATEGORIES:
            errors["category"] = "Choose a supported category."
        else:
            clean["category"] = category

    if sent("description"):
        description = data.get("description")
        if not isinstance(description, str) or not description.strip():
            errors["description"] = "Description is required."
        else:
            clean["description"] = description.strip()

    if sent("start_at"):
        start_at = _parse_start(data.get("start_at"))
        if start_at is None:
            errors["start_at"] = "Enter a valid date and time (YYYY-MM-DDTHH:MM)."
        elif (
            start_at.date() < date.today()
            and (event is None or start_at != event.start_at)
        ):
            errors["start_at"] = "Date must be today or later."
        else:
            clean["start_at"] = start_at

    if sent("venue"):
        venue = data.get("venue")
        if not isinstance(venue, str) or not venue.strip():
            errors["venue"] = "Venue is required."
        elif len(venue.strip()) > 200:
            errors["venue"] = "Venue must be 200 characters or fewer."
        else:
            clean["venue"] = venue.strip()

    if sent("city"):
        city = data.get("city")
        if not isinstance(city, str) or not city.strip():
            errors["city"] = "City is required."
        elif len(city.strip()) > 100:
            errors["city"] = "City must be 100 characters or fewer."
        else:
            clean["city"] = city.strip()

    if "price_kes" in data:
        price = data["price_kes"]
        if price is None or price == "":
            clean["price_kes"] = 0
        elif isinstance(price, bool) or not isinstance(price, (int, float)):
            errors["price_kes"] = "Price must be a number."
        elif price < 0 or price != int(price):
            errors["price_kes"] = "Price must be a whole number of 0 or more."
        else:
            clean["price_kes"] = int(price)
    elif not partial:
        clean["price_kes"] = 0

    if "capacity" in data:
        capacity = data["capacity"]
        if capacity in (None, ""):
            clean["capacity"] = None
        elif not _is_int(capacity) or capacity < 0:
            errors["capacity"] = "Capacity must be a whole number of 0 or more."
        else:
            clean["capacity"] = capacity

    if "image_url" in data:
        url = data["image_url"]
        if url in (None, ""):
            clean["image_url"] = None
        elif not isinstance(url, str) or not URL_RE.match(url.strip()):
            errors["image_url"] = "Enter a valid http(s) URL."
        else:
            clean["image_url"] = url.strip()

    # The club decides the university, so check them together.
    club = None
    if sent("club_id"):
        club_id = data.get("club_id")
        if club_id in (None, ""):
            errors["club_id"] = "Choose the club hosting this event."
        elif not _is_int(club_id):
            errors["club_id"] = "Club must be a number."
        else:
            club = db.session.get(Club, club_id)
            if club is None:
                errors["club_id"] = "Club not found."
            else:
                clean["club_id"] = club.id
    elif event is not None:
        club = event.club

    if club is not None:
        if "university" in data or "university_id" in data:
            named = _find_university(data)
            if named is None:
                errors["university"] = "Choose a supported university."
            elif named.id != club.university_id:
                errors["club_id"] = (
                    f"This club belongs to {club.university.name}, "
                    f"not {named.name}."
                )
        if "club_id" not in errors:
            clean["university_id"] = club.university_id

    return clean, errors


@events_bp.get("")
def list_events():
    query = Event.query

    q = request.args.get("q", "").strip()
    if q:
        like = f"%{q}%"
        query = query.filter(
            or_(
                Event.title.ilike(like),
                Event.description.ilike(like),
                Event.venue.ilike(like),
            )
        )

    university = request.args.get("university")
    if university:
        if university.isdigit():
            query = query.filter(Event.university_id == int(university))
        else:
            query = query.join(University, Event.university_id == University.id).filter(
                University.name == university
            )

    club_id = request.args.get("club_id")
    if club_id:
        if not club_id.isdigit():
            raise ApiError(400, FIX_FIELDS, {"club_id": "Club must be a number."})
        query = query.filter(Event.club_id == int(club_id))

    events = query.order_by(Event.start_at, Event.id).all()
    return jsonify([event.to_dict() for event in events])


@events_bp.get("/<int:event_id>")
def get_event(event_id):
    return jsonify(_get_event(event_id).to_dict())


@events_bp.post("")
@jwt_required()
def create_event():
    user = current_user()
    clean, errors = _validate(_body())
    if errors:
        raise ApiError(400, FIX_FIELDS, errors)

    event = Event(created_by=user.id, **clean)
    db.session.add(event)
    db.session.commit()
    return jsonify(event.to_dict()), 201


@events_bp.patch("/<int:event_id>")
@jwt_required()
def update_event(event_id):
    event = _get_event(event_id)
    require_event_manager(event)
    clean, errors = _validate(_body(), event)
    if errors:
        raise ApiError(400, FIX_FIELDS, errors)

    for field, value in clean.items():
        setattr(event, field, value)
    db.session.commit()
    return jsonify(event.to_dict())


@events_bp.delete("/<int:event_id>")
@jwt_required()
def delete_event(event_id):
    event = _get_event(event_id)
    require_event_manager(event)
    db.session.delete(event)
    db.session.commit()
    return "", 204