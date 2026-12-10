"""Database engine construction."""

import os

from sqlalchemy import Engine, create_engine


def make_engine(url: str | None = None, **kwargs: object) -> Engine:
    """Create a SQLAlchemy engine from an explicit URL or DATABASE_URL."""
    database_url = url or os.environ.get("DATABASE_URL")
    if not database_url:
        raise ValueError("Database URL is required (argument or DATABASE_URL)")
    if not database_url.startswith(("mysql+pymysql://",)):
        raise ValueError("Only MySQL database URLs are supported")
    return create_engine(database_url, pool_pre_ping=True, **kwargs)
