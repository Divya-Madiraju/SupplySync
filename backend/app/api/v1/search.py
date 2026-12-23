"""Global unified search REST endpoint."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.auth import User
from app.schemas.search import GlobalSearchResponse
from app.services.global_search_service import execute_global_search

router = APIRouter()


@router.get("/search", response_model=GlobalSearchResponse)
def global_search(
    q: str = Query(min_length=1, max_length=100),
    category: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=50),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> GlobalSearchResponse:
    return execute_global_search(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        query=q,
        category=category,
        page=page,
        page_size=page_size,
    )
