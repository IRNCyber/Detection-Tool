import unittest

from detection_tool.parsing import parse_rss_or_atom


class TestParsing(unittest.TestCase):
    def test_parse_rss_items(self):
        xml = b"""<?xml version="1.0"?>
<rss version="2.0">
  <channel>
    <title>Example</title>
    <item>
      <title>Incident reported</title>
      <link>https://example.com/a</link>
      <description><![CDATA[<p>Some <b>details</b></p>]]></description>
      <pubDate>Mon, 13 Apr 2026 10:00:00 +0000</pubDate>
    </item>
  </channel>
</rss>
"""
        rows = parse_rss_or_atom(xml)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["title"], "Incident reported")
        self.assertEqual(rows[0]["url"], "https://example.com/a")
        self.assertIn("Some details", rows[0]["summary"])


if __name__ == "__main__":
    unittest.main()

