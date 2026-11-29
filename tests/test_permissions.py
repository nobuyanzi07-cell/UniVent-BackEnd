from datetime import datetime, timedelta

import pytest

from app.extensions import db
from app.models import Club, Event, University


def register(anon_client, email):
    res = anon_client.post(
        "/api/auth/register",
        json={"name": "Tester", "email": email, "password": "password123"},
    )
    body = res.get_json()
    return {"Authorization": f"Bearer {body['token']}"}, body["user"]["id"]


@pytest.fixture()
def world(app, anon_client):
    uni = University(name="Permissions University", short_name="PU")
    db.session.add(uni)
    db.session.flush()
    owner_auth, owner_id = register(anon_client, "owner@example.com")
    other_auth, other_id = register(anon_client, "other@example.com")
    club = Club(
        name="Permissions Club",
        university_id=uni.id,
        description="Test club.",
        owner_id=owner_id,
    )
    db.session.add(club)
    db.session.commit()
    return {
        "uni": uni.id,
        "club": club.id,
        "owner": owner_auth,
        "owner_id": owner_id,
        "other": other_auth,
        "other_id": other_id,
    }


def event_payload(club_id, **overrides):
    data = {
        "title": "Permissions Night",
        "category": "Tech",
        "description": "Testing who can edit.",
        "start_at": (datetime.now() + timedelta(days=30)).strftime("%Y-%m-%dT%H:%M"),
        "venue": "Hall",
        "city": "Nairobi",
        "club_id": club_id,
    }
    data.update(overrides)
    return data


def create_event(anon_client, world, who="other"):
    res = anon_client.post(
        "/api/events", json=event_payload(world["club"]), headers=world[who]
    )
    assert res.status_code == 201
    return res.get_json()


# ---------- reading stays public ----------

def test_reading_needs_no_login(anon_client, world):
    assert anon_client.get("/api/events").status_code == 200
    assert anon_client.get("/api/clubs").status_code == 200
    assert anon_client.get(f"/api/clubs/{world['club']}").status_code == 200


# ---------- events ----------

def test_creating_an_event_needs_login(anon_client, world):
    res = anon_client.post("/api/events", json=event_payload(world["club"]))
    assert res.status_code == 401


def test_the_creator_is_recorded(anon_client, world):
    event = create_event(anon_client, world, who="other")
    assert event["created_by"] == world["other_id"]


def test_the_creator_can_edit_and_delete_their_event(anon_client, world):
    event = create_event(anon_client, world, who="other")
    url = f"/api/events/{event['id']}"
    assert anon_client.patch(url, json={"title": "Mine"}, headers=world["other"]).status_code == 200
    assert anon_client.delete(url, headers=world["other"]).status_code == 204


def test_the_club_owner_can_manage_an_event_someone_else_created(anon_client, world):
    event = create_event(anon_client, world, who="other")
    url = f"/api/events/{event['id']}"
    assert anon_client.patch(url, json={"title": "Moderated"}, headers=world["owner"]).status_code == 200
    assert anon_client.delete(url, headers=world["owner"]).status_code == 204


def test_a_stranger_cannot_edit_or_delete_an_event(anon_client, world, app):
    event = create_event(anon_client, world, who="owner")
    url = f"/api/events/{event['id']}"
    stranger, _ = register(anon_client, "stranger@example.com")
    assert anon_client.patch(url, json={"title": "Hacked"}, headers=stranger).status_code == 403
    assert anon_client.delete(url, headers=stranger).status_code == 403
    assert db.session.get(Event, event["id"]).title == "Permissions Night"


def test_editing_or_deleting_an_event_needs_login(anon_client, world):
    event = create_event(anon_client, world, who="owner")
    url = f"/api/events/{event['id']}"
    assert anon_client.patch(url, json={"title": "X"}).status_code == 401
    assert anon_client.delete(url).status_code == 401


def test_an_event_with_no_owner_cannot_be_changed_by_a_stranger(anon_client, world):
    event = Event(
        title="Seeded",
        category="Tech",
        description="d",
        start_at=datetime.now() + timedelta(days=5),
        venue="Hall",
        city="Nairobi",
        club_id=world["club"],
        university_id=world["uni"],
    )
    db.session.add(event)
    db.session.commit()
    res = anon_client.delete(f"/api/events/{event.id}", headers=world["other"])
    assert res.status_code == 403


# ---------- clubs ----------

def test_creating_a_club_needs_login(anon_client, world):
    res = anon_client.post(
        "/api/clubs",
        json={"name": "New Club", "university_id": world["uni"], "description": "Hi"},
    )
    assert res.status_code == 401


def test_the_creator_becomes_the_club_owner(anon_client, world):
    res = anon_client.post(
        "/api/clubs",
        json={"name": "New Club", "university_id": world["uni"], "description": "Hi"},
        headers=world["other"],
    )
    assert res.status_code == 201
    assert res.get_json()["owner_id"] == world["other_id"]


def test_only_the_owner_can_edit_or_delete_a_club(anon_client, world):
    url = f"/api/clubs/{world['club']}"
    assert anon_client.patch(url, json={"description": "Hacked"}, headers=world["other"]).status_code == 403
    assert anon_client.delete(url, headers=world["other"]).status_code == 403
    assert anon_client.patch(url, json={"description": "Updated"}, headers=world["owner"]).status_code == 200
    assert anon_client.delete(url, headers=world["owner"]).status_code == 204


def test_editing_a_club_needs_login(anon_client, world):
    url = f"/api/clubs/{world['club']}"
    assert anon_client.patch(url, json={"description": "X"}).status_code == 401
    assert anon_client.delete(url).status_code == 401