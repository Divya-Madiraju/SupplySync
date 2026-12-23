"""Customer Order Management, Stock Reservation, Fulfillment & Outbound Shipment service."""

from __future__ import annotations

from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.exceptions import ConflictError, NotFoundError, ValidationDomainError
from app.models.auth import User
from app.models.order import CustomerOrder, CustomerOrderItem
from app.models.product import Product
from app.models.shipment import Shipment, ShipmentItem
from app.models.warehouse_inventory import InventoryItem, StockMovement, Warehouse
from app.schemas.order import (
    CustomerOrderCancelRequest,
    CustomerOrderCreate,
    CustomerOrderCreateShipmentRequest,
    CustomerOrderFulfillRequest,
    CustomerOrderItemResponse,
    CustomerOrderResponse,
    OrderAnalyticsResponse,
)
from app.services.auth_service import record_audit_event


def _order_to_response(row: CustomerOrder) -> CustomerOrderResponse:
    return CustomerOrderResponse(
        id=row.id,
        organization_id=row.organization_id,
        order_number=row.order_number,
        customer_name=row.customer_name,
        customer_email=row.customer_email,
        destination_city=row.destination_city,
        destination_country=row.destination_country,
        warehouse_id=row.warehouse_id,
        linked_shipment_id=row.linked_shipment_id,
        priority=row.priority,
        status=row.status,
        order_date=row.order_date,
        requested_delivery_date=row.requested_delivery_date,
        currency=row.currency,
        total_amount=row.total_amount,
        notes=row.notes,
        created_at=row.created_at,
        updated_at=row.updated_at,
        items=[
            CustomerOrderItemResponse(
                id=it.id,
                customer_order_id=it.customer_order_id,
                product_id=it.product_id,
                inventory_item_id=it.inventory_item_id,
                sku_snapshot=it.sku_snapshot,
                description=it.description,
                quantity_ordered=it.quantity_ordered,
                quantity_allocated=it.quantity_allocated,
                quantity_fulfilled=it.quantity_fulfilled,
                unit_price=it.unit_price,
                line_total=it.line_total,
            )
            for it in row.items
        ],
    )


def _get_order_row(db: Session, *, organization_id: str, order_id: str) -> CustomerOrder:
    order = db.scalar(
        select(CustomerOrder)
        .where(
            CustomerOrder.id == order_id,
            CustomerOrder.organization_id == organization_id,
        )
        .options(selectinload(CustomerOrder.items))
    )
    if not order:
        raise NotFoundError("Customer order not found")
    return order


def list_customer_orders(
    db: Session,
    *,
    organization_id: str,
    status_filter: str | None = None,
    search: str | None = None,
) -> list[CustomerOrderResponse]:
    stmt = (
        select(CustomerOrder)
        .where(CustomerOrder.organization_id == organization_id)
        .options(selectinload(CustomerOrder.items))
    )
    if status_filter:
        stmt = stmt.where(CustomerOrder.status == status_filter)
    if search and search.strip():
        term = f"%{search.strip()}%"
        stmt = stmt.where(
            CustomerOrder.order_number.ilike(term) | CustomerOrder.customer_name.ilike(term)
        )
    rows = db.scalars(stmt.order_by(CustomerOrder.created_at.desc()).limit(100)).all()
    return [_order_to_response(r) for r in rows]


def get_customer_order(
    db: Session, *, organization_id: str, order_id: str
) -> CustomerOrderResponse:
    return _order_to_response(
        _get_order_row(db, organization_id=organization_id, order_id=order_id)
    )


