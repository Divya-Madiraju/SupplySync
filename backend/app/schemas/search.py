"""Pydantic schemas for Unified Organization-Scoped Global Search."""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field


class GlobalSearchItem(BaseModel):
    category: str
    entity_type: str
    entity_id: str
    title: str
    subtitle: Optional[str] = None
    status: Optional[str] = None
    route: str


class GlobalSearchResponse(BaseModel):
    query: str
    total_results: int
    page: int
    page_size: int
    category_counts: dict[str, int] = Field(default_factory=dict)
    items: list[GlobalSearchItem] = Field(default_factory=list)
