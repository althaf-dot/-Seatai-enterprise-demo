"""Foundation API routers (auth, venues, layouts, events, landing, public)."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import APIRouter, Header, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from . import services
from .auth import bearer_token, current_user, hash_password, issue_session, token_hash, verify_password
from .database import Database
from .models import (Asset, AuthSession, Event, EventSeat, LandingPage, LayoutVersion,
                     Registration, SeatingLayout, TicketCategory, User, Venue)
from .schemas import (
    AuthOut, EventCreate, EventPatch, LandingPut, LayoutCreate, LayoutVersionCreate,
    LoginRequest, PublicEventOut, PublicRegistrationCreate, RegisterRequest,
    TicketCategoryCreate, UserOut, VenueCreate,
)


def _user_out(user: User) -> dict[str, Any]:
    return {"id": user.id, "email": user.email, "name": user.name, "created_at": user.created_at.isoformat()}


def _row(obj, fields: tuple[str, ...]) -> dict[str, Any]:
    data = {}
    for field in fields:
        value = getattr(obj, field)
        data[field] = value.isoformat() if hasattr(value, "isoformat") else value
    return data


VENUE_FIELDS = ("id", "owner_id", "name", "city", "address", "created_at", "updated_at")
LAYOUT_FIELDS = ("id", "owner_id", "venue_id", "name", "source_job_id", "created_at", "updated_at")
EVENT_FIELDS = ("id", "owner_id", "venue_id", "layout_version_id", "title", "slug", "description",
                "starts_at", "registration_mode", "status", "created_at", "updated_at")


def _version_out(v: LayoutVersion) -> dict[str, Any]:
    return {
        "id": v.id, "layout_id": v.layout_id, "owner_id": v.owner_id, "version": v.version,
        "geometry": v.geometry, "coordinate_space": v.coordinate_space,
        "source_job_id": v.source_job_id, "seat_count": v.seat_count,
        "created_at": v.created_at.isoformat(),
    }


def _landing_out(page: LandingPage | None, event_id: str) -> dict[str, Any]:
    if page is None:
        return {"event_id": event_id, "draft": {}, "published": None, "published_at": None}
    return {
        "event_id": event_id, "draft": page.draft_config or {},
        "published": page.published_config,
        "published_at": page.published_at.isoformat() if page.published_at else None,
        "updated_at": page.updated_at.isoformat(),
    }


def create_foundation_router(db: Database) -> APIRouter:
    router = APIRouter(prefix="/api/v1", tags=["foundation"])

    # ----- auth -----
    @router.post("/auth/register", status_code=201, response_model=AuthOut)
    def register(payload: RegisterRequest):
        with db.session() as session:
            user = User(email=payload.email, name=payload.name.strip(),
                        password_hash=hash_password(payload.password))
            session.add(user)
            try:
                session.flush()
                token, expires = issue_session(session, user.id)
                session.commit()
            except IntegrityError:
                session.rollback()
                raise HTTPException(409, "An account with this email already exists.")
            return {"token": token, "expires_at": expires, "user": _user_out(user)}

    @router.post("/auth/login", response_model=AuthOut)
    def login(payload: LoginRequest):
        with db.session() as session:
            user = session.scalar(select(User).where(User.email == payload.email))
            if user is None or not verify_password(payload.password, user.password_hash):
                raise HTTPException(401, "Invalid email or password.")
            token, expires = issue_session(session, user.id)
            session.commit()
            return {"token": token, "expires_at": expires, "user": _user_out(user)}

    @router.post("/auth/logout")
    def logout(authorization: str | None = Header(default=None)):
        with db.session() as session:
            user = current_user(session, authorization)
            session.query(AuthSession).filter(
                AuthSession.token_hash == token_hash(bearer_token(authorization)),
                AuthSession.user_id == user.id).delete()
            session.commit()
        return {"status": "logged_out"}

    @router.get("/auth/me")
    def me(authorization: str | None = Header(default=None)):
        with db.session() as session:
            return {"user": _user_out(current_user(session, authorization))}

    # ----- venues -----
    @router.post("/venues", status_code=201)
    def create_venue(payload: VenueCreate, authorization: str | None = Header(default=None)):
        with db.session() as session:
            venue = services.create_venue(session, current_user(session, authorization), payload)
            session.commit()
            return _row(venue, VENUE_FIELDS)

    @router.get("/venues")
    def list_venues(authorization: str | None = Header(default=None)):
        with db.session() as session:
            user = current_user(session, authorization)
            rows = session.scalars(select(Venue).where(Venue.owner_id == user.id)
                                   .order_by(Venue.created_at)).all()
            return {"venues": [_row(r, VENUE_FIELDS) for r in rows]}

    @router.get("/venues/{venue_id}")
    def get_venue(venue_id: str, authorization: str | None = Header(default=None)):
        with db.session() as session:
            user = current_user(session, authorization)
            return _row(services.owned(session, Venue, venue_id, user.id, "Venue"), VENUE_FIELDS)

    # ----- layouts -----
    @router.post("/layouts", status_code=201)
    def create_layout(payload: LayoutCreate, authorization: str | None = Header(default=None)):
        with db.session() as session:
            layout = services.create_layout(session, current_user(session, authorization), payload)
            session.commit()
            return _row(layout, LAYOUT_FIELDS)

    @router.get("/layouts")
    def list_layouts(authorization: str | None = Header(default=None)):
        with db.session() as session:
            user = current_user(session, authorization)
            rows = session.scalars(select(SeatingLayout).where(SeatingLayout.owner_id == user.id)
                                   .order_by(SeatingLayout.created_at)).all()
            return {"layouts": [_row(r, LAYOUT_FIELDS) for r in rows]}

    @router.get("/layouts/{layout_id}")
    def get_layout(layout_id: str, authorization: str | None = Header(default=None)):
        with db.session() as session:
            user = current_user(session, authorization)
            layout = services.owned(session, SeatingLayout, layout_id, user.id, "Layout")
            data = _row(layout, LAYOUT_FIELDS)
            data["versions"] = [
                {"id": v.id, "layout_id": v.layout_id, "version": v.version,
                 "source_job_id": v.source_job_id, "seat_count": v.seat_count,
                 "created_at": v.created_at.isoformat()} for v in layout.versions]
            return data

    @router.post("/layouts/{layout_id}/versions", status_code=201)
    def create_version(layout_id: str, payload: LayoutVersionCreate,
                       authorization: str | None = Header(default=None)):
        with db.session() as session:
            version = services.create_layout_version(
                session, current_user(session, authorization), layout_id, payload)
            session.commit()
            return _version_out(version)

    @router.get("/layouts/{layout_id}/versions")
    def list_versions(layout_id: str, authorization: str | None = Header(default=None)):
        with db.session() as session:
            user = current_user(session, authorization)
            services.owned(session, SeatingLayout, layout_id, user.id, "Layout")
            rows = session.scalars(select(LayoutVersion).where(LayoutVersion.layout_id == layout_id)
                                   .order_by(LayoutVersion.version)).all()
            return {"versions": [_version_out(r) for r in rows]}

    @router.get("/layout-versions/{version_id}")
    def get_version(version_id: str, authorization: str | None = Header(default=None)):
        with db.session() as session:
            user = current_user(session, authorization)
            return _version_out(services.owned(session, LayoutVersion, version_id, user.id, "Layout version"))

    # ----- events -----
    @router.post("/events", status_code=201)
    def create_event(payload: EventCreate, authorization: str | None = Header(default=None)):
        with db.session() as session:
            try:
                event = services.create_event(session, current_user(session, authorization), payload)
                session.commit()
            except IntegrityError:
                session.rollback()
                raise HTTPException(409, "An event with this slug already exists.")
            return _row(event, EVENT_FIELDS)

    @router.get("/events")
    def list_events(authorization: str | None = Header(default=None)):
        with db.session() as session:
            user = current_user(session, authorization)
            rows = session.scalars(select(Event).where(Event.owner_id == user.id)
                                   .order_by(Event.created_at)).all()
            return {"events": [_row(r, EVENT_FIELDS) for r in rows]}

    @router.get("/events/{event_id}")
    def get_event(event_id: str, authorization: str | None = Header(default=None)):
        with db.session() as session:
            user = current_user(session, authorization)
            return _row(services.owned(session, Event, event_id, user.id, "Event"), EVENT_FIELDS)

    @router.patch("/events/{event_id}")
    def patch_event(event_id: str, payload: EventPatch,
                    authorization: str | None = Header(default=None)):
        with db.session() as session:
            try:
                event = services.patch_event(session, current_user(session, authorization), event_id, payload)
                session.commit()
            except IntegrityError:
                session.rollback()
                raise HTTPException(409, "An event with this slug already exists.")
            return _row(event, EVENT_FIELDS)

    # ----- landing -----
    @router.get("/events/{event_id}/landing-page")
    def get_landing(event_id: str, authorization: str | None = Header(default=None)):
        with db.session() as session:
            user = current_user(session, authorization)
            services.owned(session, Event, event_id, user.id, "Event")
            return _landing_out(session.get(LandingPage, event_id), event_id)

    @router.put("/events/{event_id}/landing-page")
    def put_landing(event_id: str, payload: LandingPut,
                    authorization: str | None = Header(default=None)):
        with db.session() as session:
            page = services.save_landing_draft(
                session, current_user(session, authorization), event_id, payload.config, db.data_dir)
            session.commit()
            return _landing_out(page, event_id)

    @router.post("/events/{event_id}/landing-page/publish")
    def publish(event_id: str, authorization: str | None = Header(default=None)):
        with db.session() as session:
            event, page = services.publish_landing(session, current_user(session, authorization), event_id)
            session.commit()
            result = _landing_out(page, event_id)
            result.update({"status": "published", "slug": event.slug,
                           "public_url": f"/api/v1/public/events/{event.slug}"})
            return result

    # ----- public -----
    @router.get("/public/events/{slug}", response_model=PublicEventOut)
    def public_event(slug: str):
        with db.session() as session:
            event = session.scalar(select(Event).where(Event.slug == slug, Event.status == "published"))
            if event is None:
                raise HTTPException(404, "Published event not found.")
            page = session.get(LandingPage, event.id)
            venue = session.get(Venue, event.venue_id) if event.venue_id else None
            return {
                "id": event.id, "title": event.title, "slug": event.slug,
                "description": event.description, "starts_at": event.starts_at,
                "registration_mode": event.registration_mode, "status": event.status,
                "layout_version_id": event.layout_version_id,
                "venue": ({"id": venue.id, "name": venue.name, "city": venue.city,
                           "address": venue.address} if venue else None),
                "landing_page": (page.published_config or {}) if page else {},
                "published_at": page.published_at.isoformat() if page and page.published_at else None,
            }

    @router.get("/public/assets/{asset_id}")
    def public_asset(asset_id: str):
        with db.session() as session:
            asset = session.get(Asset, asset_id)
            if asset is None or not Path(asset.storage_path).is_file():
                raise HTTPException(404, "Asset not found.")
            return FileResponse(asset.storage_path, media_type=asset.content_type, filename=asset.filename)


    # ----- ticket categories / inventory / registration -----
    def _category_out(c: TicketCategory) -> dict[str, Any]:
        return _row(c, ("id", "event_id", "name", "audience", "tier", "price",
                        "quantity_limit", "status", "created_at", "updated_at"))

    @router.post("/events/{event_id}/ticket-categories", status_code=201)
    def create_category(event_id: str, payload: TicketCategoryCreate,
                        authorization: str | None = Header(default=None)):
        with db.session() as session:
            category = services.create_ticket_category(
                session, current_user(session, authorization), event_id, payload)
            session.commit()
            return _category_out(category)

    @router.get("/events/{event_id}/ticket-categories")
    def list_categories(event_id: str, authorization: str | None = Header(default=None)):
        with db.session() as session:
            user = current_user(session, authorization)
            services.owned(session, Event, event_id, user.id, "Event")
            rows = session.scalars(select(TicketCategory).where(
                TicketCategory.event_id == event_id).order_by(TicketCategory.created_at)).all()
            return {"ticket_categories": [_category_out(r) for r in rows]}

    @router.post("/events/{event_id}/inventory/generate")
    def generate_inventory(event_id: str, authorization: str | None = Header(default=None)):
        with db.session() as session:
            result = services.generate_inventory(session, current_user(session, authorization), event_id)
            session.commit()
            return result

    @router.get("/events/{event_id}/registrations")
    def list_registrations(event_id: str, authorization: str | None = Header(default=None)):
        with db.session() as session:
            user = current_user(session, authorization)
            services.owned(session, Event, event_id, user.id, "Event")
            rows = session.scalars(select(Registration).where(
                Registration.event_id == event_id).order_by(Registration.created_at)).all()
            return {"registrations": [
                {"reference": r.reference, "status": r.status, "total_amount": r.total_amount,
                 "customer_name": r.customer_name, "customer_phone": r.customer_phone,
                 "customer_email": r.customer_email, "created_at": r.created_at.isoformat()}
                for r in rows]}

    @router.get("/public/events/{slug}/ticket-categories")
    def public_categories(slug: str):
        with db.session() as session:
            event = services.public_event_or_404(session, slug)
            rows = session.scalars(select(TicketCategory).where(
                TicketCategory.event_id == event.id, TicketCategory.status == "open")
                .order_by(TicketCategory.created_at)).all()
            result = []
            for c in rows:
                available = session.query(EventSeat).filter(
                    EventSeat.event_id == event.id, EventSeat.status == "available",
                    *([EventSeat.tier == c.tier] if c.tier else [])).count()
                result.append({**_category_out(c), "available_seats": available})
            return {"ticket_categories": result}

    @router.get("/public/events/{slug}/seat-map")
    def public_seat_map(slug: str):
        with db.session() as session:
            event = services.public_event_or_404(session, slug)
            if not event.layout_version_id:
                raise HTTPException(422, "This event has no approved seating layout.")
            version = session.get(LayoutVersion, event.layout_version_id)
            inventory = {s.seat_key: s for s in session.scalars(select(EventSeat).where(
                EventSeat.event_id == event.id)).all()}
            seats = []
            for seat in (version.geometry or {}).get("seats", []):
                inv = inventory.get(str(seat.get("seat_id")))
                seats.append({**seat, "seat_key": str(seat.get("seat_id")),
                              "status": inv.status if inv else "unavailable",
                              "tier": inv.tier if inv else seat.get("tier"),
                              "price": inv.price if inv else seat.get("price")})
            return {"event": {"title": event.title, "slug": event.slug},
                    "layout_version_id": version.id,
                    "coordinate_space": version.coordinate_space,
                    "layout_geometry": (version.geometry or {}).get("layout_geometry"),
                    "background": (version.geometry or {}).get("background"),
                    "seats": seats}

    @router.post("/public/events/{slug}/registrations", status_code=201)
    def public_register(slug: str, payload: PublicRegistrationCreate):
        with db.session() as session:
            try:
                result = services.register_customer(session, slug, payload)
                session.commit()
            except IntegrityError:
                session.rollback()
                raise HTTPException(409, "One or more selected seats were just booked. Please choose again.")
            return result

    return router
