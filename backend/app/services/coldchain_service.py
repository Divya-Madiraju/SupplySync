"""Service layer for Cold Chain Monitoring and Temperature Excursion Detection."""

from __future__ import annotations

from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError, ValidationDomainError
from app.models.auth import User
from app.models.coldchain import (
    ColdChainProfile,
    TemperatureExcursionAlert,
    TemperatureReading,
)
from app.models.product import Product
from app.models.shipment import Shipment
from app.models.warehouse_inventory import Warehouse
from app.schemas.coldchain import (
    ColdChainComplianceReportResponse,
    ColdChainProfileCreate,
    TemperatureReadingCreate,
)
from app.services.auth_service import record_audit_event


def list_cold_chain_profiles(
    db: Session, *, organization_id: str
) -> list[ColdChainProfile]:
    return (
        db.execute(
            select(ColdChainProfile)
            .where(ColdChainProfile.organization_id == organization_id)
            .order_by(ColdChainProfile.created_at.desc())
        )
        .scalars()
        .all()
    )


def create_cold_chain_profile(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    payload: ColdChainProfileCreate,
) -> ColdChainProfile:
    if payload.min_temp_c >= payload.max_temp_c:
        raise ValidationDomainError(
            "min_temp_c must be less than max_temp_c",
            details={"min_temp_c": str(payload.min_temp_c), "max_temp_c": str(payload.max_temp_c)},
        )
    prod = db.execute(
        select(Product).where(Product.organization_id == organization_id, Product.id == payload.product_id)
    ).scalar_one_or_none()
    if prod is None:
        raise NotFoundError("Product not found", details={"product_id": payload.product_id})
    prod.is_cold_chain = True

    if payload.warehouse_id:
        wh = db.execute(
            select(Warehouse).where(
                Warehouse.organization_id == organization_id, Warehouse.id == payload.warehouse_id
            )
        ).scalar_one_or_none()
        if wh is None:
            raise NotFoundError("Warehouse not found", details={"warehouse_id": payload.warehouse_id})

    prof = ColdChainProfile(
        organization_id=organization_id,
        product_id=payload.product_id,
        warehouse_id=payload.warehouse_id,
        min_temp_c=payload.min_temp_c,
        max_temp_c=payload.max_temp_c,
        target_humidity_pct=payload.target_humidity_pct,
        monitoring_interval_minutes=payload.monitoring_interval_minutes,
        is_active=True,
    )
    db.add(prof)
    db.flush()
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="coldchain.profile_created",
        entity_type="cold_chain_profile",
        entity_id=prof.id,
    )
    db.commit()
    db.refresh(prof)
    return prof


def list_temperature_readings(
    db: Session,
    *,
    organization_id: str,
    profile_id: str | None = None,
    warehouse_id: str | None = None,
    shipment_id: str | None = None,
) -> list[TemperatureReading]:
    stmt = select(TemperatureReading).where(TemperatureReading.organization_id == organization_id)
    if profile_id:
        stmt = stmt.where(TemperatureReading.profile_id == profile_id)
    if warehouse_id:
        stmt = stmt.where(TemperatureReading.warehouse_id == warehouse_id)
    if shipment_id:
        stmt = stmt.where(TemperatureReading.shipment_id == shipment_id)
    return db.execute(stmt.order_by(TemperatureReading.recorded_at.desc())).scalars().all()


