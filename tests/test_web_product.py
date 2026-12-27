"""Guards for the static web product in docs/."""

from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
INDEX = ROOT / "docs" / "index.html"
SCORING = ROOT / "docs" / "scoring.js"


class WebProductTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = INDEX.read_text(encoding="utf-8")
        cls.js = SCORING.read_text(encoding="utf-8")

    def test_product_files_exist(self):
        self.assertTrue(INDEX.is_file())
        self.assertTrue(SCORING.is_file())
        self.assertIn('<script src="scoring.js"></script>', self.html)

    def test_no_external_assets_or_tracking(self):
        self.assertNotRegex(self.html, r'(?:src|href)="https?://(?!example\.)')
        for banned in ("google-analytics", "gtag(", "fetch(", "XMLHttpRequest", "localStorage"):
            self.assertNotIn(banned, self.html)
            self.assertNotIn(banned, self.js)

    def test_core_product_features_present(self):
        for text in (
            "Paste one listing",
            "Upload / paste CSV",
            "Ranked apply queue",
            "Referral-readiness checklist",
            "Export queue CSV",
            "Export JSON",
            "Export report",
            "Private by design",
            "649",
            "369",
        ):
            self.assertIn(text, self.html)

    def test_no_removed_project_or_invented_claims(self):
        combined = (self.html + self.js).lower()
        self.assertNotIn("elegans", combined)
        self.assertNotIn("connectome", combined)
        self.assertIn("business model hypothesis (not a claim)", self.html.lower())
        self.assertIn("no users, revenue", self.html.lower())

    def test_accessibility_basics(self):
        self.assertIn('lang="en"', self.html)
        self.assertIn('aria-live="polite"', self.html)
        self.assertIn(":focus-visible", self.html)
        self.assertGreaterEqual(len(re.findall(r"<label\b", self.html)), 8)


if __name__ == "__main__":
    unittest.main()
