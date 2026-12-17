"""Service layer for product categories and SKU master records."""

from __future__ import annotations

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError, ValidationDomainError
from app.core.pagination import PaginationMeta, PaginationParams, paginate_select
from app.models.auth import User
from app.models.product import Product, ProductCategory
from app.schemas.product import ProductCategoryCreate, ProductCreate, ProductUpdate
from app.services.auth_service import record_audit_event


def create_category(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    payload: ProductCategoryCreate,
) -> ProductCategory:
    code = payload.code.strip().upper()
    exists = db.execute(
        select(ProductCategory.id).where(
            ProductCategory.organization_id == organization_id,
            ProductCategory.code == code,
        )
    ).scalar_one_or_none()
    if exists:
        raise ConflictError("Product category code already exists", details={"code": code})

    if payload.parent_id:
        parent = db.execute(
            select(ProductCategory.id).where(
                ProductCategory.organization_id == organization_id,
                ProductCategory.id == payload.parent_id,
            )
        ).scalar_one_or_none()
        if not parent:
            raise ValidationDomainError("Parent category not found in organization")

    category = ProductCategory(
        organization_id=organization_id,
        code=code,
        name=payload.name.strip(),
        description=payload.description,
        parent_id=payload.parent_id,
    )
    db.add(category)
    db.flush()
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="product_category.created",
        entity_type="product_category",
        entity_id=category.id,
        details={"code": category.code, "name": category.name},
    )
    db.commit()
    db.refresh(category)
    return category


def list_categories(db: Session, *, organization_id: str) -> list[ProductCategory]:
    stmt = (
        select(ProductCategory)
        .where(ProductCategory.organization_id == organization_id)
        .order_by(ProductCategory.name.asc())
    )
    return list(db.execute(stmt).scalars().all())


def create_product(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    payload: ProductCreate,
) -> Product:
    sku = payload.sku.strip().upper()
    exists = db.execute(
        select(Product.id).where(Product.organization_id == organization_id, Product.sku == sku)
    ).scalar_one_or_none()
    if exists:
        raise ConflictError("Product SKU already exists in organization", details={"sku": sku})

    if payload.category_id:
        cat = db.execute(
            select(ProductCategory.id).where(
                ProductCategory.organization_id == organization_id,
                ProductCategory.id == payload.category_id,
            )
        ).scalar_one_or_none()
        if not cat:
            raise ValidationDomainError("Category not found in organization")

    product = Product(
        organization_id=organization_id,
        category_id=payload.category_id,
        sku=sku,
        name=payload.name.strip(),
        description=payload.description,
        unit_of_measure=payload.unit_of_measure.upper().strip(),
        unit_cost=payload.unit_cost,
        unit_price=payload.unit_price,
        weight_kg=payload.weight_kg,
        volume_cbm=payload.volume_cbm,
        lead_time_days=payload.lead_time_days,
        reorder_point=payload.reorder_point,
        safety_stock=payload.safety_stock,
        is_cold_chain=payload.is_cold_chain,
        is_hazardous=payload.is_hazardous,
        requires_batch_tracking=payload.requires_batch_tracking,
    )
    db.add(product)
    db.flush()
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="product.created",
        entity_type="product",
        entity_id=product.id,
        details={"sku": product.sku, "name": product.name},
    )
    db.commit()
    db.refresh(product)
    return product


def list_products(
    db: Session,
    *,
    organization_id: str,
    pagination: PaginationParams,
    search: str | None = None,
    category_id: str | None = None,
    cold_chain_only: bool = False,
) -> tuple[list[Product], PaginationMeta]:
    stmt = select(Product).where(Product.organization_id == organization_id)
    if category_id:
        stmt = stmt.where(Product.category_id == category_id)
    if cold_chain_only:
        stmt = stmt.where(Product.is_cold_chain.is_(True))
    if search:
        pattern = f"%{search.strip()}%"
        stmt = stmt.where(or_(Product.sku.ilike(pattern), Product.name.ilike(pattern)))
    stmt = stmt.order_by(Product.created_at.desc())
    rows, meta = paginate_select(db, stmt, pagination)
    return list(rows), meta


def get_product(db: Session, *, organization_id: str, product_id: str) -> Product:
    product = db.execute(
        select(Product).where(Product.organization_id == organization_id, Product.id == product_id)
    ).scalar_one_or_none()
    if product is None:
        raise NotFoundError("Product not found")
    return product


def update_product(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    product_id: str,
    payload: ProductUpdate,
) -> Product:
    product = get_product(db, organization_id=organization_id, product_id=product_id)
    updates = payload.model_dump(exclude_unset=True)
    if "category_id" in updates and updates["category_id"] is not None:
        cat = db.execute(
            select(ProductCategory.id).where(
                ProductCategory.organization_id == organization_id,
                ProductCategory.id == updates["category_id"],
            )
        ).scalar_one_or_none()
        if not cat:
            raise ValidationDomainError("Category not found in organization")

    for field, value in updates.items():
        if field == "name" and value is not None:
            value = value.strip()
        elif field == "unit_of_measure" and value is not None:
            value = value.upper().strip()
        setattr(product, field, value)

    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="product.updated",
        entity_type="product",
        entity_id=product.id,
    )
    db.commit()
    db.refresh(product)
    return product
