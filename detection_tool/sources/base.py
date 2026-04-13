from __future__ import annotations

import gzip
import json
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class FetchResult:
    url: str
    status: int
    headers: dict[str, str]
    body: bytes


def fetch_bytes(
    url: str,
    *,
    headers: dict[str, str] | None = None,
    timeout_seconds: float = 15.0,
) -> FetchResult:
    req_headers = {
        "User-Agent": "DetectionTool/0.1 (+https://local)",
        "Accept": "*/*",
        "Accept-Encoding": "gzip",
    }
    if headers:
        req_headers.update(headers)
    request = urllib.request.Request(url, headers=req_headers, method="GET")
    try:
        with urllib.request.urlopen(request, timeout=timeout_seconds) as resp:
            status = getattr(resp, "status", 200)
            resp_headers = {k.lower(): v for k, v in resp.headers.items()}
            body = resp.read()
    except urllib.error.HTTPError as e:
        body = e.read() if hasattr(e, "read") else b""
        raise RuntimeError(f"HTTP error {e.code} fetching {url}: {body[:200]!r}") from e
    except Exception as e:
        raise RuntimeError(f"Failed fetching {url}: {e}") from e

    if resp_headers.get("content-encoding", "").lower().startswith("gzip"):
        try:
            body = gzip.decompress(body)
        except Exception:
            pass

    return FetchResult(url=url, status=int(status), headers=resp_headers, body=body)


def parse_json_bytes(body: bytes) -> Any:
    try:
        text = body.decode("utf-8", errors="replace")
        return json.loads(text)
    except Exception as e:
        raise RuntimeError(f"Failed to parse JSON: {e}") from e

