import csv
import io
import tempfile
import unittest
from datetime import date
from pathlib import Path

from opportunity_integrity.checks import audit_listing
from opportunity_integrity.cli import build_parser, run
from opportunity_integrity.ingest import load_listings
from opportunity_integrity.models import AuditConfig
from opportunity_integrity.report import queue_order, render_queue_csv, scrub

SAMPLE = """company,title,location,type,job_id,link,track,status,referral_route,referral_person,notes
Example Corp,Data Analyst,Hyderabad,Full-time,111,https://example.com/jobs/111,2,collected,linkedin-referral,Some Person,0-2yr; Rs14-18 LPA; posted 20 Dec 2026
Example Corp,Data Analyst,Bengaluru,Full-time,222,https://example.com/jobs/222,2,collected,linkedin-referral,Other Person,0-2yr; Rs14-18 LPA; posted 20 Dec 2026
Example Corp,Risk Analyst,Remote India,Full-time,not shown,https://example.com/jobs/333,1,collected,direct,,salary not shown; posted 20 Dec 2026
"""


class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.csv_path = Path(self.tmp.name) / "listings.csv"
        self.csv_path.write_text(SAMPLE, encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def test_referral_person_column_is_never_loaded(self):
        listings, counts = load_listings([self.csv_path])
        self.assertEqual(counts, {"listings.csv": 3})
        self.assertFalse(hasattr(listings[0], "referral_person"))

    def test_queue_ranks_bengaluru_before_hyderabad_before_remote(self):
        listings, _ = load_listings([self.csv_path])
        audited = [
            audit_listing(item, date(2026, 12, 27), AuditConfig())
            for item in listings
        ]
        ordered = queue_order(audited)
        self.assertEqual(
            [item.location_label for item in ordered],
            ["Bengaluru", "Hyderabad", "remote"],
        )

    def test_queue_csv_excludes_contacts_and_notes(self):
        listings, _ = load_listings([self.csv_path])
        audited = [
            audit_listing(item, date(2026, 12, 27), AuditConfig())
            for item in listings
        ]
        text = render_queue_csv(audited)
        self.assertNotIn("Some Person", text)
        self.assertNotIn("Other Person", text)
        rows = list(csv.DictReader(io.StringIO(text)))
        self.assertEqual(len(rows), 3)
        self.assertEqual(rows[0]["queue_rank"], "1")

    def test_scrub_removes_email_and_phone(self):
        cleaned = scrub("mail me at person@example.com or 9876543210")
        self.assertNotIn("person@example.com", cleaned)
        self.assertNotIn("9876543210", cleaned)

    def test_cli_writes_both_outputs(self):
        out = Path(self.tmp.name) / "reports"
        args = build_parser().parse_args(
            ["--input", str(self.csv_path), "--out", str(out),
             "--as-of", "2026-12-27"]
        )
        summary = run(args)
        self.assertEqual(summary["listings_audited"], 3)
        self.assertTrue((out / "audit-report.md").exists())
        self.assertTrue((out / "apply-queue.csv").exists())


if __name__ == "__main__":
    unittest.main()
