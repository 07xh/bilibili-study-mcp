"""Small process-local TTL/LRU cache; never shared between service instances."""
from __future__ import annotations
from collections import OrderedDict
from threading import RLock
from time import monotonic
import math

_MISSING = object()

class TTLCache:
    def __init__(self, max_entries=128, ttl_seconds=30):
        if type(max_entries) is not int or max_entries < 1:
            raise ValueError("max_entries must be positive")
        if type(ttl_seconds) not in (int, float) or not math.isfinite(ttl_seconds) or ttl_seconds <= 0:
            raise ValueError("ttl_seconds must be finite and positive")
        self.max_entries = max_entries
        self.ttl_seconds = float(ttl_seconds)
        self._items = OrderedDict()
        self._lock = RLock()
        self.hits = 0
        self.misses = 0

    def get(self, key, default=None):
        now = monotonic()
        with self._lock:
            item = self._items.get(key, _MISSING)
            if item is _MISSING:
                self.misses += 1
                return default
            expires, value = item
            if expires <= now:
                del self._items[key]
                self.misses += 1
                return default
            self._items.move_to_end(key)
            self.hits += 1
            return value

    def _purge_expired(self, now):
        expired = [key for key, (expires, _) in self._items.items() if expires <= now]
        for key in expired:
            del self._items[key]

    def set(self, key, value, ttl_seconds=None):
        ttl = self.ttl_seconds if ttl_seconds is None else float(ttl_seconds)
        if not math.isfinite(ttl) or ttl <= 0:
            return
        with self._lock:
            now = monotonic()
            self._purge_expired(now)
            self._items[key] = (now + ttl, value)
            self._items.move_to_end(key)
            while len(self._items) > self.max_entries:
                self._items.popitem(last=False)

    def clear(self):
        with self._lock:
            self._items.clear()

    def stats(self):
        now = monotonic()
        with self._lock:
            expired = [key for key, (expires, _) in self._items.items() if expires <= now]
            for key in expired:
                del self._items[key]
            return {"entries": len(self._items), "max_entries": self.max_entries,
                    "hits": self.hits, "misses": self.misses}
