import unittest
from datetime import datetime, timezone

from detection_tool.detect import detect_from_group
from detection_tool.models import RawItem


class TestDetect(unittest.TestCase):
    def test_detect_emits_required_fields(self):
        item = RawItem(
            source_id="s1",
            category="Security",
            source_location="Global",
            title="New CVE-2026-12345 exploit used in ransomware attack",
            url="https://example.com/x",
            published_at=datetime(2026, 4, 13, 10, 0, 0, tzinfo=timezone.utc),
            summary="Analysts report ransomware activity affecting multiple organizations.",
        )
        det = detect_from_group([item])
        self.assertIsNotNone(det)
        payload = det.event.to_dict()
        for k in (
            "event",
            "category",
            "location",
            "timestamp",
            "confidence_score",
            "summary",
            "key_entities",
            "risk_level",
            "recommended_action",
        ):
            self.assertIn(k, payload)
        self.assertTrue(payload["confidence_score"].endswith("%"))
        self.assertIn("CVE-2026-12345".lower(), " ".join(payload["key_entities"]).lower())


if __name__ == "__main__":
    unittest.main()

