"""Service layer: tenant-scoped queries and business rules.

Every organiser query filters by owner_id. Frontend flags are never trusted:
event/layout/venue relationships are re-checked here against the database.
"""
from __future__ import annotations

import base64
import hashlib
import json
import re
from pathlib import Path
from typing import Any

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .models import Asset, Event, LandingPage, LayoutVersion, SeatingLayout, User, Venue, utc_now
from .schemas import slugify

MAX_PICTURE_BYTES = 1_500_000
MAX_PICTURES = 3
IMAGE_TYPES = {
    b"\x89PNG\r\n\x1a\n": ("image/png", ".png"),
    b"\xff\xd8\xff": ("image/jpeg", ".jpg"),
}
DATA_URL_RE = re.compile(r"^data:(image/(?:png|jpeg|webp));base64,(.+)$", re.S)


def owned(db: Session, model, row_id: str, owner_id: str, label: str):
    row = db.scalar(select(model).where(model.id == row_id, model.owner_id == owner_id))
    if row is None:
        raise HTTPException(404, f"{label} not found.")
    return row


def create_venue(db: Session, user: User, data) -> Venue:
    venue = Venue(owner_id=user.id, name=data.name.strip(), city=data.city.strip(), address=data.address.strip())
    db.add(venue)
    db.flush()
    return venue


def create_layout(db: Session, user: User, data) -> SeatingLayout:
    if data.venue_id:
        owned(db, Venue, data.venue_id, user.id, "Venue")
    layout = SeatingLayout(owner_id=user.id, venue_id=data.venue_id,
                           name=data.name.strip(), source_job_id=data.source_job_id)
    db.add(layout)
    db.flush()
    return layout


def create_layout_version(db: Session, user: User, layout_id: str, data) -> LayoutVersion:
    layout = owned(db, SeatingLayout, layout_id, user.id, "Layout")
    geometry = data.geometry
    seats = geometry.get("seats") if isinstance(geometry, dict) else None
    if not isinstance(seats, list) or not seats:
        raise HTTPException(422, "Confirmed layout must contain at least one seat.")
    if len(seats) > 100_000:
        raise HTTPException(422, "Layout has too many seats.")
    for seat in seats:
        if not isinstance(seat, dict) or not seat.get("seat_id"):
            raise HTTPException(422, "Every seat must be an object with seat_id; geometry is preserved as confirmed.")
    coordinate_space = data.coordinate_space or geometry.get("coordinate_space") or {}
    next_version = (db.scalar(select(func.max(LayoutVersion.version)).where(
        LayoutVersion.layout_id == layout.id)) or 0) + 1
    version = LayoutVersion(
        layout_id=layout.id, owner_id=user.id, version=next_version,
        geometry=geometry, coordinate_space=coordinate_space,
        source_job_id=data.source_job_id or geometry.get("source_job_id"),
        seat_count=len(seats),
    )
    db.add(version)
    db.flush()
    return version


def validate_event_refs(db: Session, user: User, venue_id: str | None,
                        layout_version_id: str | None) -> None:
    """Event must reference this organiser's venue and a confirmed layout
    version belonging to this organiser and (when set) the same venue."""
    if venue_id:
        owned(db, Venue, venue_id, user.id, "Venue")
    if layout_version_id:
        version = owned(db, LayoutVersion, layout_version_id, user.id, "Layout version")
        layout = owned(db, SeatingLayout, version.layout_id, user.id, "Layout")
        if venue_id and layout.venue_id and layout.venue_id != venue_id:
            raise HTTPException(422, "Layout version belongs to a different venue than the event.")


def create_event(db: Session, user: User, data) -> Event:
    validate_event_refs(db, user, data.venue_id, data.layout_version_id)
    event = Event(
        owner_id=user.id, venue_id=data.venue_id, layout_version_id=data.layout_version_id,
        title=data.title.strip(), slug=data.slug or slugify(data.title),
        description=data.description, starts_at=data.starts_at,
        registration_mode=data.registration_mode, status="draft",
    )
    db.add(event)
    db.flush()
    db.add(LandingPage(owner_id=user.id, event_id=event.id, draft_config={}))
    db.flush()
    return event


def patch_event(db: Session, user: User, event_id: str, data) -> Event:
    event = owned(db, Event, event_id, user.id, "Event")
    updates = data.model_dump(exclude_unset=True)
    if not updates:
        raise HTTPException(422, "No supported fields to update.")
    validate_event_refs(
        db, user,
        updates.get("venue_id", event.venue_id),
        updates.get("layout_version_id", event.layout_version_id),
    )
    for field, value in updates.items():
        setattr(event, field, value.strip() if isinstance(value, str) and field == "title" else value)
    db.flush()
    return event


