# Resume Bullets — Opportunity Integrity Engine

Quantitative bullets in the original resume bullet format. Pick the
set that fits the role; keep exactly three projects on the resume and
add the verified GitHub link beside the title only after the repo is
public. Every number below is from the 27 December 2026 audit run.

## Universal / data / analytics

**Opportunity Integrity Engine** [ GitHub]
- Built a Python audit engine (Python + client-side JavaScript, 36 Python + 13 Node tests) that
  ran 8 control checks over 649 job listings from 369 companies,
  scoring each from a transparent deduction table with written reasons
- Found 96.6% of listings (627/649) recorded no salary and 48.7%
  (316/649) had no Job ID; only 39.6% (257/649) were referral ready
- Shipped a private web product (paste a listing or upload CSV; no login
  or upload) returning Apply / Verify first / Skip verdicts, referral
  checklists and CSV/JSON/report exports; case-study queue ranked
  449 apply / 182 verify first / 18 skip

## GRC / technology risk / audit

**Opportunity Integrity Engine** [ GitHub]
- Applied control-testing method to a 649-record population: defined 8
  checks (expiry, fee traps, missing Job ID, salary opacity, eligibility
  stretch, link quality, location, referral readiness) and reported
  exceptions with evidence, full population rather than a sample
- Flagged 18 expired/closed listings, 2 fee traps, 90 experience-stretch
  and 78 degree-stretch records; hard blockers force a skip verdict
- Privacy by design: column allowlist so referral contacts are never
  loaded, raw notes never published, outputs scrubbed for emails/phones

## Customer / solutions engineering

**Opportunity Integrity Engine** [ GitHub]
- Turned a messy 649-listing pipeline across 369 companies into a
  prioritised, explainable action queue, cutting wasted effort on
  18 expired listings and 268 not-referral-ready records
- Built a usable browser product with configurable salary/location/
  experience rules, ranked queue, red-flag explanations, referral
  checklist and local exports; scoring runs entirely client-side
- Documented demo script and defence Q&A; every figure reproducible
  from one command, with denominators on every percentage
