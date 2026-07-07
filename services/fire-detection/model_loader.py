"""
Fire/smoke model acquisition.

Resolves a usable model file with this precedence:
  1. A local file already at FIRE_MODEL_PATH  -> use it.
  2. FIRE_MODEL_URL set and file absent       -> download it to FIRE_MODEL_PATH.
  3. Neither                                  -> return None (service runs inert).

Download is best-effort: a dead/unreachable URL logs a clear instruction and
returns None rather than crashing — the service then idles safely until a model
is provided (drop a .pt at FIRE_MODEL_PATH, or set FIRE_MODEL_URL).
"""
from __future__ import annotations

import logging
import pathlib
import urllib.request
from typing import Optional

from config import ModelConfig

logger = logging.getLogger("model_loader")

_HELP = (
    "No fire/smoke model available. Provide one of:\n"
    "  * place a YOLOv8 fire/smoke .pt at FIRE_MODEL_PATH, or\n"
    "  * set FIRE_MODEL_URL to a direct download link.\n"
    "Recommended: a 2-class Ultralytics YOLOv8 fire/smoke model (0=fire, 1=smoke). "
    "See README.md for vetted sources. Running INERT until then."
)


def resolve_model(cfg: ModelConfig) -> Optional[str]:
    path = pathlib.Path(cfg.model_path)
    if path.exists() and path.stat().st_size > 0:
        logger.info("Using fire/smoke model at %s", path)
        return str(path)

    if cfg.model_url:
        path.parent.mkdir(parents=True, exist_ok=True)
        logger.info("Downloading fire/smoke model: %s -> %s", cfg.model_url, path)
        try:
            urllib.request.urlretrieve(cfg.model_url, str(path))  # noqa: S310
            if path.exists() and path.stat().st_size > 0:
                logger.info("Model downloaded (%d bytes)", path.stat().st_size)
                return str(path)
            logger.warning("Downloaded model is empty; discarding")
            path.unlink(missing_ok=True)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Model download failed: %s", exc)

    logger.warning(_HELP)
    return None
