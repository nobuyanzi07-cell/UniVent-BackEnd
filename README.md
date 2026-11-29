# UniVent-BackEnd

Flask REST API and PostgreSQL database for UniVent, Phase 2. It replaces the Ticketmaster API with full CRUD on two related resources: **Clubs** and **Events**. A club belongs to one university and has many events; an event's university must match its club's.

Frontend: [UniVent-FrontEnd](https://github.com/nobuyanzi07-cell/UniVent-FrontEnd)
API reference: [`docs/API.md`](docs/API.md)
Project structure and how to add a model or blueprint: [`docs/DEVELOPMENT.md`](docs/DEVELOPMENT.md)

## Setup

You need Python 3.11+. PostgreSQL is optional locally: SQLite works with no setup.

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env               # Windows: copy .env.example .env
python seed.py                     # creates the tables, then adds universities, clubs and events
flask --app wsgi run --port 5000
```

Check it: http://localhost:5000/api/health should return `{"status": "ok", "database": "ok"}`.

Then start the frontend (`npm run dev` in UniVent-FrontEnd). Vite forwards `/api` to port 5000.

Run the tests:

```bash
pytest -q
```

## Environment variables

### Backend (`.env` in this repo)

| Variable | Required | Example | Description |
| --- | --- | --- | --- |
| `FLASK_ENV` | No | `development` | `development`, `testing` or `production` |
| `SECRET_KEY` | Production | `change-me` | Flask secret key (Render generates one) |
| `DATABASE_URL` | No | `postgresql://postgres:password@localhost:5432/univent` | Defaults to `sqlite:///univent.db`. Render's `postgres://` URLs are converted automatically. |
| `FRONTEND_URLS` | Production | `http://localhost:5173,https://univent.vercel.app` | Origins allowed by CORS, comma-separated, no trailing slash. Defaults to `http://localhost:5173`. |
| `TICKETMASTER_API_KEY` | No | | Only for the optional `/api/featured` endpoint |

### Frontend (`.env` in UniVent-FrontEnd)

| Variable | Required | Example | Description |
| --- | --- | --- | --- |
| `VITE_API_URL` | Production only | `https://univent-api.onrender.com` | This API's URL. Leave empty locally. |
| `VITE_USE_MOCK` | No | `false` | `true` uses built-in mock data instead of the API |

Never commit `.env` files.

## API endpoints

Request and response examples for each one are in [`docs/API.md`](docs/API.md).

| Method | Endpoint | Success | Errors | Status |
| --- | --- | --- | --- | --- |
| GET | `/api/health` | 200 | 503 | Built |
| GET | `/api/universities` | 200 list | | Built |
| GET | `/api/clubs?university=` | 200 list | | Built |
| GET | `/api/clubs/<id>` | 200 club + events | 404 | Built |
| POST | `/api/clubs` | 201 club | 400 | Built |
| PATCH | `/api/clubs/<id>` | 200 club | 400, 404 | Built |
| DELETE | `/api/clubs/<id>` | 204 | 404, 409 | Built |
| GET | `/api/events?q=&university=&club_id=` | 200 list | | Planned (P2-04) |
| GET | `/api/events/<id>` | 200 event | 404 | Planned (P2-04) |
| POST | `/api/events` | 201 event | 400 | Planned (P2-04) |
| PATCH | `/api/events/<id>` | 200 event | 400, 404 | Planned (P2-04) |
| DELETE | `/api/events/<id>` | 204 | 404 | Planned (P2-04) |
| GET | `/api/featured?city=&country=&size=` | 200 | 400, 503 | Built (optional) |

Errors always look like:

```json
{ "error": { "status": 400, "message": "Please fix the highlighted fields.", "fields": { "name": "Name is required." } } }
```

## Frontend routes that call the API

| Path | Page | API calls |
| --- | --- | --- |
| `/` | Browse events | `GET /api/events` |
| `/events/:id` | Event details | `GET /api/events/:id`, `DELETE /api/events/:id` |
| `/clubs` | Clubs list | `GET /api/clubs` |
| `/clubs/:id` | Club details | `GET /api/clubs/:id`, `GET /api/events?club_id=` |
| `/clubs/new` | Create club | `GET /api/universities`, `POST /api/clubs` |
| `/clubs/:id/edit` | Edit club | `GET /api/clubs/:id`, `GET /api/universities`, `PATCH /api/clubs/:id` |
| `/create` | Create event | `GET /api/universities`, `GET /api/clubs?university=`, `POST /api/events` |
| `/saved` | Saved events | none (stored in the browser) |

## Deployment

`render.yaml` defines the web service (`gunicorn wsgi:app`, health check `/api/health`) and a free PostgreSQL database. On Render: **New → Blueprint →** pick this repo, then set `FRONTEND_URLS` in the dashboard.
