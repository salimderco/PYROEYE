"""
Fire Safety subsystem lifecycle: a background health monitor thread.

Independently of the standalone sensor microservice, the backend marks a sensor
OFFLINE if no reading has been ingested within `sensor_offline_timeout_s`. This
makes offline detection robust even if the sensor microservice itself dies.
"""
from __future__ import annotations

import logging
import threading
from datetime import datetime, timedelta, timezone

from database import SessionLocal

from .config import fs_settings
from .models import Sensor
from .store import set_health

logger = logging.getLogger("firesafety.service")


class FireSafetyService:
    def __init__(self) -> None:
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        if not fs_settings.enable_health_monitor:
            logger.info("Fire-safety health monitor disabled")
            return
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(
            target=self._loop, name="firesafety-health", daemon=True
        )
        self._thread.start()
        logger.info(
            "Fire-safety health monitor started (timeout=%.0fs)",
            fs_settings.sensor_offline_timeout_s,
        )

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=3.0)

    def _loop(self) -> None:
        while not self._stop.wait(fs_settings.health_poll_interval_s):
            try:
                self._sweep()
            except Exception as exc:  # noqa: BLE001
                logger.warning("Health sweep error: %s", exc)

    def _sweep(self) -> None:
        cutoff = datetime.now(timezone.utc) - timedelta(
            seconds=fs_settings.sensor_offline_timeout_s
        )
        db = SessionLocal()
        try:
            stale = (
                db.query(Sensor)
                .filter(Sensor.online.is_(True))
                .filter((Sensor.last_seen.is_(None)) | (Sensor.last_seen < cutoff))
                .all()
            )
            for sensor in stale:
                set_health(db, sensor.sensor_uid, False)
                logger.info("Sensor %s marked OFFLINE (stale)", sensor.sensor_uid)
        finally:
            db.close()


fire_safety = FireSafetyService()
