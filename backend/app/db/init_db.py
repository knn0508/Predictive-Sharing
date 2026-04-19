"""Database initialization utilities.

Provides a singleton engine and session management for SQLite database.
"""

import os
from pathlib import Path
import tempfile

from sqlmodel import SQLModel, Session, create_engine
from sqlalchemy.pool import StaticPool

# Singleton database engine
_engine = None


def _default_db_path() -> str | Path:
    configured_path = os.environ.get("PROJECT_ALPHA_DB_PATH")
    if configured_path == ":memory:":
        return ":memory:"
    if configured_path:
        return Path(configured_path).expanduser().resolve()
    if os.environ.get("VERCEL"):
        return Path(tempfile.gettempdir()) / "project-alpha" / "project_alpha_api.db"

    local_appdata = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
    return local_appdata / "ProjectAlpha" / "project_alpha_api.db"


DB_PATH = _default_db_path()


def get_engine():
    """Get or create the database engine singleton."""
    global _engine
    if _engine is None:
        if DB_PATH == ":memory:":
            _engine = create_engine(
                "sqlite://",
                echo=False,
                connect_args={"check_same_thread": False},
                poolclass=StaticPool,
            )
        else:
            db_path = Path(DB_PATH)
            db_path.parent.mkdir(parents=True, exist_ok=True)
            _engine = create_engine(
                f"sqlite:///{db_path.as_posix()}",
                echo=False,
                connect_args={"check_same_thread": False},
            )
    return _engine


def create_db_and_tables() -> None:
    """Create all database tables."""
    engine = get_engine()
    SQLModel.metadata.create_all(engine)


def get_session():
    """Dependency injection for database sessions."""
    engine = get_engine()
    with Session(engine) as session:
        yield session
