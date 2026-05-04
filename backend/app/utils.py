from __future__ import annotations

import json
import logging
import time
from typing import Any

logging.basicConfig(
    level=logging.INFO,
    format="%(message)s",
)


logger = logging.getLogger("funding_fee_dashboard")


def now_ms() -> int:
    return int(time.time() * 1000)


def parse_number(value: Any) -> float | None:
    if value is None or value == "":
        return None
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return None
    return parsed if parsed == parsed else None


def parse_timestamp_ms(value: Any) -> int | None:
    if value is None or value == "":
        return None
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return None
    if parsed <= 0:
        return None
    return int(parsed * 1000) if parsed < 10_000_000_000 else int(parsed)


def log_json(level: int, message: str, **context: Any) -> None:
    logger.log(
        level,
        json.dumps(
            {
                "level": logging.getLevelName(level).lower(),
                "time": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "message": message,
                "context": context,
            },
            ensure_ascii=False,
        ),
    )
