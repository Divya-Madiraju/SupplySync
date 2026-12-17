"""Pagination query parameters and generic paginated response models."""

from __future__ import annotations

import math
from typing import Generic, Sequence, TypeVar

from fastapi import Query
from pydantic import BaseModel
from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

T = TypeVar("T")


class PaginationParams:
    """Standard query parameters for paginated list endpoints."""

    def __init__(
        self,
        page: int = Query(default=1, ge=1, description="1-based page number"),
        page_size: int = Query(default=25, ge=1, le=200, description="Items per page"),
    ) -> None:
        self.page = page
        self.page_size = page_size

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.page_size


class PaginationMeta(BaseModel):
    page: int
    page_size: int
    total_items: int
    total_pages: int


class PaginatedResponse(BaseModel, Generic[T]):
    items: list[T]
    meta: PaginationMeta


def paginate_select(
    db: Session,
    stmt: Select,
    pagination: PaginationParams,
) -> tuple[Sequence, PaginationMeta]:
    """Execute a SQLAlchemy Select with total count and offset/limit."""
    count_stmt = select(func.count()).select_from(stmt.order_by(None).subquery())
    total_items = int(db.execute(count_stmt).scalar_one() or 0)
    total_pages = max(1, math.ceil(total_items / pagination.page_size)) if total_items else 1

    rows = (
        db.execute(stmt.offset(pagination.offset).limit(pagination.page_size))
        .scalars()
        .all()
    )
    meta = PaginationMeta(
        page=pagination.page,
        page_size=pagination.page_size,
        total_items=total_items,
        total_pages=total_pages,
    )
    return rows, meta
