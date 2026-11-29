# UniVent API

Flask + PostgreSQL REST API for **UniVent**, a campus events app for Nairobi universities.
Students browse events and clubs, log in, save events, and club organisers manage their own content.

- **Live API:** https://univent-api.onrender.com (`/api/health`)
- **Live app:** https://uni-vent-front-end.vercel.app/
- **Frontend repo:** https://github.com/nobuyanzi07-cell/UniVent-FrontEnd

> The free Render service sleeps when idle, so the first request can take about 30 seconds.

## Features

- Accounts with **JWT authentication**: register, log in, `/api/auth/me`. Passwords are hashed.
- Four resources: **universities**, **clubs**, **events**, and **saved events**.
- **User-owned data and access control**
  - Anyone can read universities, clubs and events.
  - Creating a club or event requires login. The creator is recorded as the owner.
  - Only a club's owner can edit or delete the club.
  - Only an event's creator, or the owner of its club, can edit or delete the event.
  - Saved events are private to each user (`/api/me/saved`).
- Validation errors in one JSON shape, with per-field messages.
- Event search and filters (`q`, `university`, `club_id`).
- 100+ automated tests with pytest.

## Data model

University 1──* Club 1──* Event
User ──1 University (optional)
User 1── Club (owner_id)
User 1──* Event (created_by)
User 1──* SavedEvent *──1 Event (unique per user + event)


## Authentication

Token-based (JWT, Flask-JWT-Extended). The frontend (Vercel) and API (Render) run on different
domains, where session cookies would be blocked as third-party cookies; a bearer token works across them.

1. `POST /api/auth/register` or `POST /api/auth/login` returns `{ "token": "...", "user": {...} }`.
2. Send the token on protected requests: `Authorization: Bearer <token>`.
3. Tokens expire after 7 days. A missing, invalid or expired token returns `401`; acting on someone else's data returns `403`.

| Access | Routes |
| --- | --- |
| Public | `GET` events, clubs, universities · `POST /api/auth/register` · `POST /api/auth/login` |
| Login required | `GET /api/auth/me` · `POST` clubs and events · `/api/me/saved` |
| Owner only | `PATCH` / `DELETE` on a club (its owner), and on an event (its creator or its club's owner) |

Full request and response examples are in [`docs/API.md`](docs/API.md).

## Run it locally

Requires Python 3.12.

```bash
git clone https://github.com/nobuyanzi07-cell/UniVent-BackEnd.git
cd UniVent-BackEnd
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env            # or create .env as described below
flask --app wsgi db upgrade     # create the tables
python seed.py                  # add universities, clubs and events
flask --app wsgi run            # http://localhost:5000
```

`.env` (all optional locally):

| Variable | Purpose | Default |
| --- | --- | --- |
| `SECRET_KEY` | Signing key | dev-only value |
| `JWT_SECRET_KEY` | Token signing key | `SECRET_KEY` |
| `DATABASE_URL` | PostgreSQL URL | local SQLite file |
| `FRONTEND_URLS` | Allowed CORS origins, comma-separated | `http://localhost:5173` |
| `TICKETMASTER_API_KEY` | Featured events feed | empty |

## Tests

```bash
python -m pytest -q
```

## Deploy

`render.yaml` is a Render Blueprint: a web service plus a Postgres database. The build runs
`pip install`, `flask db upgrade` and `python seed.py`; the start command is `gunicorn wsgi:app`.
Set `FRONTEND_URLS` to the deployed frontend origin(s).

## Project layout

app/
init.py app factory
config.py settings from environment variables
models.py University, Club, Event, User, SavedEvent
permissions.py who may change what
errors.py one JSON error shape
routes/ auth, clubs, events, universities, saved, featured, health
migrations/ Alembic migrations
tests/ pytest suite
docs/API.md endpoint reference

EOF