def _decode_picture(value: str) -> tuple[bytes, str, str]:
    match = DATA_URL_RE.match(value.strip())
    if not match:
        raise HTTPException(422, "Landing pictures must be PNG, JPG or WebP images.")
    try:
        raw = base64.b64decode(match.group(2), validate=True)
    except Exception:
        raise HTTPException(422, "Landing picture data is invalid.")
    if len(raw) > MAX_PICTURE_BYTES:
        raise HTTPException(413, "Each landing picture must be under 1.5 MB.")
    for magic, (content_type, ext) in IMAGE_TYPES.items():
        if raw.startswith(magic):
            return raw, content_type, ext
    if raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
        return raw, "image/webp", ".webp"
    raise HTTPException(422, "Landing picture content does not match a supported image type.")


def store_landing_pictures(db: Session, user: User, event: Event,
                           config: dict[str, Any], data_dir: Path) -> dict[str, Any]:
    """Move base64 pictures out of the DB into bounded asset files."""
    pictures = config.get("pictures")
    if pictures is None:
        return config
    if not isinstance(pictures, list) or len(pictures) > MAX_PICTURES:
        raise HTTPException(422, f"At most {MAX_PICTURES} landing pictures are allowed.")
    stored: list[Any] = []
    for picture in pictures:
        if isinstance(picture, dict) and picture.get("asset_id"):
            asset = owned(db, Asset, str(picture["asset_id"]), user.id, "Asset")
            stored.append({"asset_id": asset.id, "url": f"/api/v1/public/assets/{asset.id}"})
            continue
        if isinstance(picture, str) and picture.startswith("/api/v1/public/assets/"):
            stored.append(picture)
            continue
        if not isinstance(picture, str):
            raise HTTPException(422, "Landing pictures must be image data or asset references.")
        raw, content_type, ext = _decode_picture(picture)
        digest = hashlib.sha256(raw).hexdigest()
        existing = db.scalar(select(Asset).where(
            Asset.owner_id == user.id, Asset.event_id == event.id, Asset.sha256 == digest))
        if existing is None:
            asset = Asset(owner_id=user.id, event_id=event.id, filename=f"picture{ext}",
                          content_type=content_type, size_bytes=len(raw), sha256=digest,
                          storage_path="")
            db.add(asset)
            db.flush()
            folder = Path(data_dir) / "assets" / user.id / event.id
            folder.mkdir(parents=True, exist_ok=True)
            path = folder / f"{asset.id}{ext}"
            path.write_bytes(raw)
            asset.storage_path = str(path)
            db.flush()
            existing = asset
        stored.append({"asset_id": existing.id, "url": f"/api/v1/public/assets/{existing.id}"})
    config = dict(config)
    config["pictures"] = stored
    return config


def save_landing_draft(db: Session, user: User, event_id: str,
                       config: dict[str, Any], data_dir: Path) -> LandingPage:
    event = owned(db, Event, event_id, user.id, "Event")
    if len(json.dumps(config).encode()) > 6 * 1024 * 1024:
        raise HTTPException(413, "Landing page config is too large; reduce picture sizes.")
    config = store_landing_pictures(db, user, event, config, data_dir)
    page = db.get(LandingPage, event.id)
    if page is None:
        page = LandingPage(owner_id=user.id, event_id=event.id, draft_config=config)
        db.add(page)
    else:
        if page.owner_id != user.id:
            raise HTTPException(404, "Event not found.")
        page.draft_config = config
    db.flush()
    return page


def publish_landing(db: Session, user: User, event_id: str) -> tuple[Event, LandingPage]:
    event = owned(db, Event, event_id, user.id, "Event")
    page = db.get(LandingPage, event.id)
    if page is None or page.owner_id != user.id:
        raise HTTPException(422, "Save a landing page draft before publishing.")
    page.published_config = json.loads(json.dumps(page.draft_config or {}))
    page.published_at = utc_now()
    event.status = "published"
    db.flush()
    return event, page


# ----- ticket categories / single-event inventory / registration -----
import secrets as _secrets
from sqlalchemy import update as _update
from .models import EventSeat, Registration, RegistrationSeat, TicketCategory


def create_ticket_category(db: Session, user: User, event_id: str, data) -> TicketCategory:
    event = owned(db, Event, event_id, user.id, "Event")
    category = TicketCategory(owner_id=user.id, event_id=event.id, name=data.name.strip(),
                              audience=data.audience.strip(), tier=data.tier.strip(),
                              price=data.price, quantity_limit=data.quantity_limit, status=data.status)
    db.add(category)
    db.flush()
    return category


