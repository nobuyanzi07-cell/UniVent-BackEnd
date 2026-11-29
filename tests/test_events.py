from datetime import datetime, timedelta

import pytest

from app.extensions import db
from app.models import Club, Event, University, User


def _future(days=30, hour=18):
    day = datetime.now() + timedelta(days=days)
    return day.replace(hour=hour, minute=0, second=0, microsecond=0)


def _get_or_create(model, defaults=None, **keys):
    """Reuse a row the shared test setup may already have created."""
    row = model.query.filter_by(**keys).first()
    if row is None:
        row = model(**keys, **(defaults or {}))
        db.session.add(row)
        db.session.flush()
    return row


def _get_or_create(model, defaults=None, **keys):
    """Reuse a row the shared test setup may already have created."""
    row = model.query.filter_by(**keys).first()
    if row is None:
        row = model(**keys, **(defaults or {}))
        db.session.add(row)
        db.session.flush()
    return row


def _get_or_create(model, defaults=None, **keys):
    """Reuse a row the shared test setup may already have created."""
    row = model.query.filter_by(**keys).first()
    if row is None:
        row = model(**keys, **(defaults or {}))
        db.session.add(row)
        db.session.flush()
    return row


def _get_or_create(model, defaults=None, **keys):
    """Reuse a row the shared test setup may already have created."""
    row = model.query.filter_by(**keys).first()
    if row is None:
        row = model(**keys, **(defaults or {}))
        db.session.add(row)
        db.session.flush()
    return row


@pytest.fixture()
def setup(app):
    """Two universities, a club at each, and ids to use in requests."""
    strath = _get_or_create(
        University, {"short_name": "SU"}, name="Strathmore University"
    )
    ku = _get_or_create(University, {"short_name": "KU"}, name="Kenyatta University")
    tech = _get_or_create(
        Club,
        {"description": "Code.", "owner_id": User.query.first().id},
        name="Events Test Tech Society",
        university_id=strath.id,
    )
    choir = _get_or_create(
        Club,
        {"description": "Sing."},
        name="Events Test Choir",
        university_id=ku.id,
    )
    db.session.commit()
    return {"strath": strath.id, "ku": ku.id, "tech": tech.id, "choir": choir.id}


def payload(setup, **overrides):
    data = {
        "title": "Hack Night",
        "category": "Tech",
        "description": "Build something in one evening.",
        "start_at": _future().strftime("%Y-%m-%dT%H:%M"),
        "venue": "Main Auditorium",
        "city": "Nairobi",
        "price_kes": 0,
        "image_url": None,
        "club_id": setup["tech"],
        "university": "Strathmore University",
    }
    data.update(overrides)
    return data


def make_event(setup, title="Hack Night", days=30, club="tech", **fields):
    club_row = db.session.get(Club, setup[club])
    event = Event(
        title=title,
        category="Tech",
        description="Desc",
        start_at=_future(days),
        venue="Hall",
        city="Nairobi",
        price_kes=0,
        club_id=club_row.id,
        created_by=User.query.first().id,
        university_id=club_row.university_id,
        **fields,
    )
    db.session.add(event)
    db.session.commit()
    return event.id


def fields_of(res):
    return res.get_json()["error"]["fields"]


# ---------- create ----------

def test_create_event(client, setup):
    res = client.post("/api/events", json=payload(setup))
    assert res.status_code == 201
    body = res.get_json()
    assert body["title"] == "Hack Night"
    assert body["price_kes"] == 0
    assert body["club"]["name"] == "Events Test Tech Society"
    assert body["university"]["name"] == "Strathmore University"
    assert body["university_id"] == setup["strath"]
    assert client.get(f"/api/events/{body['id']}").status_code == 200


def test_create_takes_university_from_the_club_when_not_sent(client, setup):
    data = payload(setup)
    del data["university"]
    res = client.post("/api/events", json=data)
    assert res.status_code == 201
    assert res.get_json()["university_id"] == setup["strath"]


def test_create_accepts_a_date_only_start(client, setup):
    day = _future().strftime("%Y-%m-%d")
    res = client.post("/api/events", json=payload(setup, start_at=day))
    assert res.status_code == 201
    assert res.get_json()["start_at"] == f"{day}T00:00:00Z"


def test_create_requires_fields(client, setup):
    res = client.post("/api/events", json={})
    assert res.status_code == 400
    fields = fields_of(res)
    for name in ("title", "category", "description", "start_at", "venue", "city", "club_id"):
        assert name in fields


def test_create_rejects_a_past_date(client, setup):
    past = (datetime.now() - timedelta(days=3)).strftime("%Y-%m-%dT%H:%M")
    res = client.post("/api/events", json=payload(setup, start_at=past))
    assert res.status_code == 400
    assert fields_of(res)["start_at"] == "Date must be today or later."


def test_create_rejects_a_bad_date(client, setup):
    res = client.post("/api/events", json=payload(setup, start_at="soon"))
    assert "start_at" in fields_of(res)


def test_create_rejects_a_negative_or_text_price(client, setup):
    assert "price_kes" in fields_of(client.post("/api/events", json=payload(setup, price_kes=-5)))
    assert "price_kes" in fields_of(client.post("/api/events", json=payload(setup, price_kes="free")))


def test_create_rejects_an_unknown_category(client, setup):
    res = client.post("/api/events", json=payload(setup, category="Gardening"))
    assert "category" in fields_of(res)


def test_create_rejects_an_unknown_club(client, setup):
    res = client.post("/api/events", json=payload(setup, club_id=999))
    assert fields_of(res)["club_id"] == "Club not found."


