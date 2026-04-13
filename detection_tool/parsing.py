from __future__ import annotations

import html
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime


_TAG_RE = re.compile(r"<[^>]+>")
_RSS_ELLIPSIS_RE = re.compile(r"\[\s*(?:\.\.\.|…)\s*\]")


def strip_html(text: str) -> str:
    text = _TAG_RE.sub("", text)
    text = html.unescape(text)
    text = _RSS_ELLIPSIS_RE.sub("", text)
    return " ".join(text.split()).strip()


def parse_rfc2822_or_iso(dt_text: str) -> datetime | None:
    dt_text = dt_text.strip()
    if not dt_text:
        return None
    try:
        dt = parsedate_to_datetime(dt_text)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except Exception:
        pass
    for fmt in (
        "%Y-%m-%dT%H:%M:%S%z",
        "%Y-%m-%dT%H:%M:%S.%f%z",
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%d %H:%M:%S",
    ):
        try:
            dt = datetime.strptime(dt_text, fmt)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt
        except Exception:
            continue
    return None


def xml_text(el: ET.Element | None) -> str | None:
    if el is None:
        return None
    if el.text is None:
        return None
    text = el.text.strip()
    return text or None


def xml_find_text(node: ET.Element, paths: list[str], namespaces: dict[str, str] | None = None) -> str | None:
    for path in paths:
        found = node.find(path, namespaces=namespaces)
        text = xml_text(found)
        if text:
            return text
    return None


def parse_rss_or_atom(xml_bytes: bytes) -> list[dict[str, str | None]]:
    root = ET.fromstring(xml_bytes)

    namespaces: dict[str, str] = {}
    # Best-effort: ElementTree expands tags like {ns}tag; we also accept common prefixes.
    namespaces["atom"] = "http://www.w3.org/2005/Atom"
    namespaces["dc"] = "http://purl.org/dc/elements/1.1/"

    items: list[ET.Element] = []
    if root.tag.endswith("rss") or root.find("channel") is not None:
        channel = root.find("channel")
        if channel is None:
            channel = root
        items = list(channel.findall("item"))
    elif root.tag.endswith("feed") or root.tag.endswith("Feed"):
        items = list(root.findall("atom:entry", namespaces=namespaces)) or list(root.findall("entry"))
    else:
        items = list(root.findall(".//item"))
        if not items:
            items = list(root.findall(".//atom:entry", namespaces=namespaces))

    out: list[dict[str, str | None]] = []
    for item in items:
        title = xml_find_text(item, ["title", "atom:title"], namespaces=namespaces)
        link = None
        link_el = item.find("link")
        if link_el is not None and link_el.get("href"):
            link = link_el.get("href")
        else:
            link = xml_find_text(item, ["link", "atom:link"], namespaces=namespaces)

        summary = xml_find_text(
            item,
            ["description", "summary", "atom:summary", "content", "atom:content"],
            namespaces=namespaces,
        )
        if summary:
            summary = strip_html(summary)

        published = xml_find_text(
            item,
            ["pubDate", "published", "atom:published", "updated", "atom:updated", "dc:date"],
            namespaces=namespaces,
        )
        out.append({"title": title, "url": link, "summary": summary, "published": published})

    return out