def generate_inventory(db: Session, user: User, event_id: str) -> dict[str, Any]:
    """Create/refresh EventSeat rows from the event's approved layout version.
    Booked seats are never reset; new seats are added as available."""
    event = owned(db, Event, event_id, user.id, "Event")
    if not event.layout_version_id:
        raise HTTPException(422, "Event has no confirmed layout version.")
    version = owned(db, LayoutVersion, event.layout_version_id, user.id, "Layout version")
    validate_event_refs(db, user, event.venue_id, event.layout_version_id)
    seats = (version.geometry or {}).get("seats") or []
    if not seats:
        raise HTTPException(422, "Approved layout version has no seats.")
    existing = {s.seat_key: s for s in db.scalars(
        select(EventSeat).where(EventSeat.event_id == event.id)).all()}
    created = updated = 0
    for seat in seats:
        key = str(seat.get("seat_id"))
        tier = str(seat.get("tier") or "")
        try:
            price = int(seat.get("price") or 0)
        except (TypeError, ValueError):
            price = 0
        row = existing.get(key)
        if row is None:
            db.add(EventSeat(owner_id=user.id, event_id=event.id, layout_version_id=version.id,
                             seat_key=key, tier=tier, price=price,
                             status="blocked" if seat.get("status") in {"blocked", "occupied"} else "available"))
            created += 1
        elif row.status == "available":
            row.tier, row.price, row.layout_version_id = tier, price, version.id
            updated += 1
    db.flush()
    total = db.scalar(select(func.count()).select_from(EventSeat).where(EventSeat.event_id == event.id))
    available = db.scalar(select(func.count()).select_from(EventSeat).where(
        EventSeat.event_id == event.id, EventSeat.status == "available"))
    return {"event_id": event.id, "layout_version_id": version.id, "created": created,
            "updated": updated, "total_seats": total, "available_seats": available}


def public_event_or_404(db: Session, slug: str) -> Event:
    event = db.scalar(select(Event).where(Event.slug == slug, Event.status == "published"))
    if event is None:
        raise HTTPException(404, "Published event not found.")
    return event


def register_customer(db: Session, slug: str, data) -> dict[str, Any]:
    """Confirm seats in one transaction. Conditional seat updates plus the
    unique registration_seats.event_seat_id constraint prevent duplicates."""
    event = public_event_or_404(db, slug)
    category = db.scalar(select(TicketCategory).where(
        TicketCategory.id == data.ticket_category_id, TicketCategory.event_id == event.id))
    if category is None:
        raise HTTPException(404, "Ticket category not found for this event.")
    if category.status != "open":
        raise HTTPException(422, "This ticket category is closed.")
    if category.quantity_limit and len(data.seat_keys) > category.quantity_limit:
        raise HTTPException(422, f"Maximum {category.quantity_limit} seat(s) for this ticket category.")
    seats = db.scalars(select(EventSeat).where(
        EventSeat.event_id == event.id, EventSeat.seat_key.in_(data.seat_keys))).all()
    by_key = {s.seat_key: s for s in seats}
    missing = [k for k in data.seat_keys if k not in by_key]
    if missing:
        raise HTTPException(422, f"Unknown seat(s): {', '.join(missing)}")
    for seat in seats:
        if category.tier and seat.tier != category.tier:
            raise HTTPException(422, f"Seat {seat.seat_key} is {seat.tier or 'unassigned'}, not {category.tier}.")
        if seat.status != "available":
            raise HTTPException(409, f"Seat {seat.seat_key} is already booked or unavailable.")
    # Atomically claim seats; rowcount must match or someone else won.
    claimed = 0
    for seat in seats:
        result = db.execute(_update(EventSeat).where(
            EventSeat.id == seat.id, EventSeat.status == "available"
        ).values(status="booked"))
        claimed += result.rowcount or 0
    if claimed != len(seats):
        db.rollback()
        raise HTTPException(409, "One or more selected seats were just booked. Please choose again.")
    total = sum(category.price or seat.price for seat in seats)
    registration = Registration(
        owner_id=event.owner_id, event_id=event.id, ticket_category_id=category.id,
        reference="CE-" + _secrets.token_hex(4).upper(),
        customer_name=data.customer_name.strip(), customer_phone=data.customer_phone.strip(),
        customer_email=data.customer_email, total_amount=total, status="confirmed")
    db.add(registration)
    db.flush()
    for seat in seats:
        db.add(RegistrationSeat(registration_id=registration.id, event_seat_id=seat.id,
                                seat_key=seat.seat_key, price=category.price or seat.price))
    db.flush()
    return {
        "reference": registration.reference, "status": registration.status,
        "event": {"title": event.title, "slug": event.slug},
        "ticket_category": {"id": category.id, "name": category.name, "tier": category.tier,
                            "price": category.price},
        "seats": [{"seat_key": s.seat_key, "tier": s.tier, "price": category.price or s.price}
                  for s in seats],
        "total_amount": total,
        "customer": {"name": registration.customer_name, "phone": registration.customer_phone,
                     "email": registration.customer_email},
    }
