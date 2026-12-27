# Opportunity Integrity Engine

A Python tool that audits a personal job-search pipeline the way an
auditor would: every listing is checked for trust and quality problems,
scored with a transparent deduction table, and given a verdict with
plain-language reasons. The output is an audit report plus a clean,
ranked apply queue.

Built by Pratiksha Thakur (M.Sc. Physics, NIT Karnataka Surathkal,
graduating July 2027; B.Sc., Miranda House, University of Delhi) out of
a real problem in her own search.

## The 60-second pitch

Every serious job search becomes an unaudited database. Mine held **649
listings across 369 companies** — and when I audited it like a controls
review, the rot was measurable: **96.6% recorded no salary** (627 of 649, so
they could not be checked against my 12 LPA floor), **48.7% had no Job ID**
(316 of 649, so they could not be quoted in a referral request), **18 were
already expired or closed**, **2 carried application fees**, and only
**257 (39.6%) were referral ready**. This engine runs eight control checks
over the full population — not a sample — scores every listing from a
transparent deduction table, and returns a ranked apply queue with a
written reason for every deduction: **449 apply, 182 verify first, 18 skip**.
Open `reports/executive-dashboard.html` for the one-page executive view;
every figure on it is generated from the audit outputs, never typed by hand.

## Use the product

**Opportunity Integrity Engine is now a usable web product**, not only a
command-line audit. Open `docs/index.html` in a browser, or serve the
`docs/` folder with any static host / GitHub Pages:

```bash
python3 -m http.server 8000 --directory docs
# then open http://localhost:8000
```

What a person can do in under a minute:

1. Set a salary floor, preferred locations, years of experience, degree
   keywords and graduation date.
2. Paste one job listing, upload a CSV pipeline, paste CSV text, or run
   the clearly labelled five-listing sample.
3. Get a 0–100 integrity score, grade and **Apply / Verify first / Skip**
   verdict for every listing.
4. See every red flag with its exact deduction and plain-language reason:
   fee traps, expiry, missing Job ID, salary opacity or below-floor pay,
   experience/degree stretch, location mismatch, weak links and duplicates.
5. Work a six-step referral-readiness checklist and follow next actions.
6. Filter, search and sort the ranked queue, then export it as CSV, JSON
   or a Markdown report. A CSV template is downloadable from the product.

**Privacy:** scoring runs entirely client-side in JavaScript. There is no
login, no server upload, no analytics and no browser storage of listings.
The 649-listing / 369-company figures on the landing page are the verified
case study below, not a claim about all listings or product usage.

**Business model hypothesis (not a claim):** a free private checker for
individuals could later support paid team workspaces for universities,
bootcamps, career coaches and referral communities needing bulk board
audits, deadline alerts and shared queues. No users, revenue or
willingness-to-pay are claimed; that remains to be validated.

## The problem

A serious job search quickly becomes a spreadsheet of hundreds of
listings collected from company portals, job boards and aggregators.
That spreadsheet quietly fills with rot: deadlines that have already
passed, application fees hiding in the fine print, listings with no Job
ID to quote in a referral request, mirror links that are not the
employer's own posting, roles that quietly require three years of
experience or graduation before your actual graduation date, and pay
that is either undisclosed or below the floor you set for yourself.
Applying in spreadsheet order wastes the scarcest resource in a job
search, which is focused time before deadlines close.

This engine reads the pipeline, flags every one of those problems with
a reason, and reorders the work so the cleanest, best-located,
referral-ready listings come first.

## What it checks

- **Duplicates.** Exact copies (same company and real Job ID, or the
  same specific listing URL) are removed, keeping the most complete
  record. Rows sharing company, title and location but with different
  links are kept and flagged as possible duplicates, because employers
  do run near-identical openings in parallel.
- **Expired and stale listings.** Recorded deadlines before the audit
  date, closed statuses, and postings whose newest date signal is more
  than 45 days old with no future deadline.
- **Fee traps.** Application, registration or exam fees recorded in the
  notes, with explicit exemptions (for example "women fully exempt" or
  "fee: none") respected.
- **Missing identity.** No Job ID, no usable link, a generic company
  page instead of a listing, an aggregator mirror, or a job-board copy
  instead of the employer's page.
- **Salary opacity.** Recorded pay in LPA is compared with a stated
  floor (default 12 LPA): meets the floor, straddles it, below it, or
  undisclosed. Commentary such as "pay vs Rs12 LPA unverified" is
  correctly treated as undisclosed, not as a disclosed salary.
- **Eligibility mismatch.** Stated experience minimums of two or more
  years, graduation cut-offs before July 2027, and degree lists marked
  as a stretch for an M.Sc. Physics profile.
- **Location mismatch.** Ranked against a stated preference order:
  Bengaluru first, Hyderabad second, then remote, then everywhere else.
- **Referral readiness.** Whether a listing can be acted on through a
  referral immediately (route recorded and Job ID present), is a direct
  application, or is missing the pieces a referral request needs.

## Scoring

Every listing starts at 100. Each finding deducts a fixed, documented
number of points (see `DEDUCTIONS` in
`src/opportunity_integrity/checks.py`): a fee trap, a closed listing or
an ineligible status costs 40 and forces a **skip** verdict; pay below
the floor costs 25; a missing Job ID costs 12; undisclosed pay costs 8;
a board copy of the listing costs 4, and so on. Grades run A (85+) to
E (below 40). Verdicts are **apply** (score 70+, no hard blocker),
**verify first** (below 70), and **skip** (hard blocker or duplicate).
There is no model and no black box: the queue CSV lists every flag and
the exact reason for every deduction, per listing.

## Architecture

