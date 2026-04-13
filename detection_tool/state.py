from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path


@dataclass
class EngineState:
    # item_id -> iso timestamp first seen
    seen: dict[str, str]

    @staticmethod
    def empty() -> "EngineState":
        return EngineState(seen={})


def _now_utc() -> datetime:
    return datetime.now(timezone.utc)


def load_state(path: str | Path) -> EngineState:
    p = Path(path)
    if not p.exists():
        return EngineState.empty()
    try:
        raw = json.loads(p.read_text(encoding="utf-8"))
        seen = raw.get("seen") if isinstance(raw, dict) else {}
        if not isinstance(seen, dict):
            seen = {}
        seen_str = {str(k): str(v) for k, v in seen.items()}
        return EngineState(seen=seen_str)
    except Exception:
        return EngineState.empty()


def save_state(path: str | Path, state: EngineState) -> None:
    p = Path(path)
    p.write_text(json.dumps({"seen": state.seen}, ensure_ascii=False, indent=2), encoding="utf-8")


def prune_state(state: EngineState, *, window_minutes: int) -> None:
    cutoff = _now_utc() - timedelta(minutes=window_minutes)
    to_delete: list[str] = []
    for item_id, iso_ts in state.seen.items():
        try:
            dt = datetime.fromisoformat(iso_ts)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            if dt < cutoff:
                to_delete.append(item_id)
        except Exception:
            to_delete.append(item_id)
    for k in to_delete:
        state.seen.pop(k, None)

