"""ORM models for the mini-program home layout.

Two tables are implemented per the ticket's data-model spec:

* `mini_home_entries`  - the entry grid (九宫格). At most 8 *enabled* rows per
  (org, site) at any moment.
* `mini_home_banners` - the carousel operating slots. At most 5 *enabled* rows per
  (org, site).

Both tables carry the platform-wide audit columns:
`id` (UUID), `org_id`, `site_id`, `created_at`, `created_by`,
`updated_at` and `deleted_at` (soft delete).

Field names follow the requirement text verbatim:
entry:  title / icon_file_id / target_path / sort / visible_to / enabled /
        start_at / end_at
banner: image_file_id / title / target_path / sort / enabled / start_at / end_at
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Enum as SAEnum,
    Integer,
    String,
)
from sqlalchemy.dialects.postgresql import UUID as PgUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base

# Enum for the entry-grid audience selector.
VISIBLE_TO_VALUES = ("all", "verified")


def utcnow() -> datetime:
    """Timezone-aware UTC now used for Python-side column defaults."""
    return datetime.now(timezone.utc)


class AuditMixin:
    """Columns shared by every business table on the platform."""

    id: Mapped[uuid.UUID] = mapped_column(
        PgUUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    org_id: Mapped[uuid.UUID] = mapped_column(
        PgUUID(as_uuid=True), nullable=False, index=True
    )
    site_id: Mapped[uuid.UUID] = mapped_column(
        PgUUID(as_uuid=True), nullable=False, index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        PgUUID(as_uuid=True), nullable=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )
    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class HomeEntry(AuditMixin, Base):
    """One cell of the mini-program home entry grid."""

    __tablename__ = "mini_home_entries"

    title: Mapped[str] = mapped_column(String(8), nullable=False)
    icon_file_id: Mapped[str] = mapped_column(String(128), nullable=False)
    target_path: Mapped[str] = mapped_column(String(256), nullable=False)
    sort: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    visible_to: Mapped[str] = mapped_column(
        SAEnum(*VISIBLE_TO_VALUES, name="mini_home_visible_to"),
        nullable=False,
        default="all",
    )
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    start_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    end_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    __table_args__ = (
        CheckConstraint(
            "end_at IS NULL OR start_at IS NULL OR end_at > start_at",
            name="ck_home_entry_window",
        ),
        CheckConstraint(
            "char_length(title) BETWEEN 2 AND 6",
            name="ck_home_entry_title_len",
        ),
    )


class HomeBanner(AuditMixin, Base):
    """One carousel operating slot on the mini-program home page."""

    __tablename__ = "mini_home_banners"

    image_file_id: Mapped[str] = mapped_column(String(128), nullable=False)
    title: Mapped[str] = mapped_column(String(64), nullable=False)
    target_path: Mapped[str] = mapped_column(String(256), nullable=False)
    sort: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    start_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    end_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    __table_args__ = (
        CheckConstraint(
            "end_at IS NULL OR start_at IS NULL OR end_at > start_at",
            name="ck_home_banner_window",
        ),
    )
