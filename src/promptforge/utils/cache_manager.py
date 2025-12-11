"""Cache manager for optimizing frequent database queries."""

from typing import Dict, List, Optional, Any, Callable
from functools import wraps
from time import time


class CacheEntry:
    """Cache entry with timestamp and data."""

    def __init__(self, data: Any, ttl: Optional[float] = None):
        self.data = data
        self.timestamp = time()
        self.ttl = ttl  # Time to live in seconds

    def is_expired(self) -> bool:
        """Check if cache entry has expired."""
        if self.ttl is None:
            return False
        return (time() - self.timestamp) > self.ttl


class CacheManager:
    """Manages cached data with TTL support.

    Provides a simple caching layer to reduce unnecessary database queries.
    """

    def __init__(self, default_ttl: float = 60.0):
        """Initialize cache manager.

        Args:
            default_ttl: Default time-to-live for cache entries in seconds
        """
        self._cache: Dict[str, CacheEntry] = {}
        self._default_ttl = default_ttl

    def get(self, key: str) -> Optional[Any]:
        """Get cached value by key.

        Args:
            key: Cache key

        Returns:
            Cached value if exists and not expired, None otherwise
        """
        entry = self._cache.get(key)
        if entry is None:
            return None

        if entry.is_expired():
            del self._cache[key]
            return None

        return entry.data

    def set(self, key: str, value: Any, ttl: Optional[float] = None):
        """Set cached value with optional TTL.

        Args:
            key: Cache key
            value: Value to cache
            ttl: Time-to-live in seconds (uses default if None)
        """
        if ttl is None:
            ttl = self._default_ttl
        self._cache[key] = CacheEntry(value, ttl)

    def invalidate(self, key: str):
        """Invalidate a specific cache entry.

        Args:
            key: Cache key to invalidate
        """
        self._cache.pop(key, None)

    def invalidate_pattern(self, pattern: str):
        """Invalidate all cache entries matching pattern.

        Args:
            pattern: String pattern to match (simple prefix/suffix matching)
        """
        keys_to_remove = [key for key in self._cache.keys() if pattern in key]
        for key in keys_to_remove:
            del self._cache[key]

    def clear(self):
        """Clear all cache entries."""
        self._cache.clear()

    def cleanup_expired(self):
        """Remove all expired cache entries."""
        expired_keys = [key for key, entry in self._cache.items() if entry.is_expired()]
        for key in expired_keys:
            del self._cache[key]


def cached(
    cache_manager: CacheManager,
    key_func: Optional[Callable] = None,
    ttl: Optional[float] = None,
):
    """Decorator for caching function results.

    Args:
        cache_manager: CacheManager instance to use
        key_func: Function to generate cache key from args (uses str(args) if None)
        ttl: Cache entry time-to-live

    Example:
        @cached(cache_manager, key_func=lambda self, id: f"prompt_{id}")
        def get_prompt(self, id: int):
            return self.repo.get(id)
    """

    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            # Generate cache key
            if key_func:
                cache_key = key_func(*args, **kwargs)
            else:
                cache_key = f"{func.__name__}_{str(args)}_{str(kwargs)}"

            # Try to get from cache
            cached_result = cache_manager.get(cache_key)
            if cached_result is not None:
                return cached_result

            # Execute function and cache result
            result = func(*args, **kwargs)
            cache_manager.set(cache_key, result, ttl)
            return result

        return wrapper

    return decorator


class QueryBatchManager:
    """Manages batch query operations to reduce database roundtrips."""

    def __init__(self):
        self._batch_queries: Dict[str, List[Any]] = {}

    def add_query(self, query_type: str, query_id: Any):
        """Add a query to the batch.

        Args:
            query_type: Type of query (e.g., "prompt", "group", "tag")
            query_id: ID to query
        """
        if query_type not in self._batch_queries:
            self._batch_queries[query_type] = []

        if query_id not in self._batch_queries[query_type]:
            self._batch_queries[query_type].append(query_id)

    def execute_batch(
        self, query_type: str, executor: Callable[[List[Any]], Dict[Any, Any]]
    ) -> Dict[Any, Any]:
        """Execute batched queries of a specific type.

        Args:
            query_type: Type of queries to execute
            executor: Function that takes list of IDs and returns dict of ID->result

        Returns:
            Dictionary mapping query IDs to results
        """
        ids = self._batch_queries.pop(query_type, [])
        if not ids:
            return {}

        return executor(ids)

    def clear(self):
        """Clear all batched queries."""
        self._batch_queries.clear()