def create_customer_order(
    db: Session, *, organization_id: str, actor: User, payload: CustomerOrderCreate
) -> CustomerOrderResponse:
    order_num = payload.order_number.strip().upper()
    dup = db.scalar(
        select(CustomerOrder.id).where(
            CustomerOrder.organization_id == organization_id,
            CustomerOrder.order_number == order_num,
        )
    )
    if dup:
        raise ConflictError("Customer order number already exists")

    wh = db.scalar(
        select(Warehouse).where(
            Warehouse.id == payload.warehouse_id,
            Warehouse.organization_id == organization_id,
        )
    )
    if not wh:
        raise NotFoundError("Source warehouse not found")

    prod_ids = {item.product_id for item in payload.items}
    products = {
        p.id: p
        for p in db.scalars(
            select(Product).where(
                Product.organization_id == organization_id,
                Product.id.in_(prod_ids),
            )
        ).all()
    }
    if len(products) != len(prod_ids):
        raise NotFoundError("One or more requested products were not found")

    total = Decimal("0.00")
    order_items: list[CustomerOrderItem] = []
    for entry in payload.items:
        prod = products[entry.product_id]
        price = entry.unit_price if entry.unit_price is not None else prod.unit_cost
        line_total = (Decimal(entry.quantity_ordered) * price).quantize(Decimal("0.01"))
        total += line_total
        order_items.append(
            CustomerOrderItem(
                organization_id=organization_id,
                product_id=prod.id,
                sku_snapshot=prod.sku,
                description=entry.description or prod.name,
                quantity_ordered=entry.quantity_ordered,
                quantity_allocated=0,
                quantity_fulfilled=0,
                unit_price=price,
                line_total=line_total,
            )
        )

    order = CustomerOrder(
        organization_id=organization_id,
        order_number=order_num,
        customer_name=payload.customer_name.strip(),
        customer_email=payload.customer_email.strip() if payload.customer_email else None,
        destination_city=payload.destination_city.strip() if payload.destination_city else None,
        destination_country=payload.destination_country.strip(),
        warehouse_id=wh.id,
        priority=payload.priority,
        status="confirmed" if payload.auto_confirm else "draft",
        order_date=payload.order_date,
        requested_delivery_date=payload.requested_delivery_date,
        currency=payload.currency.upper(),
        total_amount=total.quantize(Decimal("0.01")),
        notes=payload.notes,
        created_by_user_id=actor.id,
        items=order_items,
    )
    db.add(order)
    db.flush()

    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="orders.created",
        entity_type="customer_order",
        entity_id=order.id,
        details={"order_number": order_num, "total_amount": str(order.total_amount)},
    )
    db.commit()
    return get_customer_order(db, organization_id=organization_id, order_id=order.id)


def confirm_customer_order(
    db: Session, *, organization_id: str, actor: User, order_id: str
) -> CustomerOrderResponse:
    order = _get_order_row(db, organization_id=organization_id, order_id=order_id)
    if order.status != "draft":
        raise ValidationDomainError(f"Only draft orders can be confirmed (current: '{order.status}')")
    order.status = "confirmed"
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="orders.confirmed",
        entity_type="customer_order",
        entity_id=order.id,
    )
    db.commit()
    return get_customer_order(db, organization_id=organization_id, order_id=order.id)


def _warehouse_inventory_rows(
    db: Session, *, organization_id: str, warehouse_id: str, product_id: str
) -> list[InventoryItem]:
    return db.scalars(
        select(InventoryItem)
        .where(
            InventoryItem.organization_id == organization_id,
            InventoryItem.warehouse_id == warehouse_id,
            InventoryItem.product_id == product_id,
        )
        .order_by(InventoryItem.expiry_date.asc().nullslast(), InventoryItem.created_at.asc())
    ).all()


def allocate_customer_order(
    db: Session, *, organization_id: str, actor: User, order_id: str
) -> CustomerOrderResponse:
    """Validate available stock atomically and reserve quantities across warehouse lots."""
    order = _get_order_row(db, organization_id=organization_id, order_id=order_id)
    if order.status not in {"draft", "confirmed"}:
        raise ValidationDomainError(
            f"Cannot allocate stock for order in status '{order.status}'"
        )

    # First pass validates ALL line items before mutating any inventory reservations
    item_inv_plan: list[tuple[CustomerOrderItem, list[tuple[InventoryItem, int]]]] = []
    for item in order.items:
        inv_rows = _warehouse_inventory_rows(
            db, organization_id=organization_id, warehouse_id=order.warehouse_id, product_id=item.product_id
        )
        total_avail = sum(max(0, r.quantity_on_hand - r.quantity_reserved) for r in inv_rows)
        if total_avail < item.quantity_ordered:
            raise ValidationDomainError(
                f"Insufficient available stock for SKU {item.sku_snapshot}: requested {item.quantity_ordered}, available {total_avail}"
            )
        remaining = item.quantity_ordered
        takes: list[tuple[InventoryItem, int]] = []
        for row in inv_rows:
            avail = max(0, row.quantity_on_hand - row.quantity_reserved)
            if avail <= 0:
                continue
            take = min(avail, remaining)
            takes.append((row, take))
            remaining -= take
            if remaining == 0:
                break
        item_inv_plan.append((item, takes))

    for item, takes in item_inv_plan:
        for row, take in takes:
            row.quantity_reserved += take
            if item.inventory_item_id is None:
                item.inventory_item_id = row.id
        item.quantity_allocated = item.quantity_ordered

    order.status = "allocated"
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="orders.allocated",
        entity_type="customer_order",
        entity_id=order.id,
        details={"order_number": order.order_number},
    )
    db.commit()
    return get_customer_order(db, organization_id=organization_id, order_id=order.id)