def test_create_rejects_a_club_from_another_university(client, setup):
    res = client.post("/api/events", json=payload(setup, club_id=setup["choir"]))
    assert res.status_code == 400
    assert fields_of(res)["club_id"] == (
        "This club belongs to Kenyatta University, not Strathmore University."
    )


def test_create_rejects_an_unknown_university(client, setup):
    res = client.post("/api/events", json=payload(setup, university="Hogwarts"))
    assert "university" in fields_of(res)


def test_create_rejects_a_bad_image_url_and_capacity(client, setup):
    res = client.post("/api/events", json=payload(setup, image_url="not a url", capacity=-1))
    fields = fields_of(res)
    assert "image_url" in fields and "capacity" in fields


def test_create_requires_a_json_object(client, setup):
    res = client.post("/api/events", data="nope", content_type="text/plain")
    assert res.status_code == 400


# ---------- list ----------

def test_list_is_soonest_first(client, setup):
    make_event(setup, "Later", days=40)
    make_event(setup, "Sooner", days=10)
    titles = [e["title"] for e in client.get("/api/events").get_json()]
    assert titles == ["Sooner", "Later"]


def test_list_filters_by_search_text(client, setup):
    make_event(setup, "Hack Night")
    make_event(setup, "Choir Concert")
    res = client.get("/api/events?q=hack")
    assert [e["title"] for e in res.get_json()] == ["Hack Night"]


def test_list_search_also_checks_the_venue(client, setup):
    make_event(setup, "Concert")
    assert len(client.get("/api/events?q=hall").get_json()) == 1


def test_list_filters_by_university_name_and_id(client, setup):
    make_event(setup, "Strath Event", club="tech")
    make_event(setup, "KU Event", club="choir")
    by_name = client.get("/api/events?university=Kenyatta%20University").get_json()
    by_id = client.get(f"/api/events?university={setup['ku']}").get_json()
    assert [e["title"] for e in by_name] == ["KU Event"]
    assert [e["title"] for e in by_id] == ["KU Event"]


def test_list_filters_by_club(client, setup):
    make_event(setup, "Strath Event", club="tech")
    make_event(setup, "KU Event", club="choir")
    res = client.get(f"/api/events?club_id={setup['tech']}")
    assert [e["title"] for e in res.get_json()] == ["Strath Event"]


def test_list_rejects_a_bad_club_id(client, setup):
    assert client.get("/api/events?club_id=abc").status_code == 400


# ---------- read ----------

def test_get_event(client, setup):
    event_id = make_event(setup)
    res = client.get(f"/api/events/{event_id}")
    assert res.status_code == 200
    assert res.get_json()["club"]["id"] == setup["tech"]


def test_get_missing_event_is_404(client, setup):
    res = client.get("/api/events/999")
    assert res.status_code == 404
    assert res.get_json()["error"]["message"] == "Event not found."


# ---------- update ----------

def test_patch_changes_only_the_fields_sent(client, setup):
    event_id = make_event(setup)
    res = client.patch(f"/api/events/{event_id}", json={"title": "Renamed", "price_kes": 500})
    assert res.status_code == 200
    body = res.get_json()
    assert body["title"] == "Renamed"
    assert body["price_kes"] == 500
    assert body["venue"] == "Hall"


def test_patch_with_the_full_edit_form_payload(client, setup):
    event_id = make_event(setup)
    res = client.patch(f"/api/events/{event_id}", json=payload(setup, title="Edited"))
    assert res.status_code == 200
    assert res.get_json()["title"] == "Edited"


def test_patch_validates_sent_fields(client, setup):
    event_id = make_event(setup)
    res = client.patch(f"/api/events/{event_id}", json={"title": "", "price_kes": -1})
    assert res.status_code == 400
    assert set(fields_of(res)) == {"title", "price_kes"}


def test_patch_can_move_the_event_to_a_club_at_another_university(client, setup):
    event_id = make_event(setup)
    res = client.patch(f"/api/events/{event_id}", json={"club_id": setup["choir"]})
    assert res.status_code == 200
    assert res.get_json()["university_id"] == setup["ku"]


def test_patch_rejects_a_university_that_does_not_match_the_club(client, setup):
    event_id = make_event(setup)
    res = client.patch(
        f"/api/events/{event_id}", json={"university": "Kenyatta University"}
    )
    assert res.status_code == 400
    assert "club_id" in fields_of(res)


def test_patch_allows_editing_an_event_that_has_already_started(client, setup):
    event_id = make_event(setup, days=-10)
    res = client.patch(f"/api/events/{event_id}", json={"venue": "New Hall"})
    assert res.status_code == 200
    assert res.get_json()["venue"] == "New Hall"


def test_patch_rejects_moving_the_start_into_the_past(client, setup):
    event_id = make_event(setup)
    past = (datetime.now() - timedelta(days=5)).strftime("%Y-%m-%dT%H:%M")
    res = client.patch(f"/api/events/{event_id}", json={"start_at": past})
    assert "start_at" in fields_of(res)


def test_patch_missing_event_is_404(client, setup):
    assert client.patch("/api/events/999", json={"title": "X"}).status_code == 404


# ---------- delete ----------

def test_delete_event(client, setup):
    event_id = make_event(setup)
    res = client.delete(f"/api/events/{event_id}")
    assert res.status_code == 204
    assert client.get(f"/api/events/{event_id}").status_code == 404


def test_delete_missing_event_is_404(client, setup):
    assert client.delete("/api/events/999").status_code == 404


def test_club_can_be_deleted_after_its_events_are_gone(client, setup):
    event_id = make_event(setup)
    assert client.delete(f"/api/clubs/{setup['tech']}").status_code == 409
    client.delete(f"/api/events/{event_id}")
    assert client.delete(f"/api/clubs/{setup['tech']}").status_code == 204
