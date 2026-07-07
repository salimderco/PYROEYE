"""SQLite/SQLAlchemy database setup (V2)."""
from __future__ import annotations

import logging

from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.orm import declarative_base, sessionmaker

from config import settings

log = logging.getLogger("database")

_is_sqlite = settings.database_url.startswith("sqlite")
connect_args = (
    # check_same_thread=False: sessions are used across the FastAPI threadpool,
    # the MQTT callback thread and the fire-safety health thread.
    # timeout=30: block up to 30s for the write lock instead of raising
    # "database is locked" immediately under concurrent writes.
    {"check_same_thread": False, "timeout": 30}
    if _is_sqlite
    else {}
)

engine = create_engine(
    settings.database_url, connect_args=connect_args, pool_pre_ping=True
)


# WAL lets readers and a writer proceed concurrently (huge reduction in
# "database is locked" errors); busy_timeout is the belt-and-braces retry window.
# Applied per-connection so it survives pool recycling. No-op for non-SQLite DBs.
if _is_sqlite:
    @event.listens_for(engine, "connect")
    def _set_sqlite_pragmas(dbapi_conn, _record):  # noqa: ANN001
        cur = dbapi_conn.cursor()
        try:
            cur.execute("PRAGMA journal_mode=WAL")
            cur.execute("PRAGMA busy_timeout=30000")
            cur.execute("PRAGMA synchronous=NORMAL")
        finally:
            cur.close()


SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


# Idempotent additive migrations. SQLAlchemy's create_all() creates new tables
# but never alters existing ones, so for already-deployed SQLite DBs we add new
# columns by hand. Each entry: (table, column, "ADD COLUMN" DDL). Safe to run on
# every boot — columns already present are skipped.
_MIGRATIONS = [
    ("events", "critical", "ALTER TABLE events ADD COLUMN critical BOOLEAN DEFAULT 0 NOT NULL"),
    ("cameras", "fire_detection_enabled",
     "ALTER TABLE cameras ADD COLUMN fire_detection_enabled BOOLEAN DEFAULT 1 NOT NULL"),
    ("cameras", "smoke_detection_enabled",
     "ALTER TABLE cameras ADD COLUMN smoke_detection_enabled BOOLEAN DEFAULT 1 NOT NULL"),
    ("cameras", "codec", "ALTER TABLE cameras ADD COLUMN codec VARCHAR(32) DEFAULT ''"),
    ("cameras", "resolution", "ALTER TABLE cameras ADD COLUMN resolution VARCHAR(20) DEFAULT ''"),
    ("cameras", "source_fps", "ALTER TABLE cameras ADD COLUMN source_fps FLOAT DEFAULT 0.0"),
    ("cameras", "bitrate_kbps", "ALTER TABLE cameras ADD COLUMN bitrate_kbps INTEGER DEFAULT 0"),
    ("cameras", "probe_status", "ALTER TABLE cameras ADD COLUMN probe_status VARCHAR(16) DEFAULT 'pending'"),
    ("cameras", "probe_error", "ALTER TABLE cameras ADD COLUMN probe_error TEXT DEFAULT ''"),
]


def run_migrations() -> None:
    """Apply additive column migrations to existing tables (idempotent)."""
    inspector = inspect(engine)
    existing_tables = set(inspector.get_table_names())
    with engine.begin() as conn:
        for table, column, ddl in _MIGRATIONS:
            if table not in existing_tables:
                continue  # create_all() will build it fresh with all columns
            cols = {c["name"] for c in inspector.get_columns(table)}
            if column in cols:
                continue
            log.info("Migrating: adding %s.%s", table, column)
            conn.execute(text(ddl))


def init_db() -> None:
    import models  # noqa: F401  (register tables)
    # Register the isolated Fire Safety subsystem tables too (additive; if the
    # package is absent the core platform still starts normally).
    try:
        import firesafety.models  # noqa: F401
    except Exception:  # noqa: BLE001
        log.warning("Fire Safety models not loaded; subsystem tables skipped")

    Base.metadata.create_all(bind=engine)
    run_migrations()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
