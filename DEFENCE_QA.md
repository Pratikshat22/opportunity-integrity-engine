# Defence Q&A — Opportunity Integrity Engine

Short answers to defend the project as your own. Numbers are from the
27 December 2026 run: 649 listings, 369 companies, 449 apply /
182 verify first / 18 skip, 627 (96.6%) no salary recorded,
316 (48.7%) missing Job ID, 257 (39.6%) referral ready, 36 Python + 13 Node tests.

**What problem does it solve, in one line?**
A job-search spreadsheet silently fills with expired, fee-charging,
unquotable listings; the engine audits all 649 records and reorders
the work so clean, actionable roles come first.

**Why would a CEO care?**
It is the same pattern as any operational pipeline: volume looked
healthy (649 opportunities) while actionability was not (39.6%
referral ready). The dashboard makes that gap visible in one page,
with a reason behind every number.

**How is the score computed?**
Start at 100, subtract fixed deductions from one documented table in
`checks.py` (fee trap or closed = 40 and forced skip, pay below floor
= 25, missing Job ID = 12, undisclosed pay = 8, board copy = 4).
Grades A (85+) to E (below 40); apply at 70+ with no hard blocker.

**Why rules, not machine learning?**
No labelled outcomes, decisions need human-actionable reasons, and the
weights encode personal priorities (12 LPA floor, Bengaluru then
Hyderabad, zero fees, July 2027 graduation) that 649 rows cannot teach
a model.

**How do you know the dashboard numbers are not typed in?**
`dashboard.py` parses `audit-report.md` and `apply-queue.csv`; a unit
test pins the headline metrics (649, 369, 449, 627, 316, 257) and the
page contains no external assets or JavaScript.

**Hardest bug?**
Free-text parsing false positives: "pay vs Rs12 LPA unverified" was
first read as a disclosed 12 LPA salary, inflating meets-floor from 3
toward 112. Spot-checking examples caught it; regression tests now
cover that trap, "no deadline shown; verified live" and
"pay not disclosed" matching "close".

**What does "salary undisclosed" actually mean?**
The source notes recorded no figure. It does not prove the employer
published none. Of 22 recorded figures: 3 meet the 12 LPA floor,
4 straddle it, 15 top out below it.

**Privacy handling?**
Column allowlist at load time (referral contact names never enter
memory), raw notes never written to outputs, and every output cell
scrubbed for email/phone patterns as a final safety net.

**Limitations?**
Notes-based signals, no live page fetching, judgement-based weights,
conservative deduplication (6 possible-duplicate pairs flagged, not
merged). A clean score means no recorded problem, not a guaranteed fit.

**What next?**
Fetch listing pages for liveness and structured salary/deadline
fields, deadline countdown in the queue, weekly run diffs, and joining
application outcomes to learn which flags predict responses.

**How does your background map to it?**
B.Sc. Computer Science for the Python engineering and testing;
M.Sc. Physics for denominators, base rates and honest uncertainty;
ITGC/access-review thinking for control checks over a full population.
