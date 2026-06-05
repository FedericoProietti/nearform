import json
import os
from typing import Any

import redis


BOOK_LIST_CACHE_PREFIX = "books:list:"
BOOK_CACHE_PREFIX = "book:"
TOP_SEARCHES_KEY = "analytics:top-searches"


def get_redis_client() -> redis.Redis:
    """Create a Redis client using environment-based connection settings."""
    return redis.Redis(
        host=os.getenv("REDIS_HOST", "127.0.0.1"),
        port=int(os.getenv("REDIS_PORT", "6379")),
        db=int(os.getenv("REDIS_DB", "0")),
        socket_timeout=1,
        decode_responses=True,
    )


def get_json(client: redis.Redis, key: str) -> Any | None:
    """Read a JSON value from Redis and deserialize it, or return None on cache miss."""
    value = client.get(key)
    if value is None:
        return None
    if isinstance(value, bytes | bytearray):
        value = value.decode("utf-8")
    if not isinstance(value, str):
        raise TypeError(
            f"Expected Redis value for {key!r} to be str or bytes, "
            f"got {type(value).__name__}"
        )
    return json.loads(value)


def set_json(client: redis.Redis, key: str, value: Any, ttl_seconds: int = 60) -> None:
    """Serialize a value as JSON and store it in Redis with a TTL."""
    client.setex(key, ttl_seconds, json.dumps(value, default=str))


def book_cache_key(book_id: int) -> str:
    """Build the Redis cache key for a single book."""
    return f"{BOOK_CACHE_PREFIX}{book_id}"


def list_cache_key(
    search: str | None = None,
    genre: str | None = None,
    status: str | None = None,
) -> str:
    """Build the Redis cache key for a filtered book list."""
    search_value = search or ""
    genre_value = genre or ""
    status_value = status or ""
    return (
        f"{BOOK_LIST_CACHE_PREFIX}"
        f"search={search_value}:genre={genre_value}:status={status_value}"
    )


def invalidate_book(client: redis.Redis, book_id: int) -> None:
    """Remove one book cache entry and invalidate all cached book lists."""
    client.delete(book_cache_key(book_id))
    invalidate_book_lists(client)


def invalidate_book_lists(client: redis.Redis) -> None:
    """Remove all cached book list entries."""
    for key in client.scan_iter(f"{BOOK_LIST_CACHE_PREFIX}*"):
        client.delete(key)


def track_search(client: redis.Redis, search: str | None) -> None:
    """Record a search term in Redis analytics when a term is provided."""
    if search:
        client.zincrby(TOP_SEARCHES_KEY, 1, search.casefold())


def top_searches(client: redis.Redis, limit: int = 10) -> list[dict[str, int | str]]:
    """Return the most frequent search terms and their counts."""
    values = client.zrevrange(TOP_SEARCHES_KEY, 0, limit - 1, withscores=True)
    return [{"term": term, "count": int(score)} for term, score in values]
