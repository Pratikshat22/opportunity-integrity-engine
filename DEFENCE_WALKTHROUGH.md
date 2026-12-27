# Defence Walkthrough

How to explain this project as your own work, in an interview or a
referral conversation, and what to learn next so the explanation holds
up under follow-up questions. Everything here is honest: the project
audits your own real pipeline, the numbers are counted from your actual
files, and the limitations are stated plainly. That honesty is a
strength, not a weakness. Interviewers trust candidates who know where
their own tool stops working.

## The story in 30 seconds

"My job search spreadsheet grew to 649 listings from portals, boards
and aggregators. I realised I was spending time in spreadsheet order,
including on listings whose deadlines had passed, roles with
application fees, and postings with no Job ID to quote in a referral
request. So I built an audit engine in Python. It deduplicates the
pipeline, checks every listing for expiry, fees, missing Job IDs,
salary against my 12 LPA floor, eligibility stretch for a July 2027
graduate, location against my Bengaluru then Hyderabad preference, and
referral readiness. Each listing gets a score from a transparent
deduction table, a verdict, and written reasons. The headline finding
was that 96.6 percent of my listings had no salary recorded, and 48.7
percent had no Job ID, so nearly half my pipeline was not actually
referral ready. The output queue fixed my order of work."

## Concepts you should be able to explain

- **Data quality auditing.** The same idea as ITGC and access reviews:
  define controls, test every record against them, report exceptions
  with evidence. Each check here is a control; each flag is an
  exception with a reason attached.
- **Transparent scoring versus a black box.** The score is 100 minus
  fixed deductions from one table in `checks.py`. You chose rules over
  machine learning because there is no labelled training data, the
  decisions need reasons a human can act on, and the weights encode
  personal priorities that a model cannot learn from 649 rows.
- **Conservative deduplication.** Exact identity (same company and real
  Job ID, or same specific URL) merges; similarity (same company, title
  and location) only flags. Merging similar-but-distinct openings would
  silently delete real opportunities, which is the worse error here.
- **Parsing free text defensively.** Salary, deadlines, fees and
  experience live in notes, not columns. The patterns are narrow on
  purpose, and the tests cover the traps: "pay vs Rs12 LPA unverified"
  is not a disclosed salary, "no deadline shown; verified live 26 Dec"
  is not an expired deadline, and "pay not disclosed" must not match
  the keyword "close".
- **Missing data as a finding.** When a signal is absent, the tool
  flags it instead of guessing. 366 of 649 listings have no date
  signal; saying so is more useful than inventing a freshness estimate.
- **Privacy by design.** The loader uses a column allowlist, so
  referral contact names are never read into memory. Notes are never
  published, only derived reasons, and outputs are scrubbed for emails
  and phone numbers. This is the same instinct as least-privilege
  access in IT audit.
- **Ranking as a decision, not a sort.** The queue orders by location
  tier first, then verdict, then score, because where you live and
  whether a listing is even actionable matter before fine score
  differences.

## Code flow

1. `cli.py` parses arguments: input CSVs, audit date, salary floor,
   stale threshold, output directory.
2. `ingest.load_listings` reads each CSV, keeping only allowlisted
   columns, and tags every row with its source file and row number so
   any output line can be traced back to the input.
3. `ingest.deduplicate` groups by identity key and keeps the most
   complete copy; `possible_duplicate_refs` finds same company, title
   and location groups for flagging.
4. `checks.audit_listing` runs the eight check groups, collects flags
   with deductions and reasons, and sorts them by severity.
5. `models.AuditedListing` derives score, grade and verdict from the
   flags. Hard blockers force skip regardless of score.
6. `report.py` renders the Markdown summary with denominators for
   every percentage, and the ranked queue CSV with per-listing reasons.

## Design choices and their trade-offs

- **Standard library only.** No pandas. The data is 649 rows; csv, re
  and dataclasses are enough, the tool runs anywhere Python does, and
  there is nothing to install before an interviewer can try it.
- **Notes parsing instead of scraping.** Scraping 649 listing pages
  would be more current but fragile, slow, and against some sites'
  terms. Parsing what was already recorded is honest about its limits
  and is stated as the main limitation and next step.
- **Weights are judgement, documented in one place.** A fee trap costs
  40 because the budget is zero. Undisclosed salary costs only 8
  because it is common and not the listing's fault. If an interviewer
  disagrees with a weight, that is a good conversation, and changing it
  is a one-line edit.