def record_temperature_reading(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    payload: TemperatureReadingCreate,
) -> TemperatureReading:
    profile: ColdChainProfile | None = None
    if payload.profile_id:
        profile = db.execute(
            select(ColdChainProfile).where(
                ColdChainProfile.organization_id == organization_id,
                ColdChainProfile.id == payload.profile_id,
            )
        ).scalar_one_or_none()
        if profile is None:
            raise NotFoundError("Cold chain profile not found", details={"profile_id": payload.profile_id})

    if payload.warehouse_id:
        wh = db.execute(
            select(Warehouse).where(
                Warehouse.organization_id == organization_id, Warehouse.id == payload.warehouse_id
            )
        ).scalar_one_or_none()
        if wh is None:
            raise NotFoundError("Warehouse not found", details={"warehouse_id": payload.warehouse_id})

    if payload.shipment_id:
        shp = db.execute(
            select(Shipment).where(
                Shipment.organization_id == organization_id, Shipment.id == payload.shipment_id
            )
        ).scalar_one_or_none()
        if shp is None:
            raise NotFoundError("Shipment not found", details={"shipment_id": payload.shipment_id})

    is_excursion = False
    deviation = Decimal("0.00")
    if profile:
        if payload.temperature_c < profile.min_temp_c:
            is_excursion = True
            deviation = (profile.min_temp_c - payload.temperature_c).quantize(Decimal("0.01"))
        elif payload.temperature_c > profile.max_temp_c:
            is_excursion = True
            deviation = (payload.temperature_c - profile.max_temp_c).quantize(Decimal("0.01"))

    reading = TemperatureReading(
        organization_id=organization_id,
        profile_id=profile.id if profile else None,
        warehouse_id=payload.warehouse_id or (profile.warehouse_id if profile else None),
        shipment_id=payload.shipment_id,
        sensor_id=payload.sensor_id,
        temperature_c=payload.temperature_c,
        humidity_pct=payload.humidity_pct,
        is_simulated=payload.is_simulated,
        is_excursion=is_excursion,
        notes=payload.notes,
    )
    db.add(reading)
    db.flush()

    if is_excursion and profile:
        severity = "critical" if deviation >= Decimal("3.00") else "warning"
        db.add(
            TemperatureExcursionAlert(
                organization_id=organization_id,
                reading_id=reading.id,
                profile_id=profile.id,
                warehouse_id=reading.warehouse_id,
                shipment_id=reading.shipment_id,
                severity=severity,
                deviation_c=deviation,
                status="open",
                notes=f"Temperature {payload.temperature_c}C outside [{profile.min_temp_c}C, {profile.max_temp_c}C]",
            )
        )

    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="coldchain.reading_recorded",
        entity_type="temperature_reading",
        entity_id=reading.id,
    )
    db.commit()
    db.refresh(reading)
    return reading


def list_excursion_alerts(
    db: Session, *, organization_id: str, status_filter: str | None = None
) -> list[TemperatureExcursionAlert]:
    stmt = select(TemperatureExcursionAlert).where(
        TemperatureExcursionAlert.organization_id == organization_id
    )
    if status_filter:
        stmt = stmt.where(TemperatureExcursionAlert.status == status_filter)
    return db.execute(stmt.order_by(TemperatureExcursionAlert.created_at.desc())).scalars().all()


def acknowledge_excursion_alert(
    db: Session, *, organization_id: str, actor: User, alert_id: str
) -> TemperatureExcursionAlert:
    alert = db.execute(
        select(TemperatureExcursionAlert).where(
            TemperatureExcursionAlert.organization_id == organization_id,
            TemperatureExcursionAlert.id == alert_id,
        )
    ).scalar_one_or_none()
    if alert is None:
        raise NotFoundError("Excursion alert not found", details={"alert_id": alert_id})
    alert.status = "acknowledged"
    alert.acknowledged_by_user_id = actor.id
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="coldchain.alert_acknowledged",
        entity_type="temperature_excursion_alert",
        entity_id=alert.id,
    )
    db.commit()
    db.refresh(alert)
    return alert


def get_cold_chain_compliance_report(
    db: Session, *, organization_id: str
) -> ColdChainComplianceReportResponse:
    profiles = list_cold_chain_profiles(db, organization_id=organization_id)
    readings = list_temperature_readings(db, organization_id=organization_id)
    alerts = list_excursion_alerts(db, organization_id=organization_id)

    total_r = len(readings)
    excursions = sum(1 for r in readings if r.is_excursion)
    sim_count = sum(1 for r in readings if r.is_simulated)
    open_alerts = sum(1 for a in alerts if a.status == "open")
    rate = (
        ((Decimal(total_r - excursions) / Decimal(total_r)) * Decimal("100")).quantize(Decimal("0.01"))
        if total_r > 0
        else Decimal("100.00")
    )
    return ColdChainComplianceReportResponse(
        total_profiles=len(profiles),
        total_readings=total_r,
        simulated_readings_count=sim_count,
        excursion_count=excursions,
        open_alerts_count=open_alerts,
        compliance_rate_percent=rate,
        telemetry_disclosure="Simulated IoT sensor readings are flagged (is_simulated=true) where physical telemetry hardware is absent.",
    )
