# SeatAI Backend Foundation (v10, Phase 1)

Phase 1 adds persistent organiser data behind the existing simple demo.
Recognition, the staged builder and the customer flow are unchanged.

**Explicitly excluded** (not implemented): event sessions, seat
holds/expiry, QR tickets, payment/refunds/checkout, sponsor roles and
customer accounts. Single-event seat inventory and persistent customer
registration with duplicate-booking prevention **are** included.

## Architecture

Code is separated; `backend/app/main.py` only wires the app together.

| Module | Responsibility |
|---|---|
| `backend/app/models.py` | SQLAlchemy ORM models, indexes, uniqueness, immutability guard |
| `backend/app/schemas.py` | Pydantic request/response schemas; public schema exposes public fields only |
| `backend/app/routers.py` | FastAPI routes |
| `backend/app/services.py` | Tenant-scoped queries and business rules |
| `backend/app/auth.py` | PBKDF2 passwords, hashed bearer sessions |
| `backend/app/database.py` | Engine/session setup, env-based URL, migration runner |
| `backend/migrations/` | Alembic migrations (`0001` initial schema) |
| `tests/test_backend_foundation.py` | Auth, tenant isolation, immutability, slug, draft/publish, assets |

Tenant isolation is mandatory at the service/query level: every
organiser-owned row carries `owner_id` and every organiser query filters by
it. Another organiser's records return 404. Frontend flags are never
trusted — event → venue/layout-version relationships are re-checked in the
service layer, including that a layout version belongs to the event's venue.

## Database configuration

- ORM: SQLAlchemy 2; migrations: Alembic.
- `DATABASE_URL` (or `SEATAI_DATABASE_URL`) selects the database.
- Default: SQLite at `<data_dir>/seatai.db` for the local demo
  (WAL, foreign keys, busy timeout).
- PostgreSQL-ready: set e.g.
  `DATABASE_URL=postgresql+psycopg://USER:PASSWORD@HOST:5432/seatai`
  and install a PostgreSQL driver in production. Use PostgreSQL before
  real public booking (transactions, row locking, unique constraints).
- See `.env.example` (no credentials). Never commit a real `.env`.

Setup / migration commands (from the project root, venv active):

```bash
pip install -r backend/requirements.txt
cd backend
alembic upgrade head        # apply migrations (also run automatically at app start)
alembic current             # show current revision
alembic downgrade base      # remove foundation tables (destructive; local only)
```

The initial migration is safe on a pre-Alembic demo database: it creates
only missing tables/indexes. Recognition jobs still use the filesystem
`JobStore`; the optional `X-API-Key` behaviour is unchanged.

## Schema

| Table | Purpose |
|---|---|
| `users` | Organiser accounts; unique email; PBKDF2 password hash |
| `auth_sessions` | Bearer sessions; only SHA-256 token hash stored; expiry indexed |
| `venues` | Organiser-owned venues (owner indexed) |
| `seating_layouts` | Named layouts linked to venue + source recognition job |
| `layout_versions` | Immutable confirmed geometry JSON + coordinate space; unique `(layout_id, version)`; ORM update/delete guard |
| `events` | Unique slug, registration mode, draft/published status, venue + layout-version references |
| `landing_pages` | Separate draft config and published snapshot per event |
| `assets` | Landing picture metadata; image files live under `<data_dir>/assets/...`, not base64 in the DB |
| `ticket_categories` | Per-event ticket type, audience, tier, price, limit, open/closed |
| `event_seats` | Single-event inventory from the approved layout version; unique `(event_id, seat_key)`; available/booked/blocked |
| `registrations` | Persistent customer registration (name/phone/email, reference, total) |
| `registration_seats` | Booked seats; unique `event_seat_id` prevents duplicate booking |

Referential integrity uses foreign keys with cascade/set-null rules as
appropriate. Confirmed layout versions cannot be mutated through the API
or ORM; corrections create the next version.

## Auth

- `POST /api/v1/auth/register` `{email, password, name?}` → `{token, expires_at, user}`
- `POST /api/v1/auth/login`, `POST /api/v1/auth/logout`, `GET /api/v1/auth/me`
- Passwords: PBKDF2-HMAC-SHA256, 310,000 iterations, random salt.
- Sessions expire after 7 days; send `Authorization: Bearer <token>`.
- The frontend clears an expired token and asks the organiser to log in again.

## APIs

Organiser (bearer token required):

- `POST/GET /api/v1/venues`, `GET /api/v1/venues/{id}`
- `POST/GET /api/v1/layouts`, `GET /api/v1/layouts/{id}`
- `POST /api/v1/layouts/{id}/versions` — confirm corrected recognised
  geometry; empty seats rejected; geometry/labels preserved exactly
  (unknown labels stay unknown)
- `GET /api/v1/layouts/{id}/versions`, `GET /api/v1/layout-versions/{id}`
- `POST/GET /api/v1/events`, `GET/PATCH /api/v1/events/{id}`
  (status cannot be patched; use publish)
- `GET/PUT /api/v1/events/{id}/landing-page` — draft config
- `POST /api/v1/events/{id}/landing-page/publish` — snapshot draft as
  published, return slug + `public_url`

Public (no auth, public fields only — no organiser email/diagnostics):

- `GET /api/v1/public/events/{slug}` — published events only; draft edits
  never affect the published snapshot until re-published. JSON foundation
  endpoint; a server-rendered public page is a later step.
- `GET /api/v1/public/assets/{asset_id}` — landing picture file.
- `GET /api/v1/public/events/{slug}/ticket-categories` — open categories + availability.
- `GET /api/v1/public/events/{slug}/seat-map` — approved layout geometry merged with live seat status.
- `POST /api/v1/public/events/{slug}/registrations` — confirm seats in one
  transaction: conditional seat claim + unique constraint; a seat already
  booked returns 409. Returns reference, category, seats and total.

Organiser booking APIs: `POST/GET /api/v1/events/{id}/ticket-categories`,
`POST /api/v1/events/{id}/inventory/generate` (idempotent; booked seats are
never reset), `GET /api/v1/events/{id}/registrations`.

Landing pictures: at most 3, PNG/JPG/WebP verified by content, each under
1.5 MB; base64 from the builder is decoded, stored as an asset file with
metadata, and replaced in the config by an asset reference.

Errors: 401 login/session, 404 not found (including other tenants'
records), 409 duplicate email/slug, 413 oversized picture/config,
422 validation.

## Frontend integration

Publish stage → collapsed **More options — Save to server (optional
organiser account)**. Additive only: no auto-upload, the local demo works
without an account, and the customer UI is unchanged. **Save to server**
stores venue, a new immutable layout version from the current recognised
seats, event and landing draft; **Publish on server** also syncs ticket categories, generates seat
inventory, publishes and shows the public booking link
(`demo.html?event=<slug>`): landing → ticket category → approved layout
seat selection (available highlighted, booked grey) → name/phone/email →
confirmation with reference, category, seats and total. Clear server errors are shown in place.

## Limits

- No email verification, password reset, roles or sharing yet.
- No rate limiting yet; add before public deployment.
- Public event endpoint returns JSON, not a rendered customer page.
- SQLite default is for the local demo; PostgreSQL for production.
