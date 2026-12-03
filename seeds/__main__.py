"""Seed the eight default entry cells for one tenant slice.

Usage:
    CLAWHUNT_DATABASE_URL=... python -m seeds <org_id> <site_id>
"""
from __future__ import annotations

import sys
import uuid

from app.config import load_settings
from app.db import make_engine, make_session_factory
from seeds.default_entries import seed_default_entries


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print("usage: python -m seeds <org_id> <site_id>", file=sys.stderr)
        return 2
    org_id = uuid.UUID(argv[1])
    site_id = uuid.UUID(argv[2])
    settings = load_settings()
    engine = make_engine(settings.database_url)
    factory = make_session_factory(engine)
    with factory() as session:
        created = seed_default_entries(session, org_id, site_id)
        session.commit()
    print(f"seeded {created} default entries for org={org_id} site={site_id}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
