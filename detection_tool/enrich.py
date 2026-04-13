from __future__ import annotations

import json
import urllib.parse
import urllib.request
from dataclasses import dataclass
from functools import lru_cache


@dataclass(frozen=True)
class WikiSummary:
    title: str
    extract: str
    url: str | None


@lru_cache(maxsize=128)
def wiki_summary(term: str, *, timeout_seconds: float = 8.0) -> WikiSummary | None:
    term = (term or "").strip()
    if not term:
        return None

    # Wikipedia REST API summary endpoint
    encoded = urllib.parse.quote(term.replace(" ", "_"))
    url = f"https://en.wikipedia.org/api/rest_v1/page/summary/{encoded}"
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "DetectionTool/0.1 (local)", "Accept": "application/json"},
        method="GET",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout_seconds) as resp:
            body = resp.read().decode("utf-8", errors="replace")
    except Exception:
        return None

    try:
        payload = json.loads(body)
    except Exception:
        return None

    title = str(payload.get("title") or term)
    extract = str(payload.get("extract") or "").strip()
    content_urls = payload.get("content_urls") if isinstance(payload, dict) else None
    page_url = None
    if isinstance(content_urls, dict):
        desktop = content_urls.get("desktop")
        if isinstance(desktop, dict) and desktop.get("page"):
            page_url = str(desktop.get("page"))

    if not extract:
        return None
    return WikiSummary(title=title, extract=extract, url=page_url)
