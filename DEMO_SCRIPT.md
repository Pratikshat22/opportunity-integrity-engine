# Demo Script — Opportunity Integrity Engine

A 3-minute walkthrough for an interviewer, hiring manager or executive.
Everything shown is real output from the author's own pipeline audit of
27 December 2026. Do not claim users, revenue or accuracy beyond these
numbers.

## 0:00 — The hook (30 seconds)

"My job search spreadsheet grew to 649 listings across 369 companies.
I was applying in spreadsheet order — including to listings whose
deadlines had passed and roles with application fees. So I treated my
own pipeline the way an auditor treats a control population, and built
this engine in Python."

## 0:30 — The executive dashboard (60 seconds)

Open `reports/executive-dashboard.html` in any browser (works offline,
no JavaScript).

- Point at the KPI row: 649 audited, 449 apply verdicts, 96.6% with no
  salary recorded, 48.7% missing a Job ID, only 257 referral ready.
- "The headline is not a shortage of opportunities. It is a shortage of
  actionable ones. Nearly half the pipeline could not be quoted in a
  referral request because the Job ID was never recorded."
- Scroll to findings: expired/closed 18, fee traps 2, experience
  stretch 90, degree stretch 78 — exceptions with evidence, full
  population, not a sample.

## 1:30 — The ranked queue (45 seconds)

Open `reports/apply-queue.csv`.

- "Bengaluru first, Hyderabad second, remote, then other. Inside each
  tier: apply before verify-first before skip, then score. Every row
  carries its flags and the exact reason for every deduction. Skip
  verdicts stay in the file, ranked last — an audit that hides its
  exceptions is not an audit."

## 2:15 — Reproducibility (30 seconds)

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v   # 36 Python tests; node --test tests/web_scoring.test.js for 13 web tests
PYTHONPATH=src python3 -m opportunity_integrity.dashboard reports
```

- "Standard library only, nothing to install. The dashboard is parsed
  from the audit report and queue, so the executive view can never
  drift from the underlying numbers. A test fails if the headline
  metrics change silently."

## 2:45 — Honest limits and next step (15 seconds)

"Salary and deadline signals are parsed from free-text notes, so
'undisclosed' means the notes recorded none, not that the employer
published none. Next step: fetch listing pages to verify liveness and
diff weekly runs to watch pipeline quality move."

## If asked "why not machine learning?"

"No labelled outcomes, decisions need reasons a human can act on, and
the weights encode personal priorities — a 12 LPA floor, Bengaluru
then Hyderabad, zero fee budget. Rules first; outcomes tracking later."

## Product demo (use this first)

1. Open `docs/index.html`. Start with the verified case study: 649
   listings, 369 companies, 96.6% with no salary recorded, 48.7% missing
   a Job ID.
2. Click **Sample pipeline**. Show one clean Apply, one Verify first, and
   Skip verdicts for a fee trap, an expired/below-floor role and an exact
   duplicate.
3. Open the fee-trap listing. Point to the hard blocker, deduction,
   referral checklist and next action.
4. Paste a real listing or upload a CSV. Change the salary floor and
   location order to show the product adapts to the user, not only the
   builder.
5. Export the ranked queue as CSV and the report as Markdown.
6. Close on privacy and honesty: "Everything ran in this browser. No
   login, no upload, no invented accuracy. The next validation step is
   real users, not another model."
