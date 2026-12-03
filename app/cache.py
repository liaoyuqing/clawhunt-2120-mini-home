"""Home-page cache invalidation.

Any write to an entry or banner must invalidate the cached home page for the
affected organization. The cache namespace is:

    mini:home:{org_id}:{site_id}:v{version}   rendered home page snapshot
    mini:homever:{org_id}:{site_id}           monotonic version counter

On every write we:

1. `INCR` the version counter so a keyed snapshot for a stale version can never
   be served again,
2. `SCAN` + `DEL` every `mini:home:{org_id}:*` key so a reader that caches
   under a fixed key is also cleared.

The implementation works against any object exposing `incr`, `scan_iter` and
`delete` - a real `redis.Redis` client in production and an in-memory fake in
tests - which keeps the invalidation logic identical in both paths.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from uuid import UUID


def version_key(org_id: UUID, site_id: UUID) -> str:
    return f"mini:homever:{org_id}:{site_id}"


def org_pattern(org_id: UUID) -> str:
    return f"mini:home:{org_id}:*"


def page_key(org_id: UUID, site_id: UUID, version: int) -> str:
    return f"mini:home:{org_id}:{site_id}:v{version}"


@dataclass
class Invalidation:
    """Result of invalidating the home cache for one tenant slice."""

    version: int
    deleted_keys: list[str] = field(default_factory=list)


class HomeCache:
    """Invalidation helper bound to a redis-like client."""

    def __init__(self, client):
        self.client = client

    def invalidate(self, org_id: UUID, site_id: UUID) -> Invalidation:
        """Bump the version counter and delete every org home-page key."""
        version = int(self.client.incr(version_key(org_id, site_id)))
        deleted: list[str] = []
        for key in list(self.client.scan_iter(match=org_pattern(org_id))):
            key_str = key.decode() if isinstance(key, bytes) else str(key)
            self.client.delete(key)
            deleted.append(key_str)
        return Invalidation(version=version, deleted_keys=deleted)
