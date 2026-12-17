"""Caching abstraction supporting Redis with a thread-safe in-memory fallback."""

from __future__ import annotations

import json
import threading
import time
from typing import Any, Protocol

import redis

from app.core.config import Settings, get_settings


class CacheBackend(Protocol):
    """Protocol for key-value TTL cache implementations."""

    def get(self, key: str) -> Any | None: ...
    def set(self, key: str, value: Any, ttl_seconds: int | None = None) -> None: ...
    def delete(self, key: str) -> None: ...
    def incr(self, key: str, ttl_seconds: int) -> int: ...
    def ping(self) -> bool: ...


class InMemoryCacheBackend:
    """Thread-safe TTL cache used when Redis is unavailable in local dev/tests."""

    def __init__(self, default_ttl_seconds: int = 300) -> None:
        self._default_ttl = default_ttl_seconds
        self._store: dict[str, tuple[Any, float | None]] = {}
        self._lock = threading.Lock()

    def _purge_if_expired(self, key: str) -> None:
        entry = self._store.get(key)
        if entry is None:
            return
        _, expires_at = entry
        if expires_at is not None and time.monotonic() >= expires_at:
            del self._store[key]

    def get(self, key: str) -> Any | None:
        with self._lock:
            self._purge_if_expired(key)
            entry = self._store.get(key)
            return None if entry is None else entry[0]

    def set(self, key: str, value: Any, ttl_seconds: int | None = None) -> None:
        ttl = self._default_ttl if ttl_seconds is None else ttl_seconds
        expires_at = (time.monotonic() + ttl) if ttl > 0 else None
        with self._lock:
            self._store[key] = (value, expires_at)

    def delete(self, key: str) -> None:
        with self._lock:
            self._store.pop(key, None)

    def incr(self, key: str, ttl_seconds: int) -> int:
        with self._lock:
            self._purge_if_expired(key)
            entry = self._store.get(key)
            if entry is None:
                expires_at = time.monotonic() + ttl_seconds if ttl_seconds > 0 else None
                self._store[key] = (1, expires_at)
                return 1
            current, expires_at = entry
            new_val = int(current) + 1
            self._store[key] = (new_val, expires_at)
            return new_val

    def ping(self) -> bool:
        return True


class RedisCacheBackend:
    """Redis-backed cache with automatic fallback when Redis cannot be reached."""

    def __init__(self, redis_url: str, default_ttl_seconds: int = 300) -> None:
        self._default_ttl = default_ttl_seconds
        self._client = redis.Redis.from_url(redis_url, decode_responses=True, socket_timeout=1.0)
        self._fallback = InMemoryCacheBackend(default_ttl_seconds=default_ttl_seconds)

    def get(self, key: str) -> Any | None:
        try:
            raw = self._client.get(key)
            return None if raw is None else json.loads(raw)
        except Exception:
            return self._fallback.get(key)

    def set(self, key: str, value: Any, ttl_seconds: int | None = None) -> None:
        ttl = self._default_ttl if ttl_seconds is None else ttl_seconds
        try:
            payload = json.dumps(value, default=str)
            if ttl > 0:
                self._client.setex(key, ttl, payload)
            else:
                self._client.set(key, payload)
        except Exception:
            self._fallback.set(key, value, ttl_seconds=ttl)

    def delete(self, key: str) -> None:
        try:
            self._client.delete(key)
        except Exception:
            self._fallback.delete(key)

    def incr(self, key: str, ttl_seconds: int) -> int:
        try:
            val = self._client.incr(key)
            if val == 1 and ttl_seconds > 0:
                self._client.expire(key, ttl_seconds)
            return int(val)
        except Exception:
            return self._fallback.incr(key, ttl_seconds=ttl_seconds)

    def ping(self) -> bool:
        try:
            return bool(self._client.ping())
        except Exception:
            return False


_cache_instance: CacheBackend | None = None


def get_cache(settings: Settings | None = None) -> CacheBackend:
    """Return singleton cache backend configured for the environment."""
    global _cache_instance
    if _cache_instance is None:
        cfg = settings or get_settings()
        if cfg.environment == "test":
            _cache_instance = InMemoryCacheBackend(default_ttl_seconds=cfg.cache_default_ttl_seconds)
        else:
            _cache_instance = RedisCacheBackend(
                redis_url=cfg.redis_url,
                default_ttl_seconds=cfg.cache_default_ttl_seconds,
            )
    return _cache_instance


def reset_cache_for_tests() -> None:
    """Reset the singleton cache backend (used in test isolation)."""
    global _cache_instance
    _cache_instance = InMemoryCacheBackend()
