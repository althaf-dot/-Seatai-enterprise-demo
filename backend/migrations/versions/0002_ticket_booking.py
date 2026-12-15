"""Ticket categories, single-event seat inventory, registrations.

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-15
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    existing = set(sa.inspect(bind).get_table_names())
    if "ticket_categories" not in existing:
        op.create_table(
            "ticket_categories",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("owner_id", sa.String(36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("event_id", sa.String(36), sa.ForeignKey("events.id", ondelete="CASCADE"), nullable=False),
            sa.Column("name", sa.String(200), nullable=False),
            sa.Column("audience", sa.String(300), nullable=False, server_default=""),
            sa.Column("tier", sa.String(100), nullable=False, server_default=""),
            sa.Column("price", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("quantity_limit", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("status", sa.String(30), nullable=False, server_default="open"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_ticket_categories_event", "ticket_categories", ["event_id"])
        op.create_index("ix_ticket_categories_owner", "ticket_categories", ["owner_id"])
    if "event_seats" not in existing:
        op.create_table(
            "event_seats",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("owner_id", sa.String(36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("event_id", sa.String(36), sa.ForeignKey("events.id", ondelete="CASCADE"), nullable=False),
            sa.Column("layout_version_id", sa.String(36),
                      sa.ForeignKey("layout_versions.id", ondelete="RESTRICT"), nullable=False),
            sa.Column("seat_key", sa.String(200), nullable=False),
            sa.Column("tier", sa.String(100), nullable=False, server_default=""),
            sa.Column("price", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("status", sa.String(30), nullable=False, server_default="available"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint("event_id", "seat_key", name="uq_event_seat"),
        )
        op.create_index("ix_event_seats_event_status", "event_seats", ["event_id", "status"])
        op.create_index("ix_event_seats_owner", "event_seats", ["owner_id"])
    if "registrations" not in existing:
        op.create_table(
            "registrations",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("owner_id", sa.String(36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("event_id", sa.String(36), sa.ForeignKey("events.id", ondelete="CASCADE"), nullable=False),
            sa.Column("ticket_category_id", sa.String(36),
                      sa.ForeignKey("ticket_categories.id", ondelete="RESTRICT"), nullable=False),
            sa.Column("reference", sa.String(40), nullable=False, unique=True),
            sa.Column("customer_name", sa.String(200), nullable=False),
            sa.Column("customer_phone", sa.String(40), nullable=False),
            sa.Column("customer_email", sa.String(254), nullable=False),
            sa.Column("total_amount", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("status", sa.String(30), nullable=False, server_default="confirmed"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_registrations_event", "registrations", ["event_id"])
        op.create_index("ix_registrations_owner", "registrations", ["owner_id"])
        op.create_index("ix_registrations_reference", "registrations", ["reference"], unique=True)
    if "registration_seats" not in existing:
        op.create_table(
            "registration_seats",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("registration_id", sa.String(36),
                      sa.ForeignKey("registrations.id", ondelete="CASCADE"), nullable=False),
            sa.Column("event_seat_id", sa.String(36),
                      sa.ForeignKey("event_seats.id", ondelete="RESTRICT"), nullable=False),
            sa.Column("seat_key", sa.String(200), nullable=False),
            sa.Column("price", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint("event_seat_id", name="uq_registration_event_seat"),
        )
        op.create_index("ix_registration_seats_registration", "registration_seats", ["registration_id"])


def downgrade() -> None:
    for table in ("registration_seats", "registrations", "event_seats", "ticket_categories"):
        op.drop_table(table)
