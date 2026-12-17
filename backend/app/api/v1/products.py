"""Product catalog and category REST API routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.pagination import PaginatedResponse, PaginationParams
from app.core.security import require_permissions
from app.models.auth import User
from app.schemas.product import (
    ProductCategoryCreate,
    ProductCategoryResponse,
    ProductCreate,
    ProductResponse,
    ProductUpdate,
)
from app.services.product_service import (
    create_category,
    create_product,
    get_product,
    list_categories,
    list_products,
    update_product,
)

router = APIRouter(prefix="/products")


@router.get("/categories", response_model=list[ProductCategoryResponse])
def get_categories(
    current_user: User = Depends(require_permissions("products:read")),
    db: Session = Depends(get_db),
) -> list[ProductCategoryResponse]:
    return [
        ProductCategoryResponse.model_validate(c)
        for c in list_categories(db, organization_id=current_user.organization_id)
    ]


@router.post("/categories", response_model=ProductCategoryResponse, status_code=status.HTTP_201_CREATED)
def post_category(
    payload: ProductCategoryCreate,
    current_user: User = Depends(require_permissions("products:write")),
    db: Session = Depends(get_db),
) -> ProductCategoryResponse:
    return create_category(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        payload=payload,
    )


@router.get("", response_model=PaginatedResponse[ProductResponse])
def get_products(
    search: str | None = Query(default=None),
    category_id: str | None = Query(default=None),
    cold_chain_only: bool = Query(default=False),
    pagination: PaginationParams = Depends(),
    current_user: User = Depends(require_permissions("products:read")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[ProductResponse]:
    rows, meta = list_products(
        db,
        organization_id=current_user.organization_id,
        pagination=pagination,
        search=search,
        category_id=category_id,
        cold_chain_only=cold_chain_only,
    )
    return PaginatedResponse[ProductResponse](
        items=[ProductResponse.model_validate(p) for p in rows],
        meta=meta,
    )


@router.post("", response_model=ProductResponse, status_code=status.HTTP_201_CREATED)
def post_product(
    payload: ProductCreate,
    current_user: User = Depends(require_permissions("products:write")),
    db: Session = Depends(get_db),
) -> ProductResponse:
    return create_product(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        payload=payload,
    )


@router.get("/{product_id}", response_model=ProductResponse)
def get_product_detail(
    product_id: str,
    current_user: User = Depends(require_permissions("products:read")),
    db: Session = Depends(get_db),
) -> ProductResponse:
    return get_product(db, organization_id=current_user.organization_id, product_id=product_id)


@router.patch("/{product_id}", response_model=ProductResponse)
def patch_product(
    product_id: str,
    payload: ProductUpdate,
    current_user: User = Depends(require_permissions("products:write")),
    db: Session = Depends(get_db),
) -> ProductResponse:
    return update_product(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        product_id=product_id,
        payload=payload,
    )
