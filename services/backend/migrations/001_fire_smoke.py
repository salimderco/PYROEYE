"""
Migration 001 — fire & smoke (critical events).

Adds:
  - events.critical                  BOOLEAN DEFAULT 0   (flag fire/smoke events)
  - cameras.fire_detection_enabled   BOOLEAN DEFAULT 1   (per-camera toggle)
  - cameras.smoke_detection_enabled  BOOLEAN DEFAULT 1   (per-camera toggle)

Idempotent: existing columns are skipped, so it is safe to run repeatedly.

The backend also applies these automatically on startup (database.run_migrations),
so you normally do NOT need to run this by hand — it exists for explicit/offline
migration of a SQLite file.

Usage (from services/backend/app so it shares the app's config + DB):
    python ../migrations/001_fire_smoke.py
or point at a DB explicitly:
    DATABASE_URL=sqlite:////app/surveillance.db python ../migrations/001_fire_smoke.py
"""
from __future__ import annotations

import os
import sys

# Make the app package importable whether run from app/ or migrations/.
_APP = os.path.join(os.path.dirname(__file__), "..", "app")
sys.path.insert(0, os.path.abspath(_APP))

from database import run_migrations  # noqa: E402


def main() -> int:
    print("Applying migration 001_fire_smoke ...")
    run_migrations()
    print("Done.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
