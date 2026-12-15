"""Database engine/session setup and migration runner.

DATABASE_URL (or SEATAI_DATABASE_URL) selects the database. Default is a
SQLite file under the demo data directory; set a PostgreSQL URL for
production, e.g. postgresql+psycopg://user:pass@host:5432/seatai
(driver installed separately in production).
"""
from __future__ import annotations

import os
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, sessionmaker


class Base(DeclarativeBase):
    pass


def database_url(data_dir: Path) -> str:
    url = os.getenv("DATABASE_URL") or os.getenv("SEATAI_DATABASE_URL")
    if url:
        return url
    return f"sqlite:///{(Path(data_dir) / 'seatai.db').as_posix()}"


class Database:
    def __init__(self, data_dir: Path, url: str | None = None):
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.url = url or database_url(self.data_dir)
        connect_args = {"check_same_thread": False} if self.url.startswith("sqlite") else {}
        self.engine = create_engine(self.url, connect_args=connect_args, pool_pre_ping=True)
        if self.url.startswith("sqlite"):
            @event.listens_for(self.engine, "connect")
            def _sqlite_pragmas(dbapi_connection, _record):  # noqa: ANN001
                cursor = dbapi_connection.cursor()
                cursor.execute("PRAGMA journal_mode=WAL")
                cursor.execute("PRAGMA foreign_keys=ON")
                cursor.execute("PRAGMA busy_timeout=30000")
                cursor.close()
        self.Session = sessionmaker(bind=self.engine, expire_on_commit=False)
        self.migrate()

    def migrate(self) -> None:
        """Apply Alembic migrations up to head (safe initial migration)."""
        backend_dir = Path(__file__).resolve().parents[1]
        config = Config(str(backend_dir / "alembic.ini"))
        config.set_main_option("script_location", str(backend_dir / "migrations"))
        config.set_main_option("sqlalchemy.url", self.url)
        command.upgrade(config, "head")

    def session(self):
        return self.Session()
