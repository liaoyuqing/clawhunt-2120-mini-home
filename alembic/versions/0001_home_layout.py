"""create mini_home_entries and mini_home_banners tables

Revision ID: 0001_home_layout
Revises:
Create Date: 2026-12-03
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0001_home_layout"
down_revision = None
branch_labels = None
depends_on = None

VISIBLE_TO = postgresql.ENUM("all", "verified", name="mini_home_visible_to", create_type=False)


def upgrade() -> None:
    bind = op.get_bind()
    VISIBLE_TO.create(bind, checkfirst=True)

    op.create_table(
        "mini_home_entries",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("site_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("title", sa.String(length=8), nullable=False),
        sa.Column("icon_file_id", sa.String(length=128), nullable=False),
        sa.Column("target_path", sa.String(length=256), nullable=False),
        sa.Column("sort", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("visible_to", VISIBLE_TO, nullable=False, server_default="all"),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("start_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("end_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.func.now()),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.func.now()),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "end_at IS NULL OR start_at IS NULL OR end_at > start_at",
            name="ck_home_entry_window",
        ),
        sa.CheckConstraint(
            "char_length(title) BETWEEN 2 AND 6",
            name="ck_home_entry_title_len",
        ),
    )
    op.create_index("ix_mini_home_entries_org_id", "mini_home_entries", ["org_id"])
    op.create_index("ix_mini_home_entries_site_id", "mini_home_entries", ["site_id"])

    op.create_table(
        "mini_home_banners",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("site_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("image_file_id", sa.String(length=128), nullable=False),
        sa.Column("title", sa.String(length=64), nullable=False),
        sa.Column("target_path", sa.String(length=256), nullable=False),
        sa.Column("sort", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("start_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("end_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.func.now()),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.func.now()),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "end_at IS NULL OR start_at IS NULL OR end_at > start_at",
            name="ck_home_banner_window",
        ),
    )
    op.create_index("ix_mini_home_banners_org_id", "mini_home_banners", ["org_id"])
    op.create_index("ix_mini_home_banners_site_id", "mini_home_banners", ["site_id"])


def downgrade() -> None:
    op.drop_index("ix_mini_home_banners_site_id", table_name="mini_home_banners")
    op.drop_index("ix_mini_home_banners_org_id", table_name="mini_home_banners")
    op.drop_table("mini_home_banners")
    op.drop_index("ix_mini_home_entries_site_id", table_name="mini_home_entries")
    op.drop_index("ix_mini_home_entries_org_id", table_name="mini_home_entries")
    op.drop_table("mini_home_entries")
    bind = op.get_bind()
    VISIBLE_TO.drop(bind, checkfirst=True)
