"""Database engine and session plumbing."""
from __future__ import annotations

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker


class Base(DeclarativeBase):
    """Declarative base shared by every ORM model."""


def make_engine(url: str):
    """Create a SQLAlchemy engine for the given DSN."""
    return create_engine(url, pool_pre_ping=True, future=True)


def make_session_factory(engine):
    """Create a session factory bound to `engine`."""
    return sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
        future=True,
    )
