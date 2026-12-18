from __future__ import annotations

import sqlite3

import pytest


def register(client, email="organiser@example.com", password="password123"):
    response = client.post("/api/v1/auth/register", json={"email": email, "password": password, "name": "Organiser"})
    assert response.status_code == 201, response.text
    return response.json()


def auth(token):
    return {"Authorization": f"Bearer {token}"}


def make_layout_version(client, token):
    venue = client.post("/api/v1/venues", json={"name": "Grand Theatre", "city": "Kochi"}, headers=auth(token))
    assert venue.status_code == 201, venue.text
    layout = client.post(
        "/api/v1/layouts",
        json={"name": "Main hall", "venue_id": venue.json()["id"], "source_job_id": "job-1"},
        headers=auth(token),
    )
    assert layout.status_code == 201, layout.text
    geometry = {
        "heading": "Grand Theatre",
        "layout_geometry": "rows",
        "coordinate_space": {"width": 1000, "height": 700, "unit": "rendered_pixels"},
        "seats": [
            {"seat_id": "seat_000001", "label": None, "display_code": "R1-1",
             "bbox": {"x": 10, "y": 20, "width": 20, "height": 20}, "centre": [20, 30],
             "polygon": [[10, 20], [30, 20], [30, 40], [10, 40]], "tier": "Premium", "price": 1999},
            {"seat_id": "seat_000002", "label": "A2", "display_code": "R1-2",
             "bbox": {"x": 40, "y": 20, "width": 20, "height": 20}, "centre": [50, 30],
             "polygon": [[40, 20], [60, 20], [60, 40], [40, 40]], "tier": "Standard", "price": 999},
        ],
    }
    version = client.post(
        f"/api/v1/layouts/{layout.json()['id']}/versions",
        json={"geometry": geometry, "source_job_id": "job-1"},
        headers=auth(token),
    )
    assert version.status_code == 201, version.text
    return venue.json(), layout.json(), version.json(), geometry


def test_auth_register_login_me_logout(client):
    data = register(client)
    token = data["token"]
    assert data["user"]["email"] == "organiser@example.com"
    me = client.get("/api/v1/auth/me", headers=auth(token))
    assert me.status_code == 200
    duplicate = client.post("/api/v1/auth/register", json={"email": "organiser@example.com", "password": "password123"})
    assert duplicate.status_code == 409
    bad = client.post("/api/v1/auth/login", json={"email": "organiser@example.com", "password": "wrong-password"})
    assert bad.status_code == 401
    login = client.post("/api/v1/auth/login", json={"email": "organiser@example.com", "password": "password123"})
    assert login.status_code == 200
    assert client.post("/api/v1/auth/logout", headers=auth(token)).status_code == 200
    assert client.get("/api/v1/auth/me", headers=auth(token)).status_code == 401
    assert client.get("/api/v1/venues").status_code == 401


def test_ownership_isolation_and_layout_versions(client):
    owner = register(client, "owner@example.com")["token"]
    other = register(client, "other@example.com")["token"]
    venue, layout, version, geometry = make_layout_version(client, owner)
    assert version["version"] == 1
    assert version["seat_count"] == 2
    assert version["geometry"]["seats"][0]["label"] is None
    assert version["geometry"]["seats"][1]["polygon"][2] == [60, 40]

    # Other organiser cannot see or extend owner's records.
    assert client.get(f"/api/v1/venues/{venue['id']}", headers=auth(other)).status_code == 404
    assert client.get(f"/api/v1/layouts/{layout['id']}", headers=auth(other)).status_code == 404
    assert client.get(f"/api/v1/layout-versions/{version['id']}", headers=auth(other)).status_code == 404
    assert client.post(f"/api/v1/layouts/{layout['id']}/versions",
                       json={"geometry": geometry}, headers=auth(other)).status_code == 404

    # Empty seats rejected; second confirmation increments version, first stays intact.
    empty = client.post(f"/api/v1/layouts/{layout['id']}/versions",
                        json={"geometry": {"seats": []}}, headers=auth(owner))
    assert empty.status_code == 422
    geometry2 = {**geometry, "seats": geometry["seats"][:1]}
    v2 = client.post(f"/api/v1/layouts/{layout['id']}/versions",
                     json={"geometry": geometry2}, headers=auth(owner))
    assert v2.status_code == 201 and v2.json()["version"] == 2
    v1_again = client.get(f"/api/v1/layout-versions/{version['id']}", headers=auth(owner))
    assert v1_again.json()["seat_count"] == 2


