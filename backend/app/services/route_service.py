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
from app.schemas.route import RouteComparisonItem, RouteCreate, RouteOptimizationResult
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


def optimize_existing_route(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    route_id: str,
    rate_per_km: Decimal | None = None,
) -> RouteOptimizationResult:
    from app.services.route_optimizer import Waypoint, optimize_stop_sequence

    route = get_route(db, organization_id=organization_id, route_id=route_id)
    prev_dist = route.total_distance_km
    prev_cost = route.estimated_cost
    effective_rate = (
        rate_per_km
        if rate_per_km is not None
        else ((prev_cost / prev_dist) if prev_dist > 0 else Decimal("1.85"))
    )

    waypoints = [Waypoint(id=s.id, lat=s.latitude, lng=s.longitude) for s in route.stops]
    ordered_wps, algo = optimize_stop_sequence(
        origin=(route.origin_lat, route.origin_lng),
        destination=(route.destination_lat, route.destination_lng),
        waypoints=waypoints,
    )

    stops_by_id = {s.id: s for s in route.stops}
    reordered_stops = [stops_by_id[wp.id] for wp in ordered_wps]
    new_dist, new_dur, new_cost = recalculate_route_metrics(
        origin=(route.origin_lat, route.origin_lng),
        destination=(route.destination_lat, route.destination_lng),
        stops=reordered_stops,
        rate_per_km=effective_rate,
    )

    # Keep current sequence if optimizer did not improve
    if new_dist <= prev_dist:
        route.total_distance_km = new_dist
        route.estimated_duration_minutes = new_dur
        route.estimated_cost = new_cost
    else:
        new_dist = prev_dist
        new_cost = prev_cost

    route.is_optimized = True
    dist_saved = max(Decimal("0.00"), prev_dist - new_dist)
    cost_saved = max(Decimal("0.00"), prev_cost - new_cost)
    improvement_pct = round(float(dist_saved / prev_dist * 100), 2) if prev_dist > 0 else 0.0

    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="route.optimized",
        entity_type="route",
        entity_id=route.id,
        details={"algorithm": algo, "distance_saved_km": str(dist_saved)},
    )
    db.commit()
    refreshed = get_route(db, organization_id=organization_id, route_id=route.id)
    return RouteOptimizationResult(
        route=refreshed,
        previous_distance_km=prev_dist,
        optimized_distance_km=new_dist,
        distance_saved_km=dist_saved,
        previous_cost=prev_cost,
        optimized_cost=new_cost,
        cost_saved=cost_saved,
        improvement_pct=improvement_pct,
        algorithm_used=algo,
        is_estimated_only=True,
    )


def compare_routes(
    db: Session, *, organization_id: str, route_ids: list[str]
) -> list[RouteComparisonItem]:
    if not route_ids:
        return []
    routes = (
        db.execute(
            select(Route)
            .where(Route.organization_id == organization_id, Route.id.in_(route_ids))
            .options(selectinload(Route.stops))
        )
        .scalars()
        .all()
    )
    return [
        RouteComparisonItem(
            route_id=r.id,
            route_code=r.route_code,
            name=r.name,
            stop_count=len(r.stops),
            total_distance_km=r.total_distance_km,
            estimated_duration_minutes=r.estimated_duration_minutes,
            estimated_cost=r.estimated_cost,
            currency=r.currency,
            is_optimized=r.is_optimized,
            is_estimated_only=r.is_estimated_only,
        )
        for r in routes
    ]
