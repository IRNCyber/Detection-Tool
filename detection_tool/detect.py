from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from datetime import datetime, timezone

from detection_tool.entities import extract_entities
from detection_tool.models import IntelligenceEvent, RawItem
from detection_tool.risk import RiskAssessment
from detection_tool.similarity import jaccard
from detection_tool.timeutil import isoformat_now_local, to_iso


_SECURITY_HIGH = re.compile(
    r"\b(ransomware|breach|data leak|exploit|0day|zero[- ]day|malware|botnet|phishing|ddos)\b",
    re.IGNORECASE,
)
_SECURITY_MED = re.compile(r"\b(vulnerability|cve-|patch|advisory|intrusion|attack)\b", re.IGNORECASE)
_FIN_HIGH = re.compile(r"\b(bankrupt|default|fraud|sanction|collapsed|halted trading)\b", re.IGNORECASE)
_DISASTER_HIGH = re.compile(r"\b(earthquake|wildfire|tsunami|explosion|shooting|blast)\b", re.IGNORECASE)


@dataclass(frozen=True)
class Detection:
    item_ids: list[str]
    event: IntelligenceEvent
    risk_level: str
    confidence_percent: int


def _item_id(item: RawItem) -> str:
    h = hashlib.sha256()
    h.update(item.source_id.encode("utf-8", errors="ignore"))
    h.update(b"\n")
    h.update((item.title or "").encode("utf-8", errors="ignore"))
    h.update(b"\n")
    h.update((item.url or "").encode("utf-8", errors="ignore"))
    return h.hexdigest()


def group_corroborations(items: list[RawItem], *, similarity_threshold: float = 0.6) -> list[list[RawItem]]:
    groups: list[list[RawItem]] = []
    for item in items:
        placed = False
        for g in groups:
            if jaccard(item.title, g[0].title) >= similarity_threshold:
                g.append(item)
                placed = True
                break
        if not placed:
            groups.append([item])
    return groups


def assess_risk(items: list[RawItem]) -> RiskAssessment:
    text = " ".join(filter(None, [(i.title or "") + " " + (i.summary or "") for i in items]))
    corroborations = len({i.source_id for i in items})

    risk = "Low"
    confidence = 35

    if _SECURITY_HIGH.search(text) or (items and items[0].category.lower() == "security" and _SECURITY_MED.search(text)):
        risk = "High"
        confidence = 55
    if _FIN_HIGH.search(text) or _DISASTER_HIGH.search(text):
        risk = "High"
        confidence = max(confidence, 50)
    if corroborations >= 2:
        confidence += 15
    if corroborations >= 3:
        confidence += 10
        risk = "Critical" if risk == "High" else risk

    confidence = max(0, min(100, confidence))
    return RiskAssessment(risk_level=risk, confidence_percent=confidence)


def detect_from_group(group: list[RawItem]) -> Detection | None:
    if not group:
        return None

    assessment = assess_risk(group)
    primary = group[0]

    dt = primary.published_at or datetime.now(timezone.utc)
    timestamp = to_iso(dt)
    entities = extract_entities(" ".join(filter(None, [primary.title, primary.summary or ""])))

    evidence = []
    if primary.url:
        evidence.append(primary.url)
    if len(group) > 1:
        evidence.append(f"{len({i.source_id for i in group})} sources corroborate")

    summary_bits = [primary.summary.strip()] if primary.summary else []
    if evidence:
        summary_bits.append("Evidence: " + "; ".join(evidence))
    summary = " ".join(summary_bits) if summary_bits else primary.title

    event_text = primary.title
    recommended = "Monitor for updates; validate with additional sources before action."
    if assessment.risk_level in {"High", "Critical"}:
        recommended = "Escalate for triage; verify impact scope; prepare mitigation/communications."

    evt = IntelligenceEvent(
        event=event_text,
        category=primary.category,
        location=primary.source_location,
        timestamp=timestamp or isoformat_now_local(),
        confidence_score=assessment.confidence_str(),
        summary=summary,
        key_entities=entities,
        risk_level=assessment.risk_level,
        recommended_action=recommended,
    )

    return Detection(
        item_ids=[_item_id(i) for i in group],
        event=evt,
        risk_level=assessment.risk_level,
        confidence_percent=assessment.confidence_percent,
    )

