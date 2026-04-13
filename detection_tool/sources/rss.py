from __future__ import annotations

from dataclasses import dataclass

from detection_tool.models import RawItem, SourceConfig
from detection_tool.parsing import parse_rfc2822_or_iso, parse_rss_or_atom
from detection_tool.sources.base import fetch_bytes


@dataclass(frozen=True)
class RssSource:
    config: SourceConfig

    def fetch(self, *, max_items: int = 50) -> list[RawItem]:
        result = fetch_bytes(self.config.url, headers=self.config.headers)
        parsed = parse_rss_or_atom(result.body)
        items: list[RawItem] = []
        for row in parsed[:max_items]:
            title = (row.get("title") or "").strip()
            if not title:
                continue
            published = parse_rfc2822_or_iso((row.get("published") or "").strip()) if row.get("published") else None
            items.append(
                RawItem(
                    source_id=self.config.id,
                    category=self.config.category,
                    source_location=self.config.location,
                    title=title,
                    url=row.get("url"),
                    published_at=published,
                    summary=row.get("summary"),
                )
            )
        return items

