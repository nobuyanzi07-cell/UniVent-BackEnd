def sub(old, new):
    text = open(path).read()
    if new in text:
        print("already done:", old.strip().splitlines()[0][:50])
        return
    assert text.count(old) == 1, f"expected one match for:\n{old}"
    open(path, "w").write(text.replace(old, new))

# ---- overview table ----
sub("| [Universities](#universities) |",
    "| [Authentication](#authentication) | `POST /api/auth/register`, `POST /api/auth/login`, `GET /api/auth/me` | Built |\n"
    "| [Universities](#universities) |")
sub("| [Featured](#featured-optional) |",
    "| [Saved events](#saved-events) | `GET`, `POST`, `DELETE /api/me/saved` | Built |\n"
    "| [Featured](#featured-optional) |")

# ---- Authentication section ----
AUTH = '''## Authentication

Accounts use **JWT bearer tokens**. Register or log in to get a token, then send it on protected requests:

Authorization: Bearer <token>


Tokens last 7 days. Password rules: at least 8 characters. Emails are stored lower-case and must be unique.

| Situation | Response |
| --- | --- |
| No token, or an invalid or expired one, on a protected route | `401` `{"error": {"status": 401, "message": "Log in to continue."}}` |
| Logged in, but not allowed to change that club or event | `403` `{"error": {"status": 403, "message": "Only the club's owner can do that."}}` |

### User object

```json
{
  "id": 1,
  "name": "Nathan",
  "email": "nathan@example.com",
  "university_id": null,
  "university": null,
  "created_at": "2026-11-30T09:00:00Z"
}
```

The password hash is never returned.

### POST /api/auth/register

Creates an account and logs it in.

| Field | Type | Rules |
| --- | --- | --- |
| `name` | string | Required, up to 100 characters |
| `email` | string | Required, a valid email, unique |
| `password` | string | Required, at least 8 characters |
| `university_id` | integer | Optional, an existing university |

**201** `{ "token": "<jwt>", "user": { ...user object } }`
**400** field errors, e.g. `{"fields": {"password": "Password must be at least 8 characters."}}`
**409** the email is already registered: `{"fields": {"email": "An account with this email already exists."}}`

### POST /api/auth/login

Body: `{ "email": "...", "password": "..." }`

**200** `{ "token": "<jwt>", "user": { ...user object } }`
**401** `Invalid email or password.` (the same message for a wrong password and an unknown email)

### GET /api/auth/me

Needs a token. **200** returns the user object for the token's owner.

### Who can do what

| Action | Who |
| --- | --- |
| Read universities, clubs, events | Anyone |
| Create a club | Any logged-in user (they become its `owner_id`) |
| Edit or delete a club | The club's owner |
| Create an event | Any logged-in user (recorded as `created_by`) |
| Edit or delete an event | The event's creator, or the owner of the event's club |
| Saved events | Each user sees and changes only their own |

Clubs and events that existed before accounts (the seed data) have no owner, so nobody can edit or delete them.

Clubs include `owner_id`. Events include `created_by`, and the embedded `club` includes `owner_id`.

---

'''
sub("## Health\n", AUTH + "## Health\n")

# ---- Saved events section ----
SAVED = '''## Saved events

The logged-in user's own list. All three endpoints need a token.

### GET /api/me/saved

**200** a list, newest first:

```json
[
  {
    "id": 4,
    "user_id": 1,
    "event_id": 7,
    "created_at": "2026-11-30T09:12:00Z",
    "event": { "...": "the full event object" }
  }
]
```

### POST /api/me/saved

Body: `{ "event_id": 7 }`

**201** the saved entry. **200** if it was already saved (saving twice is harmless).
**400** `event_id` missing or not a number. **404** `Event not found.`

### DELETE /api/me/saved/&lt;event_id&gt;

**204** removed. **404** if that event wasn't in the caller's saved list.

Deleting an event removes it from everyone's saved lists.

---

'''
sub("## Featured (optional)\n", SAVED + "## Featured (optional)\n")

# ---- login notes on the write endpoints ----
sub("### POST /api/clubs\n",
    "### POST /api/clubs\n\n**Login required.** The creator becomes the club's `owner_id`.\n")
sub("### PATCH /api/clubs/&lt;id&gt;\n",
    "### PATCH /api/clubs/&lt;id&gt;\n\n**Login required; club owner only** (`403` otherwise).\n")
sub("### DELETE /api/clubs/&lt;id&gt;\n",
    "### DELETE /api/clubs/&lt;id&gt;\n\n**Login required; club owner only** (`403` otherwise).\n")
sub("### POST /api/events\n",
    "### POST /api/events\n\n**Login required.** The creator is recorded as `created_by`.\n")
sub("### PATCH /api/events/&lt;id&gt;\n",
    "### PATCH /api/events/&lt;id&gt;\n\n**Login required; the event's creator or its club's owner** (`403` otherwise).\n")
sub("### DELETE /api/events/&lt;id&gt;\n",
    "### DELETE /api/events/&lt;id&gt;\n\n**Login required; the event's creator or its club's owner** (`403` otherwise).\n")
print("done")
PYEOF
git add docs/API.md && git commit -m "docs: authentication, ownership and saved events in API.md" && git push -u origin docs/api-auth