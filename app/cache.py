"""Home-page cache invalidation.

Any write to an entry or banner must invalidate the cached home page for the
affected organization. The cache namespace is:

    mini:home:{org_id}:{site_id}:v{version}   rendered home page snapshot
    mini:homever:{org_id}:{site_id}           monotonic version counter

On every write we:

1. `INCR` the version counter so a keyed snapshot for a stale version can never
   be served again,
2. `SCAN` + `DEL` every `mini:home:{org_id}:*` key so a reader that caches
   under a fixed key is also cleared,
3. re-read the counter after the scan and repeat step 2 while it moved: a key
   created by a concurrent writer in the middle of the scan would otherwise
   survive. The repeat is bounded to `MAX_SCAN_ROUNDS` passes, so a hot tenant
   cannot turn one invalidation into an unbounded loop; the worst case is one
   extra pass, and the bumped version already makes stale keyed snapshots
   unreachable - the retry only closes the fixed-key window.

The implementation works against any object exposing `incr`, `get`,
`scan_iter` and `delete` - a real `redis.Redis` client in production and an
in-memory fake in tests - which keeps the invalidation logic identical in both
paths.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from uuid import UUID

# Upper bound on scan passes per invalidation (see the module docstring).
MAX_SCAN_ROUNDS = 3


def version_key(org_id: UUID, site_id: UUID) -> str:
    return f"mini:homever:{org_id}:{site_id}"


def org_pattern(org_id: UUID) -> str:
    return f"mini:home:{org_id}:*"


def page_key(org_id: UUID, site_id: UUID, version: int) -> str:
    return f"mini:home:{org_id}:{site_id}:v{version}"


def _as_int(value) -> int:
    """Decode a counter value returned by redis (bytes) or by a fake (str)."""
    if value is None:
        return 0
    if isinstance(value, bytes):
        value = value.decode()
    return int(value)


@dataclass
class Invalidation:
    """Result of invalidating the home cache for one tenant slice."""

    version: int
    deleted_keys: list[str] = field(default_factory=list)
    rounds: int = 1


class HomeCache:
    """Invalidation helper bound to a redis-like client."""

    def __init__(self, client):
        self.client = client

    def invalidate(self, org_id: UUID, site_id: UUID) -> Invalidation:
        """Bump the version counter and delete every org home-page key.

        The scan repeats while the version counter moves during the pass, so a
        key that a concurrent writer creates mid-scan is deleted by the next
        pass. At most ``MAX_SCAN_ROUNDS`` passes run: the bump already makes
        versioned snapshots unreachable, so a straggler costs one extra pass,
        never an unbounded loop.
        """
        counter = version_key(org_id, site_id)
        version = int(self.client.incr(counter))
        deleted: list[str] = []
        rounds = 0
        while rounds < MAX_SCAN_ROUNDS:
            rounds += 1
            before = _as_int(self.client.get(counter))
            for key in list(self.client.scan_iter(match=org_pattern(org_id))):
                key_str = key.decode() if isinstance(key, bytes) else str(key)
                self.client.delete(key)
                deleted.append(key_str)
            if _as_int(self.client.get(counter)) == before:
                break
        return Invalidation(version=version, deleted_keys=deleted, rounds=rounds)
