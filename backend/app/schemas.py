"""Request/response schemas. Public schemas expose public fields only."""
from __future__ import annotations

import re
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug[:80].strip("-") or "event"


class RegisterRequest(BaseModel):
    email: str = Field(max_length=254)
    password: str = Field(min_length=8, max_length=500)
    name: str = Field(default="", max_length=200)

    @field_validator("email")
    @classmethod
    def _email(cls, v: str) -> str:
        v = v.strip().lower()
        if not EMAIL_RE.match(v):
            raise ValueError("A valid email is required.")
        return v


class LoginRequest(BaseModel):
    email: str = Field(max_length=254)
    password: str = Field(min_length=1, max_length=500)

    @field_validator("email")
    @classmethod
    def _email(cls, v: str) -> str:
        return v.strip().lower()


class UserOut(BaseModel):
    id: str
    email: str
    name: str
    created_at: Any


class AuthOut(BaseModel):
    token: str
    expires_at: str
    user: UserOut


class VenueCreate(BaseModel):
    name: str = Field(min_length=1, max_length=300)
    city: str = Field(default="", max_length=200)
    address: str = Field(default="", max_length=1000)


class LayoutCreate(BaseModel):
    name: str = Field(min_length=1, max_length=300)
    venue_id: str | None = None
    source_job_id: str | None = Field(default=None, max_length=200)


class LayoutVersionCreate(BaseModel):
    geometry: dict[str, Any]
    coordinate_space: dict[str, Any] | None = None
    source_job_id: str | None = Field(default=None, max_length=200)


class EventCreate(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    slug: str | None = Field(default=None, max_length=100)
    description: str = Field(default="", max_length=10000)
    starts_at: str | None = Field(default=None, max_length=100)
    registration_mode: Literal["general", "reserved", "both"] = "reserved"
    venue_id: str | None = None
    layout_version_id: str | None = None

    @field_validator("slug")
    @classmethod
    def _slug(cls, v: str | None) -> str | None:
        if v is not None and not SLUG_RE.match(v):
            raise ValueError("slug must be lowercase letters, numbers and single hyphens.")
        return v


class EventPatch(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=300)
    slug: str | None = Field(default=None, max_length=100)
    description: str | None = Field(default=None, max_length=10000)
    starts_at: str | None = Field(default=None, max_length=100)
    registration_mode: Literal["general", "reserved", "both"] | None = None
    venue_id: str | None = None
    layout_version_id: str | None = None

    @field_validator("slug")
    @classmethod
    def _slug(cls, v: str | None) -> str | None:
        if v is not None and not SLUG_RE.match(v):
            raise ValueError("slug must be lowercase letters, numbers and single hyphens.")
        return v


class LandingPut(BaseModel):
    config: dict[str, Any]


class PublicVenue(BaseModel):
    id: str
    name: str
    city: str
    address: str


class PublicEventOut(BaseModel):
    id: str
    title: str
    slug: str
    description: str
    starts_at: str | None
    registration_mode: str
    status: str
    layout_version_id: str | None
    venue: PublicVenue | None
    landing_page: dict[str, Any]
    published_at: Any


class TicketCategoryCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    audience: str = Field(default="", max_length=300)
    tier: str = Field(default="", max_length=100)
    price: int = Field(default=0, ge=0)
    quantity_limit: int = Field(default=0, ge=0)
    status: Literal["open", "closed"] = "open"


class PublicRegistrationCreate(BaseModel):
    ticket_category_id: str
    seat_keys: list[str] = Field(min_length=1, max_length=20)
    customer_name: str = Field(min_length=2, max_length=200)
    customer_phone: str = Field(min_length=7, max_length=40)
    customer_email: str = Field(max_length=254)

    @field_validator("customer_email")
    @classmethod
    def _email(cls, v: str) -> str:
        v = v.strip().lower()
        if not EMAIL_RE.match(v):
            raise ValueError("A valid email is required.")
        return v

    @field_validator("seat_keys")
    @classmethod
    def _seats(cls, v: list[str]) -> list[str]:
        if len(set(v)) != len(v):
            raise ValueError("Duplicate seats in request.")
        return v
