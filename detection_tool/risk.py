from __future__ import annotations

from dataclasses import dataclass


_RISK_ORDER = {"Low": 0, "Medium": 1, "High": 2, "Critical": 3}


def clamp_risk_level(level: str) -> str:
    if level in _RISK_ORDER:
        return level
    return "Low"


def risk_at_least(level: str, minimum: str) -> bool:
    return _RISK_ORDER.get(level, 0) >= _RISK_ORDER.get(minimum, 2)


@dataclass(frozen=True)
class RiskAssessment:
    risk_level: str
    confidence_percent: int

    def confidence_str(self) -> str:
        pct = max(0, min(100, int(self.confidence_percent)))
        return f"{pct}%"