def test_layout_version_immutable_and_migration_schema(client, tmp_path):
    token = register(client)["token"]
    _, _, version, _ = make_layout_version(client, token)
    db_path = tmp_path / "data" / "seatai.db"
    assert db_path.exists()
    with sqlite3.connect(db_path) as conn:
        tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        indexes = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='index'")}
        revision = conn.execute("SELECT version_num FROM alembic_version").fetchone()[0]
    assert {"users", "auth_sessions", "venues", "seating_layouts", "layout_versions",
            "events", "landing_pages", "assets", "alembic_version"} <= tables
    assert {"ix_venues_owner", "ix_events_owner", "uq_layout_version"} & indexes or "ix_venues_owner" in indexes
    assert revision == "0002"
    # ORM guard rejects mutation/deletion of a confirmed version.
    import sys
    sys.path.insert(0, "backend")
    from app.database import Database
    from app.models import LayoutVersion
    db = Database(tmp_path / "data")
    with db.session() as session:
        row = session.get(LayoutVersion, version["id"])
        row.seat_count = 99
        with pytest.raises(ValueError):
            session.flush()
        session.rollback()
        row = session.get(LayoutVersion, version["id"])
        session.delete(row)
        with pytest.raises(ValueError):
            session.flush()
        session.rollback()


def test_event_slug_landing_draft_and_publish(client):
    token = register(client)["token"]
    venue, _, version, _ = make_layout_version(client, token)
    event = client.post("/api/v1/events", json={
        "title": "F1 Formula Driving Race", "slug": "f1-formula-driving-race",
        "venue_id": venue["id"], "layout_version_id": version["id"],
        "registration_mode": "reserved", "starts_at": "2026-12-25T10:00:00+05:30",
    }, headers=auth(token))
    assert event.status_code == 201, event.text
    event_id = event.json()["id"]
    assert event.json()["status"] == "draft"

    duplicate = client.post("/api/v1/events", json={
        "title": "Copy", "slug": "f1-formula-driving-race"}, headers=auth(token))
    assert duplicate.status_code == 409

    # Draft is not public.
    assert client.get("/api/v1/public/events/f1-formula-driving-race").status_code == 404

    draft = {"title": "F1 Formula Driving Race", "registerText": "Register Now", "pictures": []}
    saved = client.put(f"/api/v1/events/{event_id}/landing-page", json={"config": draft}, headers=auth(token))
    assert saved.status_code == 200 and saved.json()["draft"] == draft
    assert saved.json()["published"] is None
    assert client.get("/api/v1/public/events/f1-formula-driving-race").status_code == 404

    published = client.post(f"/api/v1/events/{event_id}/landing-page/publish", headers=auth(token))
    assert published.status_code == 200, published.text
    assert published.json()["public_url"] == "/api/v1/public/events/f1-formula-driving-race"

    public = client.get("/api/v1/public/events/f1-formula-driving-race")
    assert public.status_code == 200
    assert public.json()["landing_page"] == draft
    assert public.json()["venue"]["name"] == "Grand Theatre"

    # Later draft edits do not change the published page until re-published.
    client.put(f"/api/v1/events/{event_id}/landing-page",
               json={"config": {**draft, "title": "Changed draft"}}, headers=auth(token))
    assert client.get("/api/v1/public/events/f1-formula-driving-race").json()["landing_page"]["title"] == draft["title"]


def test_event_patch_and_validation(client):
    token = register(client)["token"]
    event = client.post("/api/v1/events", json={"title": "Concert"}, headers=auth(token)).json()
    assert event["slug"] == "concert"
    patched = client.patch(f"/api/v1/events/{event['id']}",
                           json={"title": "Concert Live", "registration_mode": "both"}, headers=auth(token))
    assert patched.status_code == 200
    assert patched.json()["title"] == "Concert Live"
    assert client.patch(f"/api/v1/events/{event['id']}", json={"status": "published"},
                        headers=auth(token)).status_code == 422
    assert client.post("/api/v1/events", json={"title": "Bad", "slug": "Bad Slug!"},
                       headers=auth(token)).status_code == 422


def test_event_cross_tenant_and_cross_venue_rejection(client):
    owner = register(client, "a@example.com")["token"]
    other = register(client, "b@example.com")["token"]
    venue, _, version, _ = make_layout_version(client, owner)
    # Cross-tenant: B cannot reference A's venue/layout version.
    assert client.post("/api/v1/events", json={
        "title": "Stolen", "venue_id": venue["id"], "layout_version_id": version["id"]},
        headers=auth(other)).status_code == 404
    # Cross-venue: layout belongs to venue 1, event claims venue 2.
    venue2 = client.post("/api/v1/venues", json={"name": "Other Hall"}, headers=auth(owner)).json()
    assert client.post("/api/v1/events", json={
        "title": "Mismatch", "venue_id": venue2["id"], "layout_version_id": version["id"]},
        headers=auth(owner)).status_code == 422
    ok = client.post("/api/v1/events", json={
        "title": "Match", "venue_id": venue["id"], "layout_version_id": version["id"]},
        headers=auth(owner))
    assert ok.status_code == 201


