from __future__ import annotations

import logging
from pathlib import Path

from app.config import get_settings


def setup_logging() -> None:
    settings = get_settings()
    settings.log_dir_path.mkdir(parents=True, exist_ok=True)
    logfile = settings.log_dir_path / "bot.log"

    logging.basicConfig(
        level=getattr(logging, settings.bot_log_level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler(logfile, encoding="utf-8"),
        ],
    )


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(name)
