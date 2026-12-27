# Opportunity Integrity Audit Report

Run date (audit date): 2026-12-27

## Inputs

- `referral-pipeline.csv`: 539 rows
- `job-tracker.csv`: 110 rows
- Total input rows: 649
- Exact duplicates removed: 0
- Listings audited after deduplication: 649
- Distinct companies: 369

## Verdicts

- apply: 449 of 649 (69.2%)
- verify first: 182 of 649 (28.0%)
- skip: 18 of 649 (2.8%)

## Integrity grades

- Grade A: 133 of 649 (20.5%)
- Grade B: 316 of 649 (48.7%)
- Grade C: 174 of 649 (26.8%)
- Grade D: 12 of 649 (1.8%)
- Grade E: 14 of 649 (2.2%)

## Findings

| Flag | Listings affected |
| --- | --- |
| salary_undisclosed | 627 of 649 (96.6%) |
| no_date_signal | 366 of 649 (56.4%) |
| missing_job_id | 316 of 649 (48.7%) |
| not_referral_ready | 268 of 649 (41.3%) |
| location_other | 229 of 649 (35.3%) |
| board_link | 164 of 649 (25.3%) |
| experience_stretch | 90 of 649 (13.9%) |
| degree_stretch | 78 of 649 (12.0%) |
| aggregator_link | 33 of 649 (5.1%) |
| location_remote | 26 of 649 (4.0%) |
| experience_stretch_high | 23 of 649 (3.5%) |
| closed_or_expired | 18 of 649 (2.8%) |
| salary_below_floor | 15 of 649 (2.3%) |
| missing_type | 6 of 649 (0.9%) |
| possible_duplicate | 6 of 649 (0.9%) |
| generic_link | 4 of 649 (0.6%) |
| salary_straddles_floor | 4 of 649 (0.6%) |
| fee_trap | 2 of 649 (0.3%) |
| stale_listing | 1 of 649 (0.2%) |
| graduation_mismatch | 1 of 649 (0.2%) |
| ineligible_status | 1 of 649 (0.2%) |

## Salary against the 12 LPA floor

- meets_floor: 3 of 649 (0.5%)
- straddles_floor: 4 of 649 (0.6%)
- below_floor: 15 of 649 (2.3%)
- undisclosed: 627 of 649 (96.6%)

## Location tiers

- Bengaluru: 367 of 649 (56.5%)
- Hyderabad: 27 of 649 (4.2%)
- remote: 26 of 649 (4.0%)
- other: 229 of 649 (35.3%)

## Referral readiness

- referral ready (Job ID recorded): 257 of 649 (39.6%)
- referral route noted, Job ID missing: 201 of 649 (31.0%)
- direct apply: 77 of 649 (11.9%)
- no route recorded: 66 of 649 (10.2%)
- no route recorded, Job ID present: 44 of 649 (6.8%)
- referral in progress: 3 of 649 (0.5%)
- list only, not ready: 1 of 649 (0.2%)

## Caveats

The source files have no dedicated salary, deadline, fee, experience or posted-date columns. Those signals are parsed from free-text notes, so an undisclosed salary means the notes recorded none, not that the employer published none. Freshness is judged from recorded dates only; no listing page was fetched for this report. Raw notes and referral contact details are excluded from every output.
