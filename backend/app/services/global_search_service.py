"""Permission-aware, tenant-isolated global search across core SupplySync resources."""

from __future__ import annotations

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.security import get_user_permission_codes
from app.models.auth import User
from app.models.order import CustomerOrder
from app.models.procurement import PurchaseOrder
from app.models.product import Product
from app.models.returns import ReturnAuthorization
from app.models.shipment import Shipment
from app.models.supplier import Supplier, SupplierContract
from app.schemas.search import GlobalSearchItem, GlobalSearchResponse


def execute_global_search(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    query: str,
    category: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> GlobalSearchResponse:
    """Query permitted supply chain entities scoped strictly to the actor's organization."""
    clean_q = query.strip()
    term = f"%{clean_q}%"
    perms = get_user_permission_codes(actor)
    is_admin = bool(actor.is_org_admin)

    def allowed(perm: str, cat_name: str) -> bool:
        if category and category != cat_name:
            return False
        return is_admin or perm in perms

    items: list[GlobalSearchItem] = []
    counts: dict[str, int] = {}

    if allowed("products:read", "products"):
        prods = db.scalars(
            select(Product)
            .where(
                Product.organization_id == organization_id,
                or_(Product.sku.ilike(term), Product.name.ilike(term)),
            )
            .limit(25)
        ).all()
        counts["products"] = len(prods)
        items.extend(
            GlobalSearchItem(
                category="products",
                entity_type="product",
                entity_id=p.id,
                title=f"{p.sku} — {p.name}",
                subtitle=f"Unit cost {p.unit_cost}",
                status="active" if p.is_active else "inactive",
                route="/products",
            )
            for p in prods
        )

    if allowed("suppliers:read", "suppliers"):
        sups = db.scalars(
            select(Supplier)
            .where(
                Supplier.organization_id == organization_id,
                or_(Supplier.code.ilike(term), Supplier.name.ilike(term)),
            )
            .limit(25)
        ).all()
        counts["suppliers"] = len(sups)
        items.extend(
            GlobalSearchItem(
                category="suppliers",
                entity_type="supplier",
                entity_id=s.id,
                title=f"{s.code} — {s.name}",
                subtitle=f"{s.category} · {s.country}",
                status=s.onboarding_status,
                route="/suppliers",
            )
            for s in sups
        )

    if allowed("procurement:read", "purchase_orders"):
        pos = db.scalars(
            select(PurchaseOrder)
            .where(
                PurchaseOrder.organization_id == organization_id,
                PurchaseOrder.po_number.ilike(term),
            )
            .limit(25)
        ).all()
        counts["purchase_orders"] = len(pos)
        items.extend(
            GlobalSearchItem(
                category="purchase_orders",
                entity_type="purchase_order",
                entity_id=po.id,
                title=po.po_number,
                subtitle=f"{po.currency} {po.total_amount}",
                status=po.status,
                route="/procurement",
            )
            for po in pos
        )

    if allowed("orders:read", "customer_orders"):
        orders = db.scalars(
            select(CustomerOrder)
            .where(
                CustomerOrder.organization_id == organization_id,
                or_(
                    CustomerOrder.order_number.ilike(term),
                    CustomerOrder.customer_name.ilike(term),
                ),
            )
            .limit(25)
        ).all()
        counts["customer_orders"] = len(orders)
        items.extend(
            GlobalSearchItem(
                category="customer_orders",
                entity_type="customer_order",
                entity_id=o.id,
                title=f"{o.order_number} — {o.customer_name}",
                subtitle=f"{o.currency} {o.total_amount}",
                status=o.status,
                route="/orders",
            )
            for o in orders
        )

    if allowed("shipments:read", "shipments"):
        shps = db.scalars(
            select(Shipment)
            .where(
                Shipment.organization_id == organization_id,
                or_(
                    Shipment.shipment_number.ilike(term),
                    Shipment.destination_name.ilike(term),
                ),
            )
            .limit(25)
        ).all()
        counts["shipments"] = len(shps)
        items.extend(
            GlobalSearchItem(
                category="shipments",
                entity_type="shipment",
                entity_id=sh.id,
                title=sh.shipment_number,
                subtitle=f"{sh.origin_name} -> {sh.destination_name}",
                status=sh.status,
                route=f"/shipments/{sh.id}",
            )
            for sh in shps
        )

    if allowed("contracts:read", "contracts"):
        ctrs = db.scalars(
            select(SupplierContract)
            .where(
                SupplierContract.organization_id == organization_id,
                or_(
                    SupplierContract.contract_number.ilike(term),
                    SupplierContract.title.ilike(term),
                ),
            )
            .limit(25)
        ).all()
        counts["contracts"] = len(ctrs)
        items.extend(
            GlobalSearchItem(
                category="contracts",
                entity_type="supplier_contract",
                entity_id=c.id,
                title=f"{c.contract_number} — {c.title}",
                subtitle=f"{c.currency} {c.contract_value}",
                status=c.status,
                route=f"/contracts/{c.id}",
            )
            for c in ctrs
        )

    if allowed("returns:read", "returns"):
        rmas = db.scalars(
            select(ReturnAuthorization)
            .where(
                ReturnAuthorization.organization_id == organization_id,
                ReturnAuthorization.rma_number.ilike(term),
            )
            .limit(25)
        ).all()
        counts["returns"] = len(rmas)
        items.extend(
            GlobalSearchItem(
                category="returns",
                entity_type="return_authorization",
                entity_id=r.id,
                title=r.rma_number,
                subtitle=r.reason_code,
                status=r.status,
                route="/returns",
            )
            for r in rmas
        )

    total = len(items)
    start = (page - 1) * page_size
    sliced = items[start : start + page_size]

    return GlobalSearchResponse(
        query=clean_q,
        total_results=total,
        page=page,
        page_size=page_size,
        category_counts=counts,
        items=sliced,
    )
