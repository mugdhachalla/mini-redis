"""
Core in-memory key-value store with TTL expiry and LRU eviction.

Design:
- An OrderedDict backs the store so we get O(1) access while preserving
  insertion/usage order for LRU eviction (move_to_end on every touch).
- Expiry is lazy + active: lazy check on read, plus a background sweep
  thread that purges expired keys periodically (mirrors how Redis does
  passive + active expiry).
- Thread-safe via a single RLock since this is a teaching/portfolio
  implementation, not a production engine.
"""

import threading
import time
from collections import OrderedDict


class MiniRedis:
    def __init__(self, max_keys: int = 1000, sweep_interval: float = 1.0):
        self.max_keys = max_keys
        self._data: "OrderedDict[str, object]" = OrderedDict()
        self._expiry: dict[str, float] = {}  # key -> unix timestamp when it expires
        self._lock = threading.RLock()
        self._evictions = 0
        self._expirations = 0
        self._hits = 0
        self._misses = 0

        self._stop_event = threading.Event()
        self._sweeper = threading.Thread(
            target=self._sweep_loop, args=(sweep_interval,), daemon=True
        )
        self._sweeper.start()

    # ---------- internal helpers ----------

    def _is_expired(self, key: str) -> bool:
        exp = self._expiry.get(key)
        return exp is not None and exp <= time.time()

    def _purge_if_expired(self, key: str) -> bool:
        """Remove key if expired. Returns True if it was removed."""
        if key in self._data and self._is_expired(key):
            del self._data[key]
            del self._expiry[key]
            self._expirations += 1
            return True
        return False

    def _evict_if_needed(self):
        while len(self._data) > self.max_keys:
            oldest_key, _ = self._data.popitem(last=False)  # LRU = front of dict
            self._expiry.pop(oldest_key, None)
            self._evictions += 1

    def _sweep_loop(self, interval: float):
        while not self._stop_event.wait(interval):
            with self._lock:
                expired_keys = [k for k in self._expiry if self._is_expired(k)]
                for k in expired_keys:
                    self._data.pop(k, None)
                    self._expiry.pop(k, None)
                    self._expirations += 1

    # ---------- public API ----------

    def set(self, key: str, value: object, ttl: float | None = None) -> None:
        """Set key to value. ttl is optional seconds until expiry."""
        with self._lock:
            self._data[key] = value
            self._data.move_to_end(key)  # mark as most-recently-used
            if ttl is not None:
                self._expiry[key] = time.time() + ttl
            else:
                self._expiry.pop(key, None)
            self._evict_if_needed()

    def get(self, key: str):
        """Get value for key, or None if missing/expired. Updates LRU order."""
        with self._lock:
            if self._purge_if_expired(key):
                self._misses += 1
                return None
            if key not in self._data:
                self._misses += 1
                return None
            self._data.move_to_end(key)  # mark as most-recently-used
            self._hits += 1
            return self._data[key]

    def delete(self, key: str) -> bool:
        with self._lock:
            self._purge_if_expired(key)
            existed = key in self._data
            self._data.pop(key, None)
            self._expiry.pop(key, None)
            return existed

    def exists(self, key: str) -> bool:
        with self._lock:
            if self._purge_if_expired(key):
                return False
            return key in self._data

    def expire(self, key: str, ttl: float) -> bool:
        """Attach/update a TTL on an existing key. Returns False if key missing."""
        with self._lock:
            if self._purge_if_expired(key) or key not in self._data:
                return False
            self._expiry[key] = time.time() + ttl
            return True

    def ttl(self, key: str) -> float | None:
        """Seconds remaining before expiry. None if no TTL set. -2 if missing."""
        with self._lock:
            if self._purge_if_expired(key):
                return -2
            if key not in self._data:
                return -2
            exp = self._expiry.get(key)
            if exp is None:
                return -1
            return max(0.0, exp - time.time())

    def keys(self) -> list[str]:
        with self._lock:
            expired = [k for k in self._expiry if self._is_expired(k)]
            for k in expired:
                self._data.pop(k, None)
                self._expiry.pop(k, None)
            return list(self._data.keys())

    def flush(self) -> None:
        with self._lock:
            self._data.clear()
            self._expiry.clear()

    def stats(self) -> dict:
        with self._lock:
            return {
                "keys": len(self._data),
                "max_keys": self.max_keys,
                "hits": self._hits,
                "misses": self._misses,
                "evictions": self._evictions,
                "expirations": self._expirations,
            }

    def close(self):
        self._stop_event.set()
        self._sweeper.join(timeout=1)
