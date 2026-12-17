"""Tests for SupplySync core backend foundation (health, cache, exceptions, pagination)."""

from __future__ import annotations

import time

from fastapi import APIRouter
from fastapi.testclient import TestClient

from app.core.cache import InMemoryCacheBackend
from app.core.exceptions import NotFoundError
from app.core.pagination import PaginationParams


def test_liveness_health_endpoint(client: TestClient) -> None:
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["service"] == "SupplySync Enterprise SCM"
    assert "X-Correlation-ID" in response.headers


def test_readiness_endpoint_reports_database_up(client: TestClient) -> None:
    response = client.get("/api/v1/ready")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ready"
    assert payload["checks"]["database"] == "up"


def test_correlation_id_is_propagated(client: TestClient) -> None:
    custom_id = "req-trace-12345"
    response = client.get("/api/v1/health", headers={"X-Correlation-ID": custom_id})
    assert response.status_code == 200
    assert response.headers["X-Correlation-ID"] == custom_id


def test_in_memory_cache_ttl_and_increment() -> None:
    cache = InMemoryCacheBackend(default_ttl_seconds=10)
    cache.set("k1", {"value": 42}, ttl_seconds=1)
    assert cache.get("k1") == {"value": 42}
    time.sleep(1.05)
    assert cache.get("k1") is None

    assert cache.incr("counter", ttl_seconds=5) == 1
    assert cache.incr("counter", ttl_seconds=5) == 2
    cache.delete("counter")
    assert cache.get("counter") is None


def test_pagination_offset_calculation() -> None:
    params = PaginationParams(page=3, page_size=20)
    assert params.offset == 40


def test_domain_exception_handler_formats_error_payload(client: TestClient) -> None:
    probe_router = APIRouter()

    @probe_router.get("/_test_not_found")
    def trigger_not_found() -> None:
        raise NotFoundError("Item missing", details={"sku": "SKU-404"})

    client.app.include_router(probe_router, prefix="/api/v1")
    response = client.get("/api/v1/_test_not_found")
    assert response.status_code == 404
    body = response.json()
    assert body["error"]["code"] == "not_found"
    assert body["error"]["message"] == "Item missing"
    assert body["error"]["details"] == {"sku": "SKU-404"}
