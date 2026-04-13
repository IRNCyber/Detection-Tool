from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache


@dataclass(frozen=True)
class GoogleSearchTop:
    title: str
    snippet: str
    url: str


def _get_env(name: str) -> str | None:
    v = os.environ.get(name)
    v = v.strip() if v else None
    return v or None


@lru_cache(maxsize=128)
def google_custom_search_top(query: str, *, timeout_seconds: float = 8.0) -> GoogleSearchTop | None:
    """
    Uses Google's official Custom Search JSON API via google-api-python-client.

    Required env vars:
      - GOOGLE_API_KEY
      - GOOGLE_CSE_ID
    """
    query = (query or "").strip()
    if not query:
        return None

    api_key = _get_env("GOOGLE_API_KEY")
    cse_id = _get_env("GOOGLE_CSE_ID")
    if not api_key or not cse_id:
        return None

    try:
        from googleapiclient.discovery import build  # type: ignore
    except Exception:
        return None

    # cache_discovery=False avoids writing discovery docs to disk in some environments.
    service = build("customsearch", "v1", developerKey=api_key, cache_discovery=False)
    req = service.cse().list(q=query, cx=cse_id, num=1)
    # Note: google-api-python-client doesn't expose a simple per-request timeout here; rely on system defaults.
    try:
        resp = req.execute()
    except Exception:
        # Common failures: invalid API key, CSE misconfig, quota issues, network hiccups.
        return None
    items = resp.get("items") if isinstance(resp, dict) else None
    if not isinstance(items, list) or not items:
        return None

    it = items[0] if isinstance(items[0], dict) else {}
    title = str(it.get("title") or query)
    snippet = str(it.get("snippet") or "").strip()
    url = str(it.get("link") or "").strip()
    if not url:
        return None
    return GoogleSearchTop(title=title, snippet=snippet, url=url)


def google_custom_search_enrich(term: str) -> dict[str, str] | None:
    top = google_custom_search_top(term)
    if not top:
        return None
    return {"title": top.title, "extract": top.snippet, "url": top.url}
