from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any

from detection_tool.models import RawItem, SourceConfig
from detection_tool.parsing import parse_rfc2822_or_iso
from detection_tool.sources.base import fetch_bytes, parse_json_bytes


@dataclass(frozen=True)
class HttpJsonSource:
    config: SourceConfig
    items_path: str = ""  # JSON pointer-like "a.b[0].c" is not supported; keep simple.

    def fetch(self, *, max_items: int = 50) -> list[RawItem]:
        result = fetch_bytes(self.config.url, headers=self.config.headers)
        payload = parse_json_bytes(result.body)

        rows = payload
        if self.items_path:
            for part in self.items_path.split("."):
                if isinstance(rows, dict) and part in rows:
                    rows = rows[part]
                else:
                    rows = []
                    break
        if not isinstance(rows, list):
            rows = []

        items: list[RawItem] = []
        for row in rows[:max_items]:
            if not isinstance(row, dict):
                continue
            title = str(row.get("title") or row.get("name") or "").strip()
            if not title:
                continue
            url = row.get("url") or row.get("link")
            url = str(url).strip() if url else None
            summary = row.get("summary") or row.get("description")
            summary = str(summary).strip() if summary else None

            published_at: datetime | None = None
            for key in ("published_at", "publishedAt", "published", "date", "timestamp", "time"):
                if key in row and row[key]:
                    published_at = parse_rfc2822_or_iso(str(row[key]))
                    if published_at:
                        break

            items.append(
                RawItem(
                    source_id=self.config.id,
                    category=self.config.category,
                    source_location=self.config.location,
                    title=title,
                    url=url,
                    published_at=published_at,
                    summary=summary,
                )
            )
        return items

