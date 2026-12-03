"""Pydantic request/response models for the admin API."""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

VisibleTo = Literal["all", "verified"]


class EntryCreate(BaseModel):
    title: str = Field(min_length=2, max_length=6)
    icon_file_id: str = Field(min_length=1, max_length=128)
    target_path: str = Field(min_length=1, max_length=256)
    sort: int = 0
    visible_to: VisibleTo = "all"
    enabled: bool = True
    start_at: datetime | None = None
    end_at: datetime | None = None


class EntryUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=6)
    icon_file_id: str | None = Field(default=None, min_length=1, max_length=128)
    target_path: str | None = Field(default=None, min_length=1, max_length=256)
    sort: int | None = None
    visible_to: VisibleTo | None = None
    enabled: bool | None = None
    start_at: datetime | None = None
    end_at: datetime | None = None


class BannerCreate(BaseModel):
    image_file_id: str = Field(min_length=1, max_length=128)
    title: str = Field(min_length=1, max_length=64)
    target_path: str = Field(min_length=1, max_length=256)
    sort: int = 0
    enabled: bool = True
    start_at: datetime | None = None
    end_at: datetime | None = None


class BannerUpdate(BaseModel):
    image_file_id: str | None = Field(default=None, min_length=1, max_length=128)
    title: str | None = Field(default=None, min_length=1, max_length=64)
    target_path: str | None = Field(default=None, min_length=1, max_length=256)
    sort: int | None = None
    enabled: bool | None = None
    start_at: datetime | None = None
    end_at: datetime | None = None


class SortRequest(BaseModel):
    ids: list[uuid.UUID] = Field(min_length=1)


class EntryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    org_id: uuid.UUID
    site_id: uuid.UUID
    title: str
    icon_file_id: str
    target_path: str
    sort: int
    visible_to: str
    enabled: bool
    start_at: datetime | None
    end_at: datetime | None


class BannerOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    org_id: uuid.UUID
    site_id: uuid.UUID
    image_file_id: str
    title: str
    target_path: str
    sort: int
    enabled: bool
    start_at: datetime | None
    end_at: datetime | None
