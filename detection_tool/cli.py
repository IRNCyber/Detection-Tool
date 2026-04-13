from __future__ import annotations

import argparse
from dataclasses import replace
import json
import sys
import time
from pathlib import Path

from detection_tool.config import load_config
from detection_tool.engine import run_once
from detection_tool.risk import clamp_risk_level
from detection_tool.state import load_state, save_state


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="detection-tool")
    p.add_argument("--config", required=True, help="Path to config JSON")
    p.add_argument(
        "--state-path",
        default=None,
        help="Override state path (dedup store). Defaults to config.detection.watch_state_path",
    )
    p.add_argument("--quiet", action="store_true", help="Suppress stderr logs (alerts/errors/watch status)")
    sub = p.add_subparsers(dest="cmd", required=True)

    run_once_p = sub.add_parser("run-once", help="Fetch sources once and emit detections")
    run_once_p.add_argument("--min-risk", default=None, help="Override risk threshold: Low/Medium/High/Critical")

    watch_p = sub.add_parser("watch", help="Continuously poll and emit detections")
    watch_p.add_argument("--interval-seconds", type=int, default=120, help="Polling interval")
    watch_p.add_argument("--min-risk", default=None, help="Override risk threshold: Low/Medium/High/Critical")

    return p


def _emit_detection(event_dict: dict) -> None:
    sys.stdout.write(json.dumps(event_dict, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def _log(msg: str) -> None:
    sys.stderr.write(msg.rstrip() + "\n")
    sys.stderr.flush()


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    app = load_config(args.config)

    if args.cmd in {"run-once", "watch"} and args.min_risk:
        app = replace(app, detection=replace(app.detection, min_risk_for_alert=clamp_risk_level(args.min_risk)))

    state_path = Path(args.state_path or app.detection.watch_state_path)
    state = load_state(state_path)

    def tick() -> None:
        nonlocal state
        result = run_once(app, state=state)
        if not args.quiet:
            for err in result.errors:
                _log(f"[error] {err}")
        for det in result.detections:
            if (not args.quiet) and det.risk_level in {"High", "Critical"}:
                _log(f"[ALERT:{det.risk_level}] {det.event.event}")
            _emit_detection(det.event.to_dict())
        save_state(state_path, state)

    if args.cmd == "run-once":
        tick()
        return 0

    interval = max(10, int(args.interval_seconds))
    if not args.quiet:
        _log(f"[watch] interval={interval}s state={state_path}")
    while True:
        tick()
        time.sleep(interval)


if __name__ == "__main__":
    raise SystemExit(main())
