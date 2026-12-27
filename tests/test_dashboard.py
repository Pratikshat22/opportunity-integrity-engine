import tempfile
import unittest
from pathlib import Path

from opportunity_integrity.dashboard import (
    build_dashboard,
    parse_audit_report,
    render_dashboard_html,
)

ROOT = Path(__file__).resolve().parents[1]
REPORT = (ROOT / "reports" / "audit-report.md").read_text(encoding="utf-8")


class DashboardTests(unittest.TestCase):
    def test_parses_real_headline_metrics(self):
        r = parse_audit_report(REPORT)
        self.assertEqual(r["listings"], 649)
        self.assertEqual(r["companies"], 369)
        self.assertEqual(r["verdicts"]["apply"], (449, 649, 69.2))
        self.assertEqual(r["verdicts"]["verify first"][0], 182)
        self.assertEqual(r["verdicts"]["skip"][0], 18)
        self.assertEqual(r["findings"]["salary_undisclosed"], (627, 649, 96.6))
        self.assertEqual(r["findings"]["missing_job_id"][0], 316)
        self.assertEqual(
            r["readiness"]["referral ready (Job ID recorded)"], (257, 649, 39.6))

    def test_missing_data_raises_not_invents(self):
        with self.assertRaises(ValueError):
            parse_audit_report("# empty\n")

    def test_html_is_self_contained_and_escaped(self):
        r = parse_audit_report(REPORT)
        queue = [{"queue_rank": "1", "company": "<script>x</script>",
                  "title": "Role & Co", "location_tier": "Bengaluru",
                  "score": "92", "grade": "A", "verdict": "apply"}]
        page = render_dashboard_html(r, queue)
        self.assertIn("649", page)
        self.assertIn("96.6%", page)
        self.assertNotIn("<script>x</script>", page)
        self.assertIn("&lt;script&gt;", page)
        self.assertNotIn("http://", page)
        self.assertNotIn("https://", page)

    def test_build_from_committed_reports(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            (out_dir / "audit-report.md").write_text(REPORT, encoding="utf-8")
            (out_dir / "apply-queue.csv").write_text(
                (ROOT / "reports" / "apply-queue.csv").read_text(encoding="utf-8"),
                encoding="utf-8")
            out = build_dashboard(out_dir)
            page = out.read_text(encoding="utf-8")
            self.assertTrue(out.exists())
            self.assertIn("369 companies", page)
            self.assertIn("(649 rows)", page)


if __name__ == "__main__":
    unittest.main()
