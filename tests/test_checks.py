import unittest
from datetime import date

from opportunity_integrity.checks import (
    audit_listing,
    check_fee,
    check_freshness,
    location_tier,
    min_experience_years,
    parse_salary_lpa,
)
from opportunity_integrity.ingest import deduplicate, possible_duplicate_refs
from opportunity_integrity.models import AuditConfig, Listing

AS_OF = date(2026, 12, 27)
CONFIG = AuditConfig()


def listing(**overrides):
    base = dict(
        source_file="sample.csv",
        source_row=1,
        company="Example Corp",
        title="Data Analyst",
        location="Bengaluru",
        type="Full-time",
        job_id="12345",
        link="https://example.com/jobs/12345",
        status="collected",
        referral_route="linkedin-referral",
        notes="0-2yr; Rs14-18 LPA; posted 20 Dec 2026",
    )
    base.update(overrides)
    return Listing(**base)


class SalaryParsingTests(unittest.TestCase):
    def test_range(self):
        self.assertEqual(parse_salary_lpa("Rs12-18 LPA expected"), (12.0, 18.0))

    def test_single_with_currency(self):
        self.assertEqual(parse_salary_lpa("conversion Rs7 LPA"), (7.0, 7.0))

    def test_floor_commentary_is_not_a_disclosed_salary(self):
        self.assertIsNone(parse_salary_lpa("pay unverified vs 12 LPA"))
        self.assertIsNone(parse_salary_lpa("salary not shown, below 12LPA flag"))
        self.assertIsNone(
            parse_salary_lpa("no deadline/pay shown - pay vs Rs12 LPA unverified")
        )
        self.assertIsNone(
            parse_salary_lpa("pay not stated unverified vs Rs12 LPA target")
        )

    def test_aggregator_lakh_range(self):
        self.assertEqual(
            parse_salary_lpa("Naukri salary insight Rs7.9-11L typical for role"),
            (7.9, 11.0),
        )

    def test_below_floor_flag(self):
        audited = audit_listing(listing(notes="Rs5-7 LPA; posted 20 Dec 2026"), AS_OF, CONFIG)
        self.assertEqual(audited.salary_state, "below_floor")
        self.assertIn("salary_below_floor", [f.code for f in audited.flags])


class FeeTests(unittest.TestCase):
    def test_fee_blocker_is_hard_blocker(self):
        flags = check_fee(listing(notes="FEE: Rs1003 incl GST - FEE BLOCKER"))
        self.assertEqual(len(flags), 1)
        self.assertTrue(flags[0].hard_blocker)

    def test_no_fee_and_exemption_pass(self):
        self.assertEqual(check_fee(listing(notes="FEE: none")), [])
        self.assertEqual(
            check_fee(listing(notes="Fee Rs500, women fully exempt")), []
        )

    def test_pay_not_shown_is_not_a_fee(self):
        self.assertEqual(check_fee(listing(notes="location/pay not shown")), [])


class FreshnessTests(unittest.TestCase):
    def test_past_deadline_expires(self):
        flags = check_freshness(
            listing(notes="Closes 3 Dec 2026"), AS_OF, CONFIG
        )
        self.assertEqual(flags[0].code, "closed_or_expired")
        self.assertTrue(flags[0].hard_blocker)

    def test_no_deadline_shown_is_not_an_expired_deadline(self):
        flags = check_freshness(
            listing(notes="no deadline/pay shown; verified live 26 Dec 2026"),
            AS_OF, CONFIG,
        )
        self.assertEqual(flags, [])
        flags = check_freshness(
            listing(notes="salary/deadline not shown; live crawl 15Dec2026"),
            AS_OF, CONFIG,
        )
        self.assertNotIn("closed_or_expired", [f.code for f in flags])

    def test_disclosed_does_not_match_close_keyword(self):
        flags = check_freshness(
            listing(notes="pay not disclosed; page crawled 16 Dec 2026"),
            AS_OF, CONFIG,
        )
        self.assertNotIn("closed_or_expired", [f.code for f in flags])

    def test_future_deadline_survives(self):
        flags = check_freshness(
            listing(notes="Deadline 12 Jan 2027; posted 1 Nov 2026"), AS_OF, CONFIG
        )
        self.assertEqual(flags, [])

    def test_stale_posting(self):
        flags = check_freshness(
            listing(notes="posted 16 Jan 2026"), AS_OF, CONFIG
        )
        self.assertEqual([f.code for f in flags], ["stale_listing"])

    def test_missing_dates_flagged_not_invented(self):
        flags = check_freshness(listing(notes="0-2yr SQL"), AS_OF, CONFIG)
        self.assertEqual([f.code for f in flags], ["no_date_signal"])