```
src/opportunity_integrity/
  models.py    AuditConfig, Listing, Flag, AuditedListing (score, grade, verdict)
  ingest.py    CSV loading with a column allowlist, deduplication
  checks.py    The audit checks and the deduction table
  report.py    Markdown audit report and ranked apply-queue CSV, with scrubbing
  dashboard.py Static executive HTML dashboard parsed from the audit outputs
  cli.py       Command line entry point
docs/
  index.html   Product UI: paste/upload, ranked queue, detail, exports
  scoring.js   Pure browser scoring core (also unit-tested under Node)
tests/         36 Python tests + 13 Node tests for the web scoring core
data/          A small synthetic sample input, clearly labelled
reports/       Sample output generated from the real pipeline data
```

Privacy is part of the design. The loader reads only an allowlist of
columns, so referral contact names in the source files are never loaded
at all. Raw notes are never written to any output; only derived flags
and reasons are published, and every output cell is scrubbed for email
addresses and phone-like numbers as a final safety net.

## How to run

No third-party dependencies. Python 3.10 or newer.

```bash
# Run the web product locally (or open docs/index.html directly)
python3 -m http.server 8000 --directory docs

# Run all tests: Python engine/product guards + browser scoring core
PYTHONPATH=src python3 -m unittest discover -s tests -v
node --test tests/web_scoring.test.js

# Try it on the synthetic sample
PYTHONPATH=src python3 -m opportunity_integrity \
  --input data/sample_listings.csv --as-of 2026-12-27 --out reports

# Audit real pipeline files
PYTHONPATH=src python3 -m opportunity_integrity \
  --input referral-pipeline.csv job-tracker.csv \
  --as-of 2026-12-27 --out reports \
  --salary-floor 12 --stale-days 45
```

Outputs: `reports/audit-report.md` (counts with denominators),
`reports/apply-queue.csv` (every listing ranked Bengaluru first,
Hyderabad second, then remote, then other; within a tier, apply before
verify-first before skip, then by score), and
`reports/executive-dashboard.html` (one self-contained page, no JavaScript
or external assets, generated by parsing the two files above — regenerate
it alone any time with
`PYTHONPATH=src python3 -m opportunity_integrity.dashboard reports`).

## Real results

Run on 27 December 2026 against the author's actual pipeline files
(`referral-pipeline.csv`, 539 rows, and `job-tracker.csv`, 110 rows).
The committed files in `reports/` are the exact output of that run, and
rerunning the command above on the same inputs reproduces them.

- 649 input rows, 0 exact duplicates removed, **649 listings audited**
  across 369 distinct companies. A further 6 of 649 listings (0.9%)
  form possible-duplicate pairs sharing company, title and location.
- Verdicts: **apply 449 of 649 (69.2%)**, verify first 182 (28.0%),
  skip 18 (2.8%). Grades: A 133 (20.5%), B 316 (48.7%), C 174 (26.8%),
  D 12 (1.8%), E 14 (2.2%).
- **Salary is the biggest blind spot:** 627 of 649 listings (96.6%) have
  no salary recorded in the notes, so they cannot be checked against
  the 12 LPA floor before time is spent. Only 22 listings record a
  figure: 3 meet the floor, 4 straddle it, and 15 top out below it.
- **316 of 649 listings (48.7%) have no Job ID recorded**, and 268
  (41.3%) are not referral ready. Only 257 (39.6%) have both a referral
  route and a Job ID ready to quote.
- **18 of 649 listings (2.8%) were already expired or closed** on the
  audit date, 1 was stale (newest date signal over 45 days old), and
  366 (56.4%) carry no date signal at all, so their freshness cannot be
  judged from the recorded data.
- **2 of 649 listings (0.3%) carry an application fee** and are hard
  blockers for a zero-budget search.
- Eligibility stretch is common: 90 listings (13.9%) ask for at least
  two years of experience, 23 (3.5%) ask for at least three, 78 (12.0%)
  mark the degree list as a stretch, and 1 requires graduation before
  July 2027.
- Link quality: 164 listings (25.3%) point at a job-board copy, 33
  (5.1%) at an aggregator mirror, and 4 (0.6%) at a generic company
  page rather than the listing itself.
- Location mix: Bengaluru 367 (56.5%), Hyderabad 27 (4.2%), remote 26
  (4.0%), other locations 229 (35.3%).

## Data provenance and limitations

The inputs are the author's own job-search trackers, collected during
December 2026 from company portals, job boards and aggregators. The
source files have no dedicated salary, deadline, fee, experience or
posted-date columns, so those signals are parsed from free-text notes
with narrow, tested patterns. That has honest consequences:

- "Salary undisclosed" means the notes recorded no figure. It does not
  prove the employer published none, and recorded figures occasionally
  come from aggregator estimates noted as such in the source.
- Freshness is judged from recorded dates only. No listing page is
  fetched, so a listing marked apply can still have closed since it was
  collected, and an expired flag is only as good as the deadline that
  was written down.
- Experience and degree-stretch detection depends on what the notes
  captured. A clean score means no problem was found in the recorded
  data, not that the listing is guaranteed suitable.
- Deduplication is deliberately conservative. Near-identical openings
  are flagged for a human decision instead of being merged away.
- The deduction weights are judgement calls, documented in one table so
  they can be argued with and changed. They encode one person's
  priorities: a 12 LPA floor, Bengaluru then Hyderabad, zero budget for
  fees, graduation in July 2027.

Natural next steps: fetch each listing page to verify liveness and
extract structured fields, add a deadline countdown to the queue, and
track score changes between weekly runs to see pipeline quality move.

## Licence

MIT. See `LICENSE`.
