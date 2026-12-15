"""ORM models for the Phase 1 backend foundation.

Tenant isolation: every organiser-owned row carries owner_id and services
always filter by it. Layout versions are immutable (ORM guard + no
update/delete API). Sessions/inventory/holds/bookings/QR/payment/customer
accounts are intentionally not modelled in this phase.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import JSON, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint, event
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


def new_id() -> str:
    return str(uuid.uuid4())


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    email: Mapped[str] = mapped_column(String(254), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(200), default="")
    password_hash: Mapped[str] = mapped_column(String(300))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class AuthSession(Base):
    __tablename__ = "auth_sessions"
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class Venue(Base):
    __tablename__ = "venues"
    __table_args__ = (Index("ix_venues_owner", "owner_id"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(300))
    city: Mapped[str] = mapped_column(String(200), default="")
    address: Mapped[str] = mapped_column(String(1000), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)


class SeatingLayout(Base):
    __tablename__ = "seating_layouts"
    __table_args__ = (Index("ix_layouts_owner", "owner_id"), Index("ix_layouts_venue", "venue_id"))
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    venue_id: Mapped[str | None] = mapped_column(ForeignKey("venues.id", ondelete="SET NULL"), nullable=True)
    name: Mapped[str] = mapped_column(String(300))
    source_job_id: Mapped[str | None] = mapped_column(String(200), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)
    versions: Mapped[list["LayoutVersion"]] = relationship(back_populates="layout", order_by="LayoutVersion.version")


class LayoutVersion(Base):
    __tablename__ = "layout_versions"
    __table_args__ = (
        UniqueConstraint("layout_id", "version", name="uq_layout_version"),
        Index("ix_layout_versions_owner", "owner_id"),
    )
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    layout_id: Mapped[str] = mapped_column(ForeignKey("seating_layouts.id", ondelete="CASCADE"), index=True)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    version: Mapped[int] = mapped_column(Integer)
    geometry: Mapped[dict] = mapped_column(JSON)
    coordinate_space: Mapped[dict] = mapped_column(JSON, default=dict)
    source_job_id: Mapped[str | None] = mapped_column(String(200), nullable=True)
    seat_count: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    layout: Mapped[SeatingLayout] = relationship(back_populates="versions")


@event.listens_for(LayoutVersion, "before_update")
def _layout_version_no_update(mapper, connection, target):  # noqa: ANN001
    raise ValueError("Confirmed layout versions are immutable; create a new version.")


@event.listens_for(LayoutVersion, "before_delete")
def _layout_version_no_delete(mapper, connection, target):  # noqa: ANN001
    raise ValueError("Confirmed layout versions are immutable and cannot be deleted.")


class Event(Base):
    __tablename__ = "events"
    __table_args__ = (Index("ix_events_owner", "owner_id"), Index("ix_events_status", "status"))
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    venue_id: Mapped[str | None] = mapped_column(ForeignKey("venues.id", ondelete="SET NULL"), nullable=True)
    layout_version_id: Mapped[str | None] = mapped_column(
        ForeignKey("layout_versions.id", ondelete="SET NULL"), nullable=True)
    title: Mapped[str] = mapped_column(String(300))
    slug: Mapped[str] = mapped_column(String(100), unique=True, index=True)
    description: Mapped[str] = mapped_column(Text, default="")
    starts_at: Mapped[str | None] = mapped_column(String(100), nullable=True)
    registration_mode: Mapped[str] = mapped_column(String(30), default="reserved")
    status: Mapped[str] = mapped_column(String(30), default="draft")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)
    landing_page: Mapped["LandingPage | None"] = relationship(back_populates="event", uselist=False)


class LandingPage(Base):
    __tablename__ = "landing_pages"
    event_id: Mapped[str] = mapped_column(ForeignKey("events.id", ondelete="CASCADE"), primary_key=True)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    draft_config: Mapped[dict] = mapped_column(JSON, default=dict)
    published_config: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)
    event: Mapped[Event] = relationship(back_populates="landing_page")


class Asset(Base):
    """Landing picture stored as a file under data_dir/assets, not base64 in DB."""
    __tablename__ = "assets"
    __table_args__ = (Index("ix_assets_owner", "owner_id"), Index("ix_assets_event", "event_id"))
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    event_id: Mapped[str | None] = mapped_column(ForeignKey("events.id", ondelete="CASCADE"), nullable=True)
    filename: Mapped[str] = mapped_column(String(300))
    content_type: Mapped[str] = mapped_column(String(100))
    size_bytes: Mapped[int] = mapped_column(Integer)
    sha256: Mapped[str] = mapped_column(String(64), index=True)
    storage_path: Mapped[str] = mapped_column(String(1000))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class TicketCategory(Base):
    __tablename__ = "ticket_categories"
    __table_args__ = (Index("ix_ticket_categories_event", "event_id"),
                      Index("ix_ticket_categories_owner", "owner_id"))
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    event_id: Mapped[str] = mapped_column(ForeignKey("events.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(200))
    audience: Mapped[str] = mapped_column(String(300), default="")
    tier: Mapped[str] = mapped_column(String(100), default="")
    price: Mapped[int] = mapped_column(Integer, default=0)
    quantity_limit: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(30), default="open")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)


class EventSeat(Base):
    """Single-event seat inventory generated from an approved layout version."""
    __tablename__ = "event_seats"
    __table_args__ = (
        UniqueConstraint("event_id", "seat_key", name="uq_event_seat"),
        Index("ix_event_seats_event_status", "event_id", "status"),
        Index("ix_event_seats_owner", "owner_id"),
    )
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    event_id: Mapped[str] = mapped_column(ForeignKey("events.id", ondelete="CASCADE"))
    layout_version_id: Mapped[str] = mapped_column(ForeignKey("layout_versions.id", ondelete="RESTRICT"))
    seat_key: Mapped[str] = mapped_column(String(200))
    tier: Mapped[str] = mapped_column(String(100), default="")
    price: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(30), default="available")  # available|booked|blocked
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)


class Registration(Base):
    __tablename__ = "registrations"
    __table_args__ = (Index("ix_registrations_event", "event_id"),
                      Index("ix_registrations_owner", "owner_id"))
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    event_id: Mapped[str] = mapped_column(ForeignKey("events.id", ondelete="CASCADE"))
    ticket_category_id: Mapped[str] = mapped_column(ForeignKey("ticket_categories.id", ondelete="RESTRICT"))
    reference: Mapped[str] = mapped_column(String(40), unique=True, index=True)
    customer_name: Mapped[str] = mapped_column(String(200))
    customer_phone: Mapped[str] = mapped_column(String(40))
    customer_email: Mapped[str] = mapped_column(String(254))
    total_amount: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(30), default="confirmed")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class RegistrationSeat(Base):
    __tablename__ = "registration_seats"
    __table_args__ = (
        UniqueConstraint("event_seat_id", name="uq_registration_event_seat"),
        Index("ix_registration_seats_registration", "registration_id"),
    )
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    registration_id: Mapped[str] = mapped_column(ForeignKey("registrations.id", ondelete="CASCADE"))
    event_seat_id: Mapped[str] = mapped_column(ForeignKey("event_seats.id", ondelete="RESTRICT"))
    seat_key: Mapped[str] = mapped_column(String(200))
    price: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