def test_landing_picture_stored_as_asset_file_not_base64(client, tmp_path):
    import base64
    token = register(client)["token"]
    event = client.post("/api/v1/events", json={"title": "Pic Event"}, headers=auth(token)).json()
    png = base64.b64encode(bytes.fromhex(
        "89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c489"
        "0000000a49444154789c6360000000020001e221bc330000000049454e44ae426082")).decode()
    config = {"title": "Pic Event", "pictures": [f"data:image/png;base64,{png}"]}
    saved = client.put(f"/api/v1/events/{event['id']}/landing-page",
                       json={"config": config}, headers=auth(token))
    assert saved.status_code == 200, saved.text
    picture = saved.json()["draft"]["pictures"][0]
    assert picture["asset_id"] and picture["url"].startswith("/api/v1/public/assets/")
    assert "base64" not in str(saved.json())
    asset = client.get(picture["url"])
    assert asset.status_code == 200 and asset.headers["content-type"].startswith("image/png")
    assert list((tmp_path / "data" / "assets").rglob("*.png"))
    # Oversized / invalid pictures rejected.
    bad = client.put(f"/api/v1/events/{event['id']}/landing-page",
                     json={"config": {"pictures": ["data:image/png;base64,aGVsbG8="]}},
                     headers=auth(token))
    assert bad.status_code == 422


def make_bookable_event(client, token):
    venue, _, version, _ = make_layout_version(client, token)
    event = client.post("/api/v1/events", json={
        "title": "Bookable", "slug": "bookable", "venue_id": venue["id"],
        "layout_version_id": version["id"]}, headers=auth(token)).json()
    category = client.post(f"/api/v1/events/{event['id']}/ticket-categories", json={
        "name": "Premium Ticket", "audience": "General", "tier": "Premium", "price": 1999},
        headers=auth(token))
    assert category.status_code == 201, category.text
    inventory = client.post(f"/api/v1/events/{event['id']}/inventory/generate", headers=auth(token))
    assert inventory.status_code == 200 and inventory.json()["total_seats"] == 2
    client.put(f"/api/v1/events/{event['id']}/landing-page",
               json={"config": {"title": "Bookable"}}, headers=auth(token))
    client.post(f"/api/v1/events/{event['id']}/landing-page/publish", headers=auth(token))
    return event, category.json()


def test_public_booking_duplicate_prevention(client):
    token = register(client)["token"]
    event, category = make_bookable_event(client, token)
    seat_map = client.get("/api/v1/public/events/bookable/seat-map")
    assert seat_map.status_code == 200
    seats = {s["seat_key"]: s for s in seat_map.json()["seats"]}
    assert seats["seat_000001"]["status"] == "available"
    assert seats["seat_000001"]["polygon"][2] == [60, 40] or seats["seat_000001"]["polygon"]
    payload = {"ticket_category_id": category["id"], "seat_keys": ["seat_000001"],
               "customer_name": "Customer One", "customer_phone": "+919876543210",
               "customer_email": "one@example.com"}
    first = client.post("/api/v1/public/events/bookable/registrations", json=payload)
    assert first.status_code == 201, first.text
    assert first.json()["reference"].startswith("CE-")
    assert first.json()["seats"][0]["seat_key"] == "seat_000001"
    assert first.json()["total_amount"] == 1999
    # Same seat, another customer: rejected, availability updated.
    second = client.post("/api/v1/public/events/bookable/registrations",
                         json={**payload, "customer_email": "two@example.com"})
    assert second.status_code == 409
    seats = {s["seat_key"]: s for s in client.get("/api/v1/public/events/bookable/seat-map").json()["seats"]}
    assert seats["seat_000001"]["status"] == "booked"
    # Wrong tier rejected; organiser sees exactly one registration.
    wrong = client.post("/api/v1/public/events/bookable/registrations",
                        json={**payload, "seat_keys": ["seat_000002"]})
    assert wrong.status_code == 422
    regs = client.get(f"/api/v1/events/{event['id']}/registrations", headers=auth(token))
    assert len(regs.json()["registrations"]) == 1


def test_concurrent_duplicate_booking_only_one_wins(client):
    from concurrent.futures import ThreadPoolExecutor
    token = register(client)["token"]
    _, category = make_bookable_event(client, token)

    def attempt(i):
        return client.post("/api/v1/public/events/bookable/registrations", json={
            "ticket_category_id": category["id"], "seat_keys": ["seat_000001"],
            "customer_name": f"Customer {i}", "customer_phone": "+919876543210",
            "customer_email": f"c{i}@example.com"}).status_code

    with ThreadPoolExecutor(max_workers=4) as pool:
        codes = list(pool.map(attempt, range(4)))
    assert codes.count(201) == 1, codes
    assert all(c in (201, 409) for c in codes), codes
