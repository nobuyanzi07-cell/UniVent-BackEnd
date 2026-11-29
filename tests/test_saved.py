from datetime import datetime, timedelta

import pytest

from app.extensions import db
from app.models import Club, Event, SavedEvent, University


def register(anon_client, email):
    res = anon_client.post(
        "/api/auth/register",
        json={"name": "Tester", "email": email, "password": "password123"},
    )
    return {"Authorization": f"Bearer {res.get_json()['token']}"}


@pytest.fixture()
def world(app, anon_client):
    uni = University(name="Saved Test University", short_name="STU")
    db.session.add(uni)
    db.session.flush()
    club = Club(name="Saved Club", university_id=uni.id, description="Test.")
    db.session.add(club)
    db.session.flush()
    events = []
    for title in ("First", "Second"):
        event = Event(
            title=title,
            category="Tech",
            description="d",
            start_at=datetime.now() + timedelta(days=10),
            venue="Hall",
            city="Nairobi",
            club_id=club.id,
            university_id=uni.id,
        )
        db.session.add(event)
        events.append(event)
    db.session.commit()
    return {
        "events": [e.id for e in events],
        "alice": register(anon_client, "alice@example.com"),
        "bob": register(anon_client, "bob@example.com"),
    }


def test_saving_needs_login(anon_client, world):
    assert anon_client.get("/api/me/saved").status_code == 401
    res = anon_client.post("/api/me/saved", json={"event_id": world["events"][0]})
    assert res.status_code == 401
    assert anon_client.delete(f"/api/me/saved/{world['events'][0]}").status_code == 401


def test_save_and_list(anon_client, world):
    first, second = world["events"]
    res = anon_client.post("/api/me/saved", json={"event_id": first}, headers=world["alice"])
    assert res.status_code == 201
    assert res.get_json()["event"]["id"] == first
    anon_client.post("/api/me/saved", json={"event_id": second}, headers=world["alice"])
    listed = anon_client.get("/api/me/saved", headers=world["alice"]).get_json()
    assert [entry["event_id"] for entry in listed] == [second, first]


def test_saving_twice_is_harmless(anon_client, world):
    body = {"event_id": world["events"][0]}
    assert anon_client.post("/api/me/saved", json=body, headers=world["alice"]).status_code == 201
    assert anon_client.post("/api/me/saved", json=body, headers=world["alice"]).status_code == 200
    assert SavedEvent.query.count() == 1


def test_saved_lists_are_private(anon_client, world):
    event_id = world["events"][0]
    anon_client.post("/api/me/saved", json={"event_id": event_id}, headers=world["alice"])
    assert anon_client.get("/api/me/saved", headers=world["bob"]).get_json() == []


def test_two_users_can_save_the_same_event(anon_client, world):
    body = {"event_id": world["events"][0]}
    assert anon_client.post("/api/me/saved", json=body, headers=world["alice"]).status_code == 201
    assert anon_client.post("/api/me/saved", json=body, headers=world["bob"]).status_code == 201


def test_unsave_only_touches_your_own(anon_client, world):
    event_id = world["events"][0]
    anon_client.post("/api/me/saved", json={"event_id": event_id}, headers=world["alice"])
    assert anon_client.delete(f"/api/me/saved/{event_id}", headers=world["bob"]).status_code == 404
    assert anon_client.delete(f"/api/me/saved/{event_id}", headers=world["alice"]).status_code == 204
    assert anon_client.get("/api/me/saved", headers=world["alice"]).get_json() == []


def test_saving_validates_the_event(anon_client, world):
    missing = anon_client.post("/api/me/saved", json={}, headers=world["alice"])
    assert missing.status_code == 400
    assert "event_id" in missing.get_json()["error"]["fields"]
    unknown = anon_client.post("/api/me/saved", json={"event_id": 9999}, headers=world["alice"])
    assert unknown.status_code == 404


def test_deleting_an_event_removes_it_from_saved_lists(anon_client, world, client):
    event_id = world["events"][0]
    anon_client.post("/api/me/saved", json={"event_id": event_id}, headers=world["alice"])
    db.session.delete(db.session.get(Event, event_id))
    db.session.commit()
    assert anon_client.get("/api/me/saved", headers=world["alice"]).get_json() == []