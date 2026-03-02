"""LRU model cache with memory management and TTL eviction.

Keeps loaded model sessions in memory to avoid redundant deserialization.
Supports size-based eviction (max memory) and time-based TTL.
"""
import threading
import time
from collections import OrderedDict
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

import structlog

from app.config import settings

logger = structlog.get_logger(__name__)


@dataclass
class CacheEntry:
    """Metadata for a single cached model."""
    key: str
    session: Any  # InferenceSession
    size_bytes: int
    created_at: float = field(default_factory=time.time)
    last_accessed_at: float = field(default_factory=time.time)
    access_count: int = 0

    @property
    def age_seconds(self) -> float:
        return time.time() - self.created_at

    @property
    def idle_seconds(self) -> float:
        return time.time() - self.last_accessed_at

    def touch(self) -> None:
        """Update access time and count."""
        self.last_accessed_at = time.time()
        self.access_count += 1


class ModelCache:
    """Thread-safe LRU cache for loaded model sessions.

    Eviction policy:
    1. TTL-based: entries older than ``ttl_seconds`` are evicted on access.
    2. Size-based: when total memory exceeds ``max_size_bytes``, the least
       recently used entry is evicted.

    Args:
        max_size_mb: Maximum cache size in megabytes.
        ttl_seconds: Time-to-live for cache entries.
    """

    def __init__(
        self,
        max_size_mb: int = settings.MODEL_CACHE_MAX_SIZE_MB,
        ttl_seconds: int = settings.MODEL_CACHE_TTL_SECONDS,
    ):
        self._max_size_bytes = max_size_mb * 1024 * 1024
        self._ttl_seconds = ttl_seconds
        self._entries: OrderedDict[str, CacheEntry] = OrderedDict()
        self._current_size_bytes = 0
        self._lock = threading.Lock()
        self._hit_count = 0
        self._miss_count = 0

    @property
    def size_bytes(self) -> int:
        return self._current_size_bytes

    @property
    def size_mb(self) -> float:
        return self._current_size_bytes / (1024 * 1024)

    @property
    def entry_count(self) -> int:
        return len(self._entries)

    @property
    def hit_rate(self) -> float:
        total = self._hit_count + self._miss_count
        return self._hit_count / total if total > 0 else 0.0

    def get(self, key: str) -> Optional[Any]:
        """Retrieve a model session from cache.

        Returns None if not found or expired. Moves accessed entry to end (LRU).
        """
        with self._lock:
            self._evict_expired()

            if key not in self._entries:
                self._miss_count += 1
                return None

            entry = self._entries[key]

            # Check TTL
            if entry.age_seconds > self._ttl_seconds:
                self._remove_entry(key)
                self._miss_count += 1
                return None

            # Move to end (most recently used)
            self._entries.move_to_end(key)
            entry.touch()
            self._hit_count += 1

            return entry.session

    def put(self, key: str, session: Any, size_bytes: int = 0) -> None:
        """Add or update a model session in the cache.

        If the cache would exceed max size, evicts LRU entries first.
        """
        with self._lock:
            # Remove existing entry if updating
            if key in self._entries:
                self._remove_entry(key)

            # Evict until we have room
            while (
                self._current_size_bytes + size_bytes > self._max_size_bytes
                and self._entries
            ):
                self._evict_lru()

            entry = CacheEntry(
                key=key,
                session=session,
                size_bytes=size_bytes,
            )
            self._entries[key] = entry
            self._current_size_bytes += size_bytes

            logger.debug(
                "Cache put",
                key=key,
                size_mb=round(size_bytes / (1024 * 1024), 2),
                total_mb=round(self.size_mb, 2),
                entries=self.entry_count,
            )

    def remove(self, key: str) -> bool:
        """Remove a specific entry from the cache."""
        with self._lock:
            if key in self._entries:
                self._remove_entry(key)
                return True
            return False

    def clear(self) -> int:
        """Clear the entire cache. Returns number of evicted entries."""
        with self._lock:
            count = len(self._entries)
            self._entries.clear()
            self._current_size_bytes = 0
            return count

    def list_entries(self) -> List[Dict[str, Any]]:
        """List all cached model entries with metadata."""
        with self._lock:
            return [
                {
                    "key": entry.key,
                    "size_mb": round(entry.size_bytes / (1024 * 1024), 2),
                    "age_seconds": round(entry.age_seconds, 1),
                    "idle_seconds": round(entry.idle_seconds, 1),
                    "access_count": entry.access_count,
                }
                for entry in self._entries.values()
            ]

    def get_stats(self) -> Dict[str, Any]:
        """Get cache statistics."""
        with self._lock:
            return {
                "entry_count": self.entry_count,
                "total_size_mb": round(self.size_mb, 2),
                "max_size_mb": round(self._max_size_bytes / (1024 * 1024), 2),
                "utilization_pct": round(
                    self._current_size_bytes / max(self._max_size_bytes, 1) * 100, 1
                ),
                "hit_count": self._hit_count,
                "miss_count": self._miss_count,
                "hit_rate": round(self.hit_rate, 4),
                "ttl_seconds": self._ttl_seconds,
            }

    def _evict_lru(self) -> Optional[str]:
        """Evict the least recently used entry. Returns evicted key or None."""
        if not self._entries:
            return None

        # First item in OrderedDict is the LRU
        key, entry = next(iter(self._entries.items()))
        self._remove_entry(key)
        logger.info("Cache LRU eviction", key=key, size_mb=round(entry.size_bytes / (1024 * 1024), 2))
        return key

    def _evict_expired(self) -> int:
        """Evict all entries that have exceeded TTL. Returns count evicted."""
        expired_keys = [
            key for key, entry in self._entries.items()
            if entry.age_seconds > self._ttl_seconds
        ]
        for key in expired_keys:
            self._remove_entry(key)
            logger.debug("Cache TTL eviction", key=key)
        return len(expired_keys)

    def _remove_entry(self, key: str) -> None:
        """Remove an entry and update size tracking."""
        if key in self._entries:
            entry = self._entries.pop(key)
            self._current_size_bytes -= entry.size_bytes
            self._current_size_bytes = max(0, self._current_size_bytes)


# Module-level singleton
_cache: Optional[ModelCache] = None


def get_model_cache() -> ModelCache:
    """Get or create the global ModelCache instance."""
    global _cache
    if _cache is None:
        _cache = ModelCache()
    return _cache
