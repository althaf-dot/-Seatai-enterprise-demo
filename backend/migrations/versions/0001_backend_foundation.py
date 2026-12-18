"""Initial backend foundation schema.

Revision ID: 0001
Revises:
Create Date: 2026-12-15
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Safe on a pre-Alembic demo database: create only missing tables/indexes.
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())
    existing_indexes = {
        idx["name"] for table in existing_tables for idx in inspector.get_indexes(table)
    }
    _create_table = op.create_table
    _create_index = op.create_index

    def create_table(name, *args, **kwargs):
        if name not in existing_tables:
            _create_table(name, *args, **kwargs)

    def create_index(name, *args, **kwargs):
        if name not in existing_indexes:
            _create_index(name, *args, **kwargs)

    op.create_table = create_table  # type: ignore[method-assign]
    op.create_index = create_index  # type: ignore[method-assign]
    try:
        _upgrade_tables()
    finally:
        op.create_table = _create_table  # type: ignore[method-assign]
        op.create_index = _create_index  # type: ignore[method-assign]


def _upgrade_tables() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("email", sa.String(254), nullable=False, unique=True),
        sa.Column("name", sa.String(200), nullable=False, server_default=""),
        sa.Column("password_hash", sa.String(300), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)
    op.create_table(
        "auth_sessions",
        sa.Column("token_hash", sa.String(64), primary_key=True),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_auth_sessions_user_id", "auth_sessions", ["user_id"])
    op.create_index("ix_auth_sessions_expires_at", "auth_sessions", ["expires_at"])
    op.create_table(
        "venues",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("owner_id", sa.String(36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(300), nullable=False),
        sa.Column("city", sa.String(200), nullable=False, server_default=""),
        sa.Column("address", sa.String(1000), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_venues_owner", "venues", ["owner_id"])
    op.create_table(
        "seating_layouts",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("owner_id", sa.String(36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("venue_id", sa.String(36), sa.ForeignKey("venues.id", ondelete="SET NULL")),
        sa.Column("name", sa.String(300), nullable=False),
        sa.Column("source_job_id", sa.String(200)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_layouts_owner", "seating_layouts", ["owner_id"])
    op.create_index("ix_layouts_venue", "seating_layouts", ["venue_id"])
    op.create_table(
        "layout_versions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("layout_id", sa.String(36), sa.ForeignKey("seating_layouts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("owner_id", sa.String(36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("geometry", sa.JSON(), nullable=False),
        sa.Column("coordinate_space", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("source_job_id", sa.String(200)),
        sa.Column("seat_count", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("layout_id", "version", name="uq_layout_version"),
    )
    op.create_index("ix_layout_versions_layout_id", "layout_versions", ["layout_id"])
    op.create_index("ix_layout_versions_owner", "layout_versions", ["owner_id"])
    op.create_table(
        "events",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("owner_id", sa.String(36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("venue_id", sa.String(36), sa.ForeignKey("venues.id", ondelete="SET NULL")),
        sa.Column("layout_version_id", sa.String(36), sa.ForeignKey("layout_versions.id", ondelete="SET NULL")),
        sa.Column("title", sa.String(300), nullable=False),
        sa.Column("slug", sa.String(100), nullable=False, unique=True),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("starts_at", sa.String(100)),
        sa.Column("registration_mode", sa.String(30), nullable=False, server_default="reserved"),
        sa.Column("status", sa.String(30), nullable=False, server_default="draft"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_events_owner", "events", ["owner_id"])
    op.create_index("ix_events_status", "events", ["status"])
    op.create_index("ix_events_slug", "events", ["slug"], unique=True)
    op.create_table(
        "landing_pages",
        sa.Column("event_id", sa.String(36), sa.ForeignKey("events.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("owner_id", sa.String(36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("draft_config", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("published_config", sa.JSON()),
        sa.Column("published_at", sa.DateTime(timezone=True)),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_landing_pages_owner", "landing_pages", ["owner_id"])
    op.create_table(
        "assets",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("owner_id", sa.String(36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("event_id", sa.String(36), sa.ForeignKey("events.id", ondelete="CASCADE")),
        sa.Column("filename", sa.String(300), nullable=False),
        sa.Column("content_type", sa.String(100), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.Column("storage_path", sa.String(1000), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_assets_owner", "assets", ["owner_id"])
    op.create_index("ix_assets_event", "assets", ["event_id"])
    op.create_index("ix_assets_sha256", "assets", ["sha256"])


def downgrade() -> None:
    for table in ("assets", "landing_pages", "events", "layout_versions",
                  "seating_layouts", "venues", "auth_sessions", "users"):
        op.drop_table(table)
