from __future__ import annotations

import re


_CVE_RE = re.compile(r"\bCVE-\d{4}-\d{4,7}\b", re.IGNORECASE)
_IP_RE = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
_HANDLE_RE = re.compile(r"(?<!\w)@[A-Za-z0-9_]{2,32}\b")
_HASHTAG_RE = re.compile(r"(?<!\w)#[A-Za-z0-9_]{2,64}\b")
_ORG_RE = re.compile(r"\b[A-Z][A-Za-z0-9&.-]{1,}\b")


def extract_entities(text: str, *, max_entities: int = 8) -> list[str]:
    if not text:
        return []

    candidates: list[str] = []
    for regex in (_CVE_RE, _IP_RE, _HANDLE_RE, _HASHTAG_RE):
        candidates.extend(m.group(0) for m in regex.finditer(text))

    # Best-effort "named things": capitalized words / acronyms.
    org_hits = [m.group(0) for m in _ORG_RE.finditer(text)]
    for h in org_hits:
        if h.lower() in {"the", "and", "for", "with", "from", "this", "that"}:
            continue
        if len(h) <= 2 and not h.isupper():
            continue
        candidates.append(h)

    seen: set[str] = set()
    out: list[str] = []
    for c in candidates:
        key = c.lower()
        if key in seen:
            continue
        seen.add(key)
        out.append(c)
        if len(out) >= max_entities:
            break
    return out