def fulfill_customer_order(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    order_id: str,
    payload: CustomerOrderFulfillRequest,
) -> CustomerOrderResponse:
    """Fulfill allocated quantities (partial or complete) and write immutable StockMovement ledger rows."""
    order = _get_order_row(db, organization_id=organization_id, order_id=order_id)
    if order.status not in {"allocated", "partially_fulfilled"}:
        raise ValidationDomainError(f"Cannot fulfill order in status '{order.status}'")

    items_by_id = {it.id: it for it in order.items}
    fulfill_entries = payload.items
    if not fulfill_entries:
        fulfill_entries_resolved = [
            (it, it.quantity_allocated - it.quantity_fulfilled)
            for it in order.items
            if (it.quantity_allocated - it.quantity_fulfilled) > 0
        ]
    else:
        fulfill_entries_resolved = []
        for entry in fulfill_entries:
            it = items_by_id.get(entry.order_item_id)
            if not it:
                raise ValidationDomainError("Order line item does not belong to this order")
            fulfill_entries_resolved.append((it, entry.quantity))

    if not fulfill_entries_resolved:
        raise ValidationDomainError("No unfulfilled units remaining on this order")

    for it, qty in fulfill_entries_resolved:
        remaining_alloc = it.quantity_allocated - it.quantity_fulfilled
        if qty <= 0 or qty > remaining_alloc:
            raise ValidationDomainError(
                f"Invalid fulfillment quantity {qty} for SKU {it.sku_snapshot}; {remaining_alloc} allocated units remaining"
            )

        inv_rows = _warehouse_inventory_rows(
            db, organization_id=organization_id, warehouse_id=order.warehouse_id, product_id=it.product_id
        )
        # Prioritize the primary linked inventory row if available
        if it.inventory_item_id:
            inv_rows.sort(key=lambda r: 0 if r.id == it.inventory_item_id else 1)

        needed = qty
        for row in inv_rows:
            reservable = min(row.quantity_reserved, row.quantity_on_hand)
            if reservable <= 0:
                continue
            take = min(reservable, needed)
            row.quantity_reserved -= take
            row.quantity_on_hand -= take
            db.add(
                StockMovement(
                    organization_id=organization_id,
                    inventory_item_id=row.id,
                    warehouse_id=order.warehouse_id,
                    product_id=it.product_id,
                    movement_type="dispatch",
                    quantity_delta=-take,
                    balance_after=row.quantity_on_hand,
                    reference_type="customer_order",
                    reference_id=order.id,
                    performed_by_user_id=actor.id,
                    notes=payload.notes or f"Fulfilled customer order {order.order_number}",
                )
            )
            needed -= take
            if needed == 0:
                break
        if needed > 0:
            raise ValidationDomainError(
                f"Reserved warehouse stock mismatch for SKU {it.sku_snapshot}; cannot fulfill {qty} units"
            )
        it.quantity_fulfilled += qty

    all_done = all(it.quantity_fulfilled >= it.quantity_ordered for it in order.items)
    order.status = "fulfilled" if all_done else "partially_fulfilled"

    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="orders.fulfilled",
        entity_type="customer_order",
        entity_id=order.id,
        details={"status": order.status},
    )
    db.commit()
    return get_customer_order(db, organization_id=organization_id, order_id=order.id)


def cancel_customer_order(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    order_id: str,
    payload: CustomerOrderCancelRequest | None = None,
) -> CustomerOrderResponse:
    """Cancel an order and release any outstanding unfulfilled inventory reservations."""
    order = _get_order_row(db, organization_id=organization_id, order_id=order_id)
    if order.status in {"fulfilled", "cancelled"}:
        raise ValidationDomainError(f"Order in status '{order.status}' cannot be cancelled")

    released_total = 0
    for it in order.items:
        unfulfilled_reserved = max(0, it.quantity_allocated - it.quantity_fulfilled)
        if unfulfilled_reserved <= 0:
            continue
        inv_rows = _warehouse_inventory_rows(
            db, organization_id=organization_id, warehouse_id=order.warehouse_id, product_id=it.product_id
        )
        remaining = unfulfilled_reserved
        for row in inv_rows:
            if row.quantity_reserved <= 0:
                continue
            rel = min(row.quantity_reserved, remaining)
            row.quantity_reserved -= rel
            remaining -= rel
            released_total += rel
            if remaining == 0:
                break
        it.quantity_allocated = it.quantity_fulfilled

    order.status = "cancelled"
    if payload and payload.reason:
        order.notes = f"{order.notes or ''}\nCancelled: {payload.reason}".strip()

    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="orders.cancelled",
        entity_type="customer_order",
        entity_id=order.id,
        details={"released_units": released_total},
    )
    db.commit()
    return get_customer_order(db, organization_id=organization_id, order_id=order.id)


