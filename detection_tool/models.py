from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any


@dataclass(frozen=True)
class SourceConfig:
    id: str
    type: str  # "rss" | "http_json"
    url: str
    category: str = "Unknown"
    location: str = "Unknown"
    headers: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class RawItem:
    source_id: str
    category: str
    source_location: str
    title: str
    url: str | None
    published_at: datetime | None
    summary: str | None = None


@dataclass(frozen=True)
class IntelligenceEvent:
    event: str
    category: str
    location: str
    timestamp: str
    confidence_score: str
    summary: str
    key_entities: list[str]
    risk_level: str
    recommended_action: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "event": self.event,
            "category": self.category,
            "location": self.location,
            "timestamp": self.timestamp,
            "confidence_score": self.confidence_score,
            "summary": self.summary,
            "key_entities": list(self.key_entities),
            "risk_level": self.risk_level,
            "recommended_action": self.recommended_action,
        }

