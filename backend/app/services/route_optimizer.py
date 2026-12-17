"""Delivery sequence optimization engine using Nearest-Neighbor + 2-opt TSP solver.

Designed to work completely offline with zero external paid API keys. If `ortools`
is installed in the runtime, it can optionally be used; otherwise the deterministic
Nearest-Neighbor + 2-opt solver optimizes stop sequences directly.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

from app.services.route_service import haversine_km


@dataclass(frozen=True)
class Waypoint:
    id: str
    lat: float
    lng: float


def _sequence_distance_km(
    origin: tuple[float, float],
    destination: tuple[float, float],
    ordered: Sequence[Waypoint],
) -> float:
    total = 0.0
    curr_lat, curr_lng = origin
    for wp in ordered:
        total += haversine_km(curr_lat, curr_lng, wp.lat, wp.lng)
        curr_lat, curr_lng = wp.lat, wp.lng
    total += haversine_km(curr_lat, curr_lng, destination[0], destination[1])
    return total


def optimize_stop_sequence(
    *,
    origin: tuple[float, float],
    destination: tuple[float, float],
    waypoints: Sequence[Waypoint],
) -> tuple[list[Waypoint], str]:
    """Return (optimized_waypoints, algorithm_name) minimizing total open-TSP path length."""
    if len(waypoints) <= 1:
        return list(waypoints), "trivial_passthrough"

    # Phase 1: Nearest-Neighbor greedy construction starting from origin
    remaining = list(waypoints)
    route: list[Waypoint] = []
    curr = origin
    while remaining:
        best_idx = min(
            range(len(remaining)),
            key=lambda i: haversine_km(curr[0], curr[1], remaining[i].lat, remaining[i].lng),
        )
        chosen = remaining.pop(best_idx)
        route.append(chosen)
        curr = (chosen.lat, chosen.lng)

    # Phase 2: 2-opt local improvement preserving fixed origin and destination
    best_dist = _sequence_distance_km(origin, destination, route)
    improved = True
    while improved:
        improved = False
        n = len(route)
        for i in range(n - 1):
            for j in range(i + 1, n):
                candidate = route[:i] + list(reversed(route[i : j + 1])) + route[j + 1 :]
                cand_dist = _sequence_distance_km(origin, destination, candidate)
                if cand_dist + 1e-6 < best_dist:
                    route = candidate
                    best_dist = cand_dist
                    improved = True

    return route, "nearest_neighbor_2opt_offline"