- **Skip verdicts stay in the queue**, ranked last in their tier, so
  nothing disappears silently. An audit that hides its exceptions is
  not an audit.

## Likely interview questions, with honest answer outlines

**Why not use machine learning?**
No labelled outcomes yet, decisions need reasons, and the priorities
are personal. Rules first; if application outcomes get tracked, a model
could later learn which flags actually predict responses.

**How do you know the numbers are right?**
36 Python tests plus 13 Node web tests, including regression tests for the three parsing traps
found by spot-checking real output. Every percentage carries its
denominator. The committed reports reproduce exactly from the inputs
with one command. And the README states what the numbers cannot prove.

**What was the hardest bug?**
False positives in free-text parsing. "Pay vs Rs12 LPA unverified" was
first read as a disclosed 12 LPA salary, which inflated the
meets-the-floor count from 3 to 112. Spot-checking examples caught it;
the fix strips floor commentary before parsing and has a regression
test. The lesson: always read examples behind an aggregate.

**How does this connect to risk, audit or data roles?**
It is control testing on a dataset: define controls, run them over the
full population instead of a sample, report exceptions with evidence,
and prioritise remediation. The same pattern applies to access
reviews, vendor risk registers and data quality checks in a GRC
dashboard.

**What would you build next?**
Fetch listing pages to verify liveness, extract structured salary and
deadline fields, add a deadline countdown, and diff weekly runs to
track pipeline quality over time. Then join outcomes (applied,
referred, responded) to learn which flags matter most.

**What are the limitations?**
Notes-based signals, no live verification, weights are judgement, and
a clean score means no recorded problem, not a guaranteed fit. Say
these before you are asked; it reads as maturity.

## What to learn next to defend it fully

1. **Python fluency in your own code.** Be able to walk through
   `checks.py` line by line: dataclasses, regular expressions with
   word boundaries and capture groups, sorting with tuple keys, and
   why `frozen=True` on the config.
2. **Testing practice.** Why each regression test exists, what a test
   double is, and how you would test a future web-fetching layer
   without hitting real sites.
3. **SQL translation.** Rewrite two checks as SQL over a listings
   table (missing Job ID rate by company; expired listings by location
   tier). Interviewers for data roles will ask, and it connects the
   project to your SQL skills.
4. **Power BI layer.** Load `apply-queue.csv` into Power BI and build
   one page: verdict mix, flag frequency, salary disclosure by
   location tier. That ties the project to your DAX and dashboard work
   and gives you a visual to show.
5. **Statistics honesty.** Denominators, base rates, and why 3 of 649
   meeting the salary floor says more about disclosure than about pay.
   Your physics training is an advantage here; use it.
6. **One extension you build yourself.** Pick the deadline countdown
   or the weekly diff, implement it, add tests, and commit it. Being
   able to say "this part I added after the first version" is the
   strongest ownership signal there is.

## Defending the web product

The product layer is `docs/index.html` plus `docs/scoring.js`. Explain it
as the same audit method made usable by other people:

- **User problem:** candidates and career teams cannot tell, at a glance,
  which saved listings are live, legitimate, eligible, paid enough and
  referral-ready. The product answers Apply, Verify first or Skip with
  reasons, instead of returning another undifferentiated job list.
- **Inputs:** paste one listing, upload/paste a CSV pipeline, or run the
  sample. Preferences are configurable: salary floor, location order,
  experience, degree keywords and graduation date.
- **Privacy architecture:** `scoring.js` is pure functions with no network
  calls and no storage. Listings never leave the browser tab. That is a
  deliberate trust choice for personal job-search data.
- **Explainability:** the browser core mirrors the Python deduction table.
  Every flag shows points deducted and why; hard blockers force Skip.
- **Outputs:** ranked queue, detail view, referral checklist, next actions,
  and CSV/JSON/Markdown exports generated locally as downloads.
- **Testing:** 13 Node tests cover fee traps and exemptions, expiry,
  salary parsing traps, duplicates, configurable location, CSV quoting,
  paste parsing and exports. Python guard tests check the static product
  has no external assets, tracking or storage and keeps accessibility
  basics. The Python engine suite brings the total to 36 Python tests.
- **Honest limits:** no live page fetching, no genuineness guarantee, no
  ML and no claimed users or revenue. The business model is a hypothesis
  to validate with universities, coaches and referral communities.
- **CEO line:** "Job boards optimise listing volume. We optimise candidate
  trust and time: every listing gets an auditable verdict before a human
  spends effort on it."