class EligibilityTests(unittest.TestCase):
    def test_experience_minimum(self):
        self.assertEqual(min_experience_years("2-4yr stretch"), 2.0)
        self.assertEqual(min_experience_years("graduating 2027, 0-1 yr"), 0.0)
        self.assertIsNone(min_experience_years("freshers welcome"))

    def test_graduation_cutoff_before_july_2027(self):
        audited = audit_listing(
            listing(notes="graduating by June 2027; Rs14 LPA; posted 20 Dec 2026"),
            AS_OF, CONFIG,
        )
        self.assertIn("graduation_mismatch", [f.code for f in audited.flags])


class LocationTests(unittest.TestCase):
    def test_tier_order(self):
        self.assertEqual(location_tier("Bangalore, India", CONFIG)[0], 0)
        self.assertEqual(location_tier("Hyderabad", CONFIG)[0], 1)
        self.assertEqual(location_tier("Remote India", CONFIG)[0], 2)
        self.assertEqual(location_tier("Mumbai", CONFIG)[0], 3)


class DedupTests(unittest.TestCase):
    def test_same_job_id_same_company_deduplicates(self):
        first = listing(source_row=1)
        copy = listing(source_row=2, notes="")
        kept, duplicates = deduplicate([first, copy])
        self.assertEqual(len(kept), 1)
        self.assertEqual(len(duplicates), 1)
        self.assertIs(duplicates[0][1], first)  # most complete copy kept

    def test_same_title_different_openings_kept_but_flagged(self):
        first = listing(source_row=1, job_id="111", link="https://example.com/jobs/111")
        second = listing(source_row=2, job_id="222", link="https://example.com/jobs/222")
        kept, duplicates = deduplicate([first, second])
        self.assertEqual((len(kept), len(duplicates)), (2, 0))
        possible = possible_duplicate_refs(kept)
        self.assertEqual(set(possible), {"sample.csv#1", "sample.csv#2"})

    def test_generic_company_link_does_not_merge_distinct_roles(self):
        first = listing(source_row=1, job_id="111", link="https://www.linkedin.com/company/ey/jobs/")
        second = listing(
            source_row=2, job_id="222", title="Risk Analyst",
            link="https://www.linkedin.com/company/ey/jobs/",
        )
        kept, duplicates = deduplicate([first, second])
        self.assertEqual((len(kept), len(duplicates)), (2, 0))


class ScoringTests(unittest.TestCase):
    def test_clean_listing_scores_100_and_applies(self):
        audited = audit_listing(listing(), AS_OF, CONFIG)
        self.assertEqual(audited.score, 100)
        self.assertEqual(audited.grade, "A")
        self.assertEqual(audited.verdict, "apply")
        self.assertEqual(audited.referral_readiness, "referral ready (Job ID recorded)")

    def test_missing_job_id_blocks_referral_readiness(self):
        audited = audit_listing(listing(job_id="not shown"), AS_OF, CONFIG)
        codes = [f.code for f in audited.flags]
        self.assertIn("missing_job_id", codes)
        self.assertIn("not_referral_ready", codes)
        self.assertLess(audited.score, 100)


if __name__ == "__main__":
    unittest.main()
