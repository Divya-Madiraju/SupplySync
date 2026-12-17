"""Service layer for Distribution Network Management (Zones, Hubs, Inter-DC Transfers)."""

from __future__ import annotations

from decimal import Decimal
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError, ValidationDomainError
from app.models.auth import User
from app.models.network import (
    DistributionCenterProfile,
    DistributionZone,
    NetworkTransferPlan,
)
from app.models.product import Product
from app.models.shipment import Shipment
from app.models.warehouse_inventory import Warehouse
from app.schemas.network import (
    DistributionCenterCreate,
    DistributionCenterResponse,
    DistributionZoneCreate,
    NetworkAnalyticsResponse,
    NetworkTransferCreate,
)
from app.services.auth_service import record_audit_event


def list_zones(db: Session, *, organization_id: str) -> list[DistributionZone]:
    return (
        db.execute(
            select(DistributionZone)
            .where(DistributionZone.organization_id == organization_id)
            .order_by(DistributionZone.zone_code.asc())
        )
        .scalars()
        .all()
    )


def create_zone(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    payload: DistributionZoneCreate,
) -> DistributionZone:
    dup = db.execute(
        select(DistributionZone).where(
            DistributionZone.organization_id == organization_id,
            DistributionZone.zone_code == payload.zone_code.upper(),
        )
    ).scalar_one_or_none()
    if dup:
        raise ConflictError("Zone code already exists", details={"zone_code": payload.zone_code})
    zone = DistributionZone(
        organization_id=organization_id,
        zone_code=payload.zone_code.upper(),
        name=payload.name,
        region=payload.region,
        countries_csv=payload.countries_csv.upper(),
        target_sla_hours=payload.target_sla_hours,
        is_active=True,
    )
    db.add(zone)
    db.flush()
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="network.zone_created",
        entity_type="distribution_zone",
        entity_id=zone.id,
    )
    db.commit()
    db.refresh(zone)
    return zone


def _to_dc_response(dc: DistributionCenterProfile, wh: Warehouse) -> DistributionCenterResponse:
    util = (
        (Decimal(wh.occupied_units) / Decimal(wh.total_capacity_units) * Decimal("100")).quantize(
            Decimal("0.01")
        )
        if wh.total_capacity_units > 0
        else Decimal("0.00")
    )
    return DistributionCenterResponse(
        id=dc.id,
        organization_id=dc.organization_id,
        warehouse_id=wh.id,
        warehouse_code=wh.code,
        warehouse_name=wh.name,
        region=wh.region,
        zone_id=dc.zone_id,
        dc_tier=dc.dc_tier,
        daily_throughput_capacity=dc.daily_throughput_capacity,
        operating_cost_per_unit=dc.operating_cost_per_unit,
        total_capacity_units=wh.total_capacity_units,
        occupied_units=wh.occupied_units,
        utilization_percent=util,
        status=dc.status,
    )


def list_centers(db: Session, *, organization_id: str) -> list[DistributionCenterResponse]:
    dcs = (
        db.execute(
            select(DistributionCenterProfile)
            .where(DistributionCenterProfile.organization_id == organization_id)
            .order_by(DistributionCenterProfile.created_at.desc())
        )
        .scalars()
        .all()
    )
    if not dcs:
        return []
    wh_ids = [d.warehouse_id for d in dcs]
    warehouses = {
        w.id: w
        for w in db.execute(select(Warehouse).where(Warehouse.id.in_(wh_ids))).scalars().all()
    }
    return [_to_dc_response(dc, warehouses[dc.warehouse_id]) for dc in dcs if dc.warehouse_id in warehouses]


def create_center(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    payload: DistributionCenterCreate,
) -> DistributionCenterResponse:
    wh = db.execute(
        select(Warehouse).where(
            Warehouse.organization_id == organization_id, Warehouse.id == payload.warehouse_id
        )
    ).scalar_one_or_none()
    if wh is None:
        raise NotFoundError("Warehouse not found", details={"warehouse_id": payload.warehouse_id})

    dup = db.execute(
        select(DistributionCenterProfile).where(
            DistributionCenterProfile.organization_id == organization_id,
            DistributionCenterProfile.warehouse_id == payload.warehouse_id,
        )
    ).scalar_one_or_none()
    if dup:
        raise ConflictError(
            "Warehouse is already registered as a distribution center",
            details={"warehouse_id": payload.warehouse_id},
        )

    if payload.zone_id:
        zone = db.execute(
            select(DistributionZone).where(
                DistributionZone.organization_id == organization_id,
                DistributionZone.id == payload.zone_id,
            )
        ).scalar_one_or_none()
        if zone is None:
            raise NotFoundError("Distribution zone not found", details={"zone_id": payload.zone_id})

    dc = DistributionCenterProfile(
        organization_id=organization_id,
        warehouse_id=wh.id,
        zone_id=payload.zone_id,
        dc_tier=payload.dc_tier,
        daily_throughput_capacity=payload.daily_throughput_capacity,
        operating_cost_per_unit=payload.operating_cost_per_unit,
        status="active",
    )
    db.add(dc)
    db.flush()
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="network.center_registered",
        entity_type="distribution_center_profile",
        entity_id=dc.id,
    )
    db.commit()
    db.refresh(dc)
    return _to_dc_response(dc, wh)