def create_shipment_for_order(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    order_id: str,
    payload: CustomerOrderCreateShipmentRequest | None = None,
) -> dict[str, str]:
    """Create and link an outbound Shipment from an allocated or fulfilled CustomerOrder."""
    order = _get_order_row(db, organization_id=organization_id, order_id=order_id)
    if order.status not in {"allocated", "partially_fulfilled", "fulfilled"}:
        raise ValidationDomainError(
            f"Order must be allocated or fulfilled before creating a shipment (status: '{order.status}')"
        )
    if order.linked_shipment_id:
        raise ConflictError("An outbound shipment is already linked to this order")

    wh = db.scalar(
        select(Warehouse).where(
            Warehouse.id == order.warehouse_id, Warehouse.organization_id == organization_id
        )
    )
    if not wh:
        raise NotFoundError("Origin warehouse not found")

    shp_num = (
        payload.shipment_number.strip().upper()
        if payload and payload.shipment_number
        else f"SHP-{order.order_number}"
    )
    dup = db.scalar(
        select(Shipment.id).where(
            Shipment.organization_id == organization_id,
            Shipment.shipment_number == shp_num,
        )
    )
    if dup:
        raise ConflictError("Shipment number already exists")

    shipment = Shipment(
        organization_id=organization_id,
        shipment_number=shp_num,
        source_warehouse_id=wh.id,
        origin_name=wh.name,
        origin_city=wh.city,
        origin_country=wh.country,
        destination_name=order.customer_name,
        destination_city=order.destination_city,
        destination_country=order.destination_country,
        carrier_name=payload.carrier_name if payload else None,
        priority=order.priority,
        status="ready",
        notes=(payload.notes if payload and payload.notes else f"Outbound fulfillment for {order.order_number}"),
        created_by_user_id=actor.id,
    )
    for it in order.items:
        qty = it.quantity_fulfilled if it.quantity_fulfilled > 0 else it.quantity_allocated
        if qty <= 0:
            continue
        shipment.items.append(
            ShipmentItem(
                organization_id=organization_id,
                product_id=it.product_id,
                sku_snapshot=it.sku_snapshot,
                description=it.description,
                quantity_shipped=qty,
            )
        )

    db.add(shipment)
    db.flush()
    order.linked_shipment_id = shipment.id
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="orders.shipment_created",
        entity_type="customer_order",
        entity_id=order.id,
        details={"shipment_id": shipment.id, "shipment_number": shp_num},
    )
    db.commit()
    return {"order_id": order.id, "shipment_id": shipment.id, "shipment_number": shp_num}


def get_order_analytics(db: Session, *, organization_id: str) -> OrderAnalyticsResponse:
    rows = db.scalars(
        select(CustomerOrder).where(CustomerOrder.organization_id == organization_id)
    ).all()
    total = len(rows)
    by_status = {
        "draft": 0,
        "confirmed": 0,
        "allocated": 0,
        "partially_fulfilled": 0,
        "fulfilled": 0,
        "cancelled": 0,
    }
    total_val = Decimal("0.00")
    fulfilled_val = Decimal("0.00")
    for r in rows:
        if r.status in by_status:
            by_status[r.status] += 1
        if r.status != "cancelled":
            total_val += r.total_amount
        if r.status == "fulfilled":
            fulfilled_val += r.total_amount

    active = total - by_status["cancelled"]
    allocated_or_beyond = (
        by_status["allocated"] + by_status["partially_fulfilled"] + by_status["fulfilled"]
    )
    return OrderAnalyticsResponse(
        total_orders=total,
        draft_orders=by_status["draft"],
        confirmed_orders=by_status["confirmed"],
        allocated_orders=by_status["allocated"],
        partially_fulfilled_orders=by_status["partially_fulfilled"],
        fulfilled_orders=by_status["fulfilled"],
        cancelled_orders=by_status["cancelled"],
        total_order_value=total_val.quantize(Decimal("0.01")),
        fulfilled_order_value=fulfilled_val.quantize(Decimal("0.01")),
        avg_order_value=(total_val / active).quantize(Decimal("0.01")) if active > 0 else Decimal("0.00"),
        allocation_rate_pct=round((allocated_or_beyond / active) * 100.0, 2) if active > 0 else 0.0,
        fulfillment_rate_pct=round((by_status["fulfilled"] / active) * 100.0, 2) if active > 0 else 0.0,
    )
