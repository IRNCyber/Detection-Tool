import unittest

from detection_tool.camera.object_intel import SimpleDet, event_from_objects, risk_for_object


class TestObjectIntel(unittest.TestCase):
    def test_risk_mapping(self):
        self.assertEqual(risk_for_object("person"), "High")
        self.assertEqual(risk_for_object("mouse"), "Medium")
        self.assertEqual(risk_for_object("banana"), "Low")

    def test_event_from_objects_no_network(self):
        dets = [SimpleDet(label="mouse", confidence=0.9)]
        evt = event_from_objects(location="Lab", dets=dets, enrich=True, enrich_lookup=lambda _: None)
        payload = evt.to_dict()
        self.assertEqual(payload["risk_level"], "Medium")
        self.assertIn("mouse", " ".join(payload["key_entities"]).lower())


if __name__ == "__main__":
    unittest.main()