def list_transfers(db: Session, *, organization_id: str) -> list[NetworkTransferPlan]:
    return (
        db.execute(
            select(NetworkTransferPlan)
            .where(NetworkTransferPlan.organization_id == organization_id)
            .order_by(NetworkTransferPlan.created_at.desc())
        )
        .scalars()
        .all()
    )


def create_transfer_plan(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    payload: NetworkTransferCreate,
) -> NetworkTransferPlan:
    if payload.source_dc_id == payload.destination_dc_id:
        raise ValidationDomainError("Source and destination distribution centers must differ")

    src = db.execute(
        select(DistributionCenterProfile).where(
            DistributionCenterProfile.organization_id == organization_id,
            DistributionCenterProfile.id == payload.source_dc_id,
        )
    ).scalar_one_or_none()
    dst = db.execute(
        select(DistributionCenterProfile).where(
            DistributionCenterProfile.organization_id == organization_id,
            DistributionCenterProfile.id == payload.destination_dc_id,
        )
    ).scalar_one_or_none()
    if src is None or dst is None:
        raise NotFoundError("Source or destination distribution center not found")

    if payload.product_id:
        prod = db.execute(
            select(Product).where(
                Product.organization_id == organization_id, Product.id == payload.product_id
            )
        ).scalar_one_or_none()
        if prod is None:
            raise NotFoundError("Product not found", details={"product_id": payload.product_id})

    est_cost = payload.estimated_cost
    if est_cost is None:
        est_cost = (Decimal(payload.quantity) * src.operating_cost_per_unit).quantize(Decimal("0.01"))

    plan = NetworkTransferPlan(
        organization_id=organization_id,
        plan_number=f"NTR-{uuid4().hex[:8].upper()}",
        source_dc_id=src.id,
        destination_dc_id=dst.id,
        product_id=payload.product_id,
        route_id=payload.route_id,
        quantity=payload.quantity,
        estimated_cost=est_cost,
        status="planned",
        created_by_user_id=actor.id,
        notes=payload.notes,
    )
    db.add(plan)
    db.flush()
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="network.transfer_planned",
        entity_type="network_transfer_plan",
        entity_id=plan.id,
    )
    db.commit()
    db.refresh(plan)
    return plan


def dispatch_transfer_plan(
    db: Session, *, organization_id: str, actor: User, plan_id: str
) -> NetworkTransferPlan:
    plan = db.execute(
        select(NetworkTransferPlan).where(
            NetworkTransferPlan.organization_id == organization_id,
            NetworkTransferPlan.id == plan_id,
        )
    ).scalar_one_or_none()
    if plan is None:
        raise NotFoundError("Transfer plan not found", details={"plan_id": plan_id})
    if plan.status != "planned":
        raise ValidationDomainError(
            "Only planned transfers can be dispatched", details={"status": plan.status}
        )

    src_dc = db.execute(
        select(DistributionCenterProfile).where(DistributionCenterProfile.id == plan.source_dc_id)
    ).scalar_one()
    dst_dc = db.execute(
        select(DistributionCenterProfile).where(DistributionCenterProfile.id == plan.destination_dc_id)
    ).scalar_one()
    src_wh = db.execute(select(Warehouse).where(Warehouse.id == src_dc.warehouse_id)).scalar_one()
    dst_wh = db.execute(select(Warehouse).where(Warehouse.id == dst_dc.warehouse_id)).scalar_one()

    shp = Shipment(
        organization_id=organization_id,
        shipment_number=f"NDC-{uuid4().hex[:8].upper()}",
        source_warehouse_id=src_wh.id,
        destination_warehouse_id=dst_wh.id,
        origin_name=src_wh.name,
        destination_name=dst_wh.name,
        status="in_transit",
        notes=f"Inter-DC rebalance plan {plan.plan_number}",
        created_by_user_id=actor.id,
    )
    db.add(shp)
    db.flush()

    plan.shipment_id = shp.id
    plan.status = "dispatched"
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="network.transfer_dispatched",
        entity_type="network_transfer_plan",
        entity_id=plan.id,
    )
    db.commit()
    db.refresh(plan)
    return plan


def get_network_analytics(db: Session, *, organization_id: str) -> NetworkAnalyticsResponse:
    zones = list_zones(db, organization_id=organization_id)
    centers = list_centers(db, organization_id=organization_id)
    transfers = list_transfers(db, organization_id=organization_id)

    avg_util = (
        (sum((c.utilization_percent for c in centers), Decimal("0.00")) / Decimal(len(centers))).quantize(
            Decimal("0.01")
        )
        if centers
        else Decimal("0.00")
    )
    return NetworkAnalyticsResponse(
        total_zones=len(zones),
        total_centers=len(centers),
        active_centers=sum(1 for c in centers if c.status == "active"),
        avg_capacity_utilization_percent=avg_util,
        total_transfers=len(transfers),
        dispatched_transfers=sum(1 for t in transfers if t.status == "dispatched"),
        total_estimated_transfer_cost=sum((t.estimated_cost for t in transfers), Decimal("0.00")),
    )
