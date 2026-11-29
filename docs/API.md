# UniVent API

The Flask REST API behind the UniVent React app.

- **Base URL:** `http://localhost:5000` locally. In production, the Render URL (the frontend's `VITE_API_URL`).
- **Format:** JSON in and out. Field names are `snake_case`.
- **Timestamps:** `YYYY-MM-DDTHH:MM:SSZ`, e.g. `2026-12-08T09:00:00Z`. Event times are Nairobi wall-clock time (the `Z` is added on output; the frontend reads the text as is).

| Resource | Endpoints | Status |
| --- | --- | --- |
| [Health](#health) | `GET /api/health` | Built |
| [Universities](#universities) | `GET /api/universities` | Built |
| [Clubs](#clubs) | `GET`, `POST`, `PATCH`, `DELETE /api/clubs` | Built |
| [Events](#events) | `GET`, `POST`, `PATCH`, `DELETE /api/events` | Built |
| [Featured](#featured-optional) | `GET /api/featured` | Built, optional |

---

## Errors

Every error has the same shape (`app/errors.py`):

```json
{
  "error": {
    "status": 400,
    "message": "Please fix the highlighted fields.",
    "fields": {
      "contact_email": "Enter a valid email address.",
      "description": "Description is required.",
      "university": "Choose a supported university."
    }
  }
}
```

- `fields` is only present on validation errors. Each key is the **request field name**, so the frontend can show the message next to that input.
- Raise errors with `ApiError(status, message, fields)`; don't build error JSON by hand.

| Status | When | Example `message` |
| --- | --- | --- |
| 400 | Validation failed (with `fields`) | `Please fix the highlighted fields.` |
| 400 | Body is not a JSON object | `Request body must be a JSON object.` |
| 404 | Unknown id or route | `Club not found.` |
| 409 | Conflict | `Club still has events.` |
| 500 | Unexpected server error | `Something went wrong on the server.` |
| 503 | Database down (`/api/health`) or Ticketmaster unavailable (`/api/featured`) | |

---

## Health

### GET /api/health

```json
{ "status": "ok", "database": "ok" }
```

`503` with `{"status": "degraded", "database": "unavailable"}` if the database can't be reached. Render uses this as its health check.

---

## Universities

Reference data, created by `seed.py` from `app/constants.py`. There are no write endpoints.

### University object

```json
{ "id": 3, "name": "Kenyatta University", "short_name": "KU" }
```

### GET /api/universities

All universities, sorted by name. The frontend uses this to fill the University dropdowns.

`200 OK`

```json
[
  { "id": 4, "name": "Jomo Kenyatta University of Agriculture and Technology", "short_name": "JKUAT" },
  { "id": 3, "name": "Kenyatta University", "short_name": "KU" }
]
```

---

## Clubs

`app/routes/clubs.py`. A club belongs to one university and has many events.

### Club object

```json
{
  "id": 5,
  "name": "KU Tech Club",
  "university": "Kenyatta University",
  "university_id": 3,
  "description": "Coding, hackathons and tech talks.",
  "contact_email": "tech@ku.example",
  "logo_url": null,
  "created_at": "2026-11-29T17:15:00Z"
}
```

| Field | Type | Rules |
| --- | --- | --- |
| `name` | string | Required, up to 100 characters. Unique within a university (not case-sensitive). |
| `university` / `university_id` | string / integer | Required. Send **either** the university's name (`university`) **or** its id (`university_id`). Errors for both come back under `university`. |
| `description` | string | Required |
| `contact_email` | string or null | Optional, must look like an email |
| `logo_url` | string or null | Optional, must start with `http://` or `https://` |

Responses always include both `university` (the name) and `university_id`.

### GET /api/clubs

List clubs, sorted by name.

| Query | Description |
| --- | --- |
| `university` | Only clubs at this university. Accepts the **name** or the **id**. |

```http
GET /api/clubs?university=Kenyatta%20University
GET /api/clubs?university=3
```

`200 OK`: an array of club objects.

### GET /api/clubs/&lt;id&gt;

`200 OK`: the club object plus its events (without the nested `club` and `university` objects):

```json
{
  "id": 5,
  "name": "KU Tech Club",
  "university": "Kenyatta University",
  "university_id": 3,
  "description": "Coding, hackathons and tech talks.",
  "contact_email": "tech@ku.example",
  "logo_url": null,
  "created_at": "2026-11-29T17:15:00Z",
  "events": [
    {
      "id": 5,
      "title": "KU Hackathon 2026",
      "category": "Tech",
      "description": "A 24-hour hackathon to build a solution for a campus problem.",
      "start_at": "2026-12-08T09:00:00Z",
      "venue": "KU Main Auditorium",
      "city": "Nairobi",
      "image_url": null,
      "price_kes": 0,
      "capacity": 150,
      "club_id": 5,
      "university_id": 3,
      "created_at": "2026-11-29T17:15:00Z"
    }
  ]
}
```

`404` `Club not found.`

### POST /api/clubs

```json
{
  "name": "KU Chess Club",
  "university": "Kenyatta University",
  "description": "Weekly chess.",
  "contact_email": null,
  "logo_url": null
}
```

`201 Created`: the new club object.

`400` example (duplicate name, unknown university):

```json
{
  "error": {
    "status": 400,
    "message": "Please fix the highlighted fields.",
    "fields": {
      "name": "A club with this name already exists at this university.",
      "university": "Choose a supported university."
    }
  }
}
```

### PATCH /api/clubs/&lt;id&gt;

Send only the fields to change; the same rules as POST apply to the fields you send.

A club that has events can't move to another university, because an event's university must match its club's:

```json
{ "error": { "status": 400, "message": "Please fix the highlighted fields.",
  "fields": { "university": "Move or delete this club's events before changing its university." } } }
```

`200 OK`: the updated club. `400` with `fields`. `404` if not found.

### DELETE /api/clubs/&lt;id&gt;

`204 No Content`. `404` if not found. `409` `Club still has events.` while the club has any events.

> **Times.** `start_at` is Nairobi local time (EAT, UTC+3), sent as `YYYY-MM-DDTHH:MM:SSZ`. The `Z` is a formatting quirk, not UTC. Display the value as-is and don't parse it as a UTC `Date`, or times will shift by 3 hours.

---

## Events

> **Status: built** (`app/routes/events.py`). The frontend uses it through `src/services/eventsApi.js`.

### Event object

This is `Event.to_dict()`:

```json
{
  "id": 5,
  "title": "KU Hackathon 2026",
  "category": "Tech",
  "description": "A 24-hour hackathon to build a solution for a campus problem.",
  "start_at": "2026-12-08T09:00:00Z",
  "venue": "KU Main Auditorium",
  "city": "Nairobi",
  "image_url": null,
  "price_kes": 0,
  "capacity": 150,
  "club_id": 5,
  "university_id": 3,
  "club": { "id": 5, "name": "KU Tech Club", "logo_url": null },
  "university": { "id": 3, "name": "Kenyatta University", "short_name": "KU" },
  "created_at": "2026-11-29T17:15:00Z"
}
```

| Field | Type | Rules |
| --- | --- | --- |
| `title` | string | Required, up to 200 characters |
| `category` | string | Required: `Academic`, `Arts`, `Business`, `Career`, `Community`, `Music`, `Social`, `Sports`, `Tech` |
| `description` | string | Required |
| `start_at` | string | Required. `YYYY-MM-DDTHH:MM` (seconds and a trailing `Z` are fine), or `YYYY-MM-DD` for midnight. Nairobi time (EAT, UTC+3). Must be today or later. An existing event may keep a past date while its other fields are edited. |
| `venue` | string | Required, up to 200 characters |
| `city` | string | Required, up to 100 characters |
| `price_kes` | integer | Optional, default `0` (free), whole number ≥ 0 |
| `capacity` | integer or null | Optional, whole number ≥ 0 |
| `image_url` | string or null | Optional, `http(s)://` URL |
| `club_id` | integer | Required, an existing club |
| `university` / `university_id` | string / integer | Optional; the event takes its club's university. If sent, it must be the club's university, otherwise `400` under `club_id`. |

### GET /api/events

List events, soonest first.

| Query | Description |
| --- | --- |
| `q` | Search title, description and venue (not case-sensitive) |
| `university` | Only events at this university (name or id) |
| `club_id` | Only events hosted by this club |

`200 OK`: an array of event objects.

### GET /api/events/&lt;id&gt;

`200 OK`: an event object. `404` `Event not found.`

### POST /api/events

What the Create Event form sends:

```json
{
  "title": "Code & Coffee",
  "category": "Tech",
  "description": "Morning coding session.",
  "start_at": "2026-12-21T09:30",
  "venue": "KU Library",
  "city": "Nairobi",
  "price_kes": 0,
  "image_url": null,
  "club_id": 5,
  "university": "Kenyatta University"
}
```

`201 Created`: the new event object.

`400` example:

```json
{
  "error": {
    "status": 400,
    "message": "Please fix the highlighted fields.",
    "fields": {
      "title": "Title is required.",
      "start_at": "Date must be today or later.",
      "club_id": "This club belongs to Kenyatta University, not Strathmore University."
    }
  }
}
```

The form shows `title`, `start_at`, `venue`, `city`, `category`, `description`, `price_kes`, `image_url`, `club_id` and `university` errors next to the matching input.

### PATCH /api/events/&lt;id&gt;

Send only the fields to change; same rules as POST. If `club_id` changes, `university_id` follows the new club. `200 OK`, `400`, or `404`.

### DELETE /api/events/&lt;id&gt;

`204 No Content`. Also removes the event from Saved Events (`saved_entries` cascade). `404` if not found.

---

## Featured (optional)

### GET /api/featured?city=&country=&size=

Featured events from Ticketmaster. The key stays on the server (`TICKETMASTER_API_KEY`). Results are cached for 10 minutes.

| Query | Description |
| --- | --- |
| `city` | e.g. `Nairobi` |
| `country` | Two-letter code, e.g. `KE` |
| `size` | `1`–`20`, default `6` |

`200 OK`: `{"events": [...], "count": 6}`. `400` if `size` is out of range. `503` if no key is set or Ticketmaster is down.