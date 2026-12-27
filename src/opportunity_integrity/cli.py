"""Command line entry point.

Example:
    PYTHONPATH=src python -m opportunity_integrity \
        --input referral-pipeline.csv job-tracker.csv \
        --as-of 2026-12-27 --out reports
"""

from __future__ import annotations

import argparse
import json
from datetime import date
from pathlib import Path

from .checks import audit_listing
from .ingest import deduplicate, load_listings, possible_duplicate_refs
from .models import AuditConfig
from .dashboard import build_dashboard
from .report import render_audit_markdown, render_queue_csv


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="opportunity-integrity",
        description="Audit job listings for trust and quality problems.",
    )
    parser.add_argument(
        "--input", nargs="+", required=True, type=Path,
        help="One or more listing CSV files",
    )
    parser.add_argument(
        "--out", type=Path, default=Path("reports"),
        help="Directory for audit-report.md and apply-queue.csv",
    )
    parser.add_argument(
        "--as-of", type=date.fromisoformat, default=date.today(),
        help="Audit date in YYYY-MM-DD form (default: today)",
    )
    parser.add_argument(
        "--salary-floor", type=float, default=12.0,
        help="Salary floor in LPA (default: 12)",
    )
    parser.add_argument(
        "--stale-days", type=int, default=45,
        help="Days after the newest date signal before a listing is stale",
    )
    return parser


def run(args: argparse.Namespace) -> dict:
    config = AuditConfig(
        salary_floor_lpa=args.salary_floor,
        stale_after_days=args.stale_days,
    )
    listings, input_counts = load_listings(args.input)
    kept, duplicates = deduplicate(listings)
    possible = possible_duplicate_refs(kept)
    audited = [
        audit_listing(listing, args.as_of, config, possible.get(listing.ref))
        for listing in kept
    ]

    args.out.mkdir(parents=True, exist_ok=True)
    report_path = args.out / "audit-report.md"
    queue_path = args.out / "apply-queue.csv"
    report_path.write_text(
        render_audit_markdown(
            audited, input_counts, len(duplicates), args.as_of, args.salary_floor
        ),
        encoding="utf-8",
    )
    queue_path.write_text(render_queue_csv(audited), encoding="utf-8")

    dashboard_path = build_dashboard(args.out)
    summary = {
        "as_of": args.as_of.isoformat(),
        "input_counts": input_counts,
        "input_rows": sum(input_counts.values()),
        "duplicates_removed": len(duplicates),
        "listings_audited": len(audited),
        "report": str(report_path),
        "queue": str(queue_path),
        "dashboard": str(dashboard_path),
    }
    print(json.dumps(summary, indent=2))
    return summary


def main(argv: list[str] | None = None) -> int:
    run(build_parser().parse_args(argv))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
