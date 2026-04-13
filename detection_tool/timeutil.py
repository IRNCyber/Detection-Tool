from __future__ import annotations

from datetime import datetime, timezone


def isoformat_now_local() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def to_iso(dt: datetime) -> str:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone().isoformat(timespec="seconds")

