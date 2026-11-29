"""Accounts: register, log in, and read the current user.

Login returns a JWT. The frontend sends it as `Authorization: Bearer <token>`.
"""
import re

from flask import Blueprint, jsonify, request
from flask_jwt_extended import create_access_token, get_jwt_identity, jwt_required

from ..errors import ApiError
from ..extensions import db
from ..models import University, User

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MIN_PASSWORD = 8


def _body():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ApiError(400, "Send a JSON object.")
    return data


def _text(data, key):
    value = data.get(key)
    return value.strip() if isinstance(value, str) else ""


def _with_token(user, status):
    token = create_access_token(identity=str(user.id))
    return jsonify({"token": token, "user": user.to_dict()}), status


@auth_bp.post("/register")
def register():
    data = _body()
    name = _text(data, "name")
    email = _text(data, "email").lower()
    password = data.get("password") if isinstance(data.get("password"), str) else ""
    university_id = data.get("university_id")

    errors = {}
    if not name:
        errors["name"] = "Name is required."
    elif len(name) > 100:
        errors["name"] = "Name must be 100 characters or fewer."
    if not email:
        errors["email"] = "Email is required."
    elif not EMAIL_RE.match(email) or len(email) > 255:
        errors["email"] = "Enter a valid email address."
    if len(password) < MIN_PASSWORD:
        errors["password"] = f"Password must be at least {MIN_PASSWORD} characters."
    if university_id is not None:
        if isinstance(university_id, bool) or not isinstance(university_id, int):
            errors["university_id"] = "University must be an id."
        elif db.session.get(University, university_id) is None:
            errors["university_id"] = "University not found."
    if errors:
        raise ApiError(400, "Please fix the highlighted fields.", errors)

    if User.query.filter_by(email=email).first():
        raise ApiError(
            409,
            "Please fix the highlighted fields.",
            {"email": "An account with this email already exists."},
        )

    user = User(name=name, email=email, university_id=university_id)
    user.set_password(password)
    db.session.add(user)
    db.session.commit()
    return _with_token(user, 201)


@auth_bp.post("/login")
def login():
    data = _body()
    email = _text(data, "email").lower()
    password = data.get("password") if isinstance(data.get("password"), str) else ""

    user = User.query.filter_by(email=email).first() if email else None
    # One message for both cases, so the API doesn't reveal which emails exist.
    if user is None or not user.check_password(password):
        raise ApiError(401, "Invalid email or password.")
    return _with_token(user, 200)


@auth_bp.get("/me")
@jwt_required()
def me():
    user = db.session.get(User, int(get_jwt_identity()))
    if user is None:
        raise ApiError(401, "Your session is invalid. Please log in again.")
    return jsonify(user.to_dict())