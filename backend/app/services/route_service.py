"""Service layer for Route Planning, Haversine distance, duration & cost estimation."""

from __future__ import annotations

import math
from decimal import Decimal, ROUND_HALF_UP

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.exceptions import ConflictError, NotFoundError, ValidationDomainError
from app.core.pagination import PaginationMeta, PaginationParams, paginate_select
from app.models.auth import User
from app.models.fleet import Vehicle
from app.models.route import Route, RouteStop
from app.schemas.route import RouteCreate
from app.services.auth_service import record_audit_event

EARTH_RADIUS_KM = 6371.0
ROAD_CIRCUITY_FACTOR = 1.25
AVG_CRUISE_SPEED_KMH = 65.0


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Compute great-circle distance in km multiplied by road circuity factor."""
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lng2 - lng1)
    a = math.sin(d_phi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return EARTH_RADIUS_KM * c * ROAD_CIRCUITY_FACTOR


def recalculate_route_metrics(
    *,
    origin: tuple[float, float],
    destination: tuple[float, float],
    stops: list[RouteStop],
    rate_per_km: Decimal,
) -> tuple[Decimal, int, Decimal]:
    """Recalculate total estimated road distance, travel+service duration, and cost."""
    total_km = 0.0
    elapsed_min = 0
    curr_lat, curr_lng = origin

    for idx, stop in enumerate(stops, start=1):
        stop.sequence_order = idx
        leg_km = haversine_km(curr_lat, curr_lng, stop.latitude, stop.longitude)
        total_km += leg_km
        leg_min = int(round((leg_km / AVG_CRUISE_SPEED_KMH) * 60))
        elapsed_min += leg_min
        stop.estimated_arrival_offset_min = elapsed_min
        elapsed_min += stop.service_duration_minutes
        curr_lat, curr_lng = stop.latitude, stop.longitude

    final_leg_km = haversine_km(curr_lat, curr_lng, destination[0], destination[1])
    total_km += final_leg_km
    elapsed_min += int(round((final_leg_km / AVG_CRUISE_SPEED_KMH) * 60))

    dist_dec = Decimal(str(round(total_km, 2))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    cost_dec = (dist_dec * rate_per_km).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return dist_dec, elapsed_min, cost_dec


def create_route(
    db: Session, *, organization_id: str, actor: User, payload: RouteCreate
) -> Route:
    code = payload.route_code.strip().upper()
    dup = db.execute(
        select(Route.id).where(Route.organization_id == organization_id, Route.route_code == code)
    ).scalar_one_or_none()
    if dup:
        raise ConflictError("Route code already exists", details={"route_code": code})

    total_demand = sum((s.demand_weight_kg for s in payload.stops), Decimal("0.00"))
    if payload.vehicle_id:
        veh = db.execute(
            select(Vehicle).where(Vehicle.organization_id == organization_id, Vehicle.id == payload.vehicle_id)
        ).scalar_one_or_none()
        if veh is None:
            raise ValidationDomainError("Vehicle not found in organization")
        if total_demand > veh.capacity_weight_kg:
            raise ValidationDomainError(
                f"Total stop demand ({total_demand} kg) exceeds vehicle capacity ({veh.capacity_weight_kg} kg)"
            )

    stop_orms = [
        RouteStop(
            organization_id=organization_id,
            sequence_order=idx,
            location_name=s.location_name.strip(),
            city=s.city,
            latitude=s.latitude,
            longitude=s.longitude,
            stop_type=s.stop_type,
            demand_weight_kg=s.demand_weight_kg,
            service_duration_minutes=s.service_duration_minutes,
        )
        for idx, s in enumerate(payload.stops, start=1)
    ]

    dist_dec, dur_min, cost_dec = recalculate_route_metrics(
        origin=(payload.origin_lat, payload.origin_lng),
        destination=(payload.destination_lat, payload.destination_lng),
        stops=stop_orms,
        rate_per_km=payload.rate_per_km,
    )

    route = Route(
        organization_id=organization_id,
        route_code=code,
        name=payload.name.strip(),
        vehicle_id=payload.vehicle_id,
        origin_name=payload.origin_name.strip(),
        origin_lat=payload.origin_lat,
        origin_lng=payload.origin_lng,
        destination_name=payload.destination_name.strip(),
        destination_lat=payload.destination_lat,
        destination_lng=payload.destination_lng,
        total_distance_km=dist_dec,
        estimated_duration_minutes=dur_min,
        estimated_cost=cost_dec,
        currency=payload.currency.upper(),
        is_optimized=False,
        is_estimated_only=True,
        notes=payload.notes,
        stops=stop_orms,
    )
    db.add(route)
    db.flush()
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="route.created",
        entity_type="route",
        entity_id=route.id,
        details={"route_code": code, "distance_km": str(dist_dec)},
    )
    db.commit()
    return get_route(db, organization_id=organization_id, route_id=route.id)


def get_route(db: Session, *, organization_id: str, route_id: str) -> Route:
    r = db.execute(
        select(Route)
        .where(Route.organization_id == organization_id, Route.id == route_id)
        .options(selectinload(Route.stops))
    ).scalar_one_or_none()
    if r is None:
        raise NotFoundError("Route not found")
    return r


def list_routes(
    db: Session, *, organization_id: str, pagination: PaginationParams
) -> tuple[list[Route], PaginationMeta]:
    stmt = (
        select(Route)
        .where(Route.organization_id == organization_id)
        .options(selectinload(Route.stops))
        .order_by(Route.created_at.desc())
    )
    rows, meta = paginate_select(db, stmt, pagination)
    return list(rows), meta
