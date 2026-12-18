"""
backend/core/cache.py - Thread-Safe In-Memory TTL Cache
======================================================
Caches repeated AI generation and research calls to reduce latency and quota use.
"""

import hashlib
import json
import threading
import time
from typing import Any, Optional


class TTLCache:
    """Simple thread-safe in-memory TTL cache."""

    def __init__(self, default_ttl: int = 300, max_items: int = 256):
        self.default_ttl = default_ttl
        self.max_items = max_items
        self._store: dict[str, tuple[float, Any]] = {}
        self._lock = threading.Lock()

    @staticmethod
    def make_key(namespace: str, payload: Any) -> str:
        serialized = json.dumps(payload, sort_keys=True, default=str)
        digest = hashlib.sha256(serialized.encode("utf-8")).hexdigest()[:24]
        return f"{namespace}:{digest}"

    def get(self, key: str) -> Optional[Any]:
        now = time.time()
        with self._lock:
            entry = self._store.get(key)
            if not entry:
                return None
            expires_at, value = entry
            if expires_at < now:
                del self._store[key]
                return None
            return value

    def set(self, key: str, value: Any, ttl: Optional[int] = None) -> None:
        expires_at = time.time() + (ttl if ttl is not None else self.default_ttl)
        with self._lock:
            if len(self._store) >= self.max_items:
                # Evict oldest expiry
                oldest = min(self._store.items(), key=lambda item: item[1][0])[0]
                del self._store[oldest]
            self._store[key] = (expires_at, value)

    def clear(self) -> None:
        with self._lock:
            self._store.clear()


ai_cache = TTLCache(default_ttl=300, max_items=256)
