from app.extensions import db
from app.models import University, User


def register(anon_client, **overrides):
    data = {"name": "Nathan", "email": "nathan@example.com", "password": "password123"}
    data.update(overrides)
    return anon_client.post("/api/auth/register", json=data)


def auth_header(token):
    return {"Authorization": f"Bearer {token}"}


def test_register_returns_token_and_user(anon_client):
    res = register(anon_client)
    assert res.status_code == 201
    body = res.get_json()
    assert body["token"]
    assert body["user"]["email"] == "nathan@example.com"
    assert "password" not in body["user"]
    assert "password_hash" not in body["user"]


def test_password_is_stored_hashed(anon_client, app):
    register(anon_client)
    user = User.query.filter_by(email="nathan@example.com").first()
    assert user.password_hash != "password123"
    assert user.check_password("password123")


def test_register_normalises_the_email(anon_client):
    res = register(anon_client, email="  Nathan@Example.COM ")
    assert res.get_json()["user"]["email"] == "nathan@example.com"


def test_register_rejects_a_duplicate_email(anon_client):
    register(anon_client)
    res = register(anon_client, email="NATHAN@example.com")
    assert res.status_code == 409
    assert "email" in res.get_json()["error"]["fields"]


def test_register_validates_fields(anon_client):
    res = register(anon_client, name="", email="nope", password="short")
    assert res.status_code == 400
    fields = res.get_json()["error"]["fields"]
    assert set(fields) == {"name", "email", "password"}


def test_register_requires_a_json_object(anon_client):
    res = anon_client.post("/api/auth/register", data="x", content_type="text/plain")
    assert res.status_code == 400


def test_register_with_a_university(anon_client, app):
    uni = University(name="Auth Test University", short_name="ATU")
    db.session.add(uni)
    db.session.commit()
    res = register(anon_client, university_id=uni.id)
    assert res.status_code == 201
    assert res.get_json()["user"]["university"] == "Auth Test University"


def test_register_rejects_an_unknown_university(anon_client):
    res = register(anon_client, university_id=999)
    assert res.get_json()["error"]["fields"]["university_id"] == "University not found."


def test_login_succeeds(anon_client):
    register(anon_client)
    res = anon_client.post(
        "/api/auth/login",
        json={"email": "nathan@example.com", "password": "password123"},
    )
    assert res.status_code == 200
    assert res.get_json()["token"]


def test_login_fails_the_same_way_for_a_bad_password_or_unknown_email(anon_client):
    register(anon_client)
    wrong = anon_client.post(
        "/api/auth/login", json={"email": "nathan@example.com", "password": "wrong-pass"}
    )
    unknown = anon_client.post(
        "/api/auth/login", json={"email": "nobody@example.com", "password": "password123"}
    )
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.get_json() == unknown.get_json()


def test_me_returns_the_logged_in_user(anon_client):
    token = register(anon_client).get_json()["token"]
    res = anon_client.get("/api/auth/me", headers=auth_header(token))
    assert res.status_code == 200
    assert res.get_json()["email"] == "nathan@example.com"


def test_me_without_a_token_is_401_in_the_standard_error_shape(anon_client):
    res = anon_client.get("/api/auth/me")
    assert res.status_code == 401
    assert res.get_json()["error"]["status"] == 401


def test_me_with_a_garbage_token_is_401(anon_client):
    res = anon_client.get("/api/auth/me", headers=auth_header("not.a.token"))
    assert res.status_code == 401
    assert res.get_json()["error"]["status"] == 401