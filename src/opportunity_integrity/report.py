"""Report generation: a Markdown audit summary and a ranked apply queue.

Public outputs never contain the raw notes field or any referral contact
details. Only derived flags and reasons are published, and every text
cell is scrubbed for email addresses and phone-like numbers as a final
safety net.
"""

from __future__ import annotations

import csv
import io
import re
from collections import Counter
from datetime import date

from .models import AuditedListing

_EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
_PHONE_RE = re.compile(r"(?<!\d)(?:\+91[\s-]?)?[6-9]\d{9}(?!\d)")


def scrub(text: str) -> str:
    text = _EMAIL_RE.sub("[redacted email]", text)
    return _PHONE_RE.sub("[redacted phone]", text)


def queue_order(audited: list[AuditedListing]) -> list[AuditedListing]:
    """Bengaluru first, Hyderabad second, then remote, then other.

    Within a location tier, higher integrity score first. Listings with
    a skip verdict stay in the file, ranked last inside their tier, so
    nothing disappears silently.
    """
    verdict_rank = {"apply": 0, "verify first": 1, "skip": 2}
    return sorted(
        audited,
        key=lambda a: (
            a.location_tier,
            verdict_rank[a.verdict],
            -a.score,
            a.listing.company.lower(),
            a.listing.title.lower(),
        ),
    )


QUEUE_COLUMNS = (
    "queue_rank",
    "company",
    "title",
    "location",
    "location_tier",
    "type",
    "job_id",
    "link",
    "score",
    "grade",
    "verdict",
    "salary_state",
    "referral_readiness",
    "flags",
    "reasons",
    "source_ref",
)


def render_queue_csv(audited: list[AuditedListing]) -> str:
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=QUEUE_COLUMNS)
    writer.writeheader()
    for rank, item in enumerate(queue_order(audited), start=1):
        listing = item.listing
        writer.writerow(
            {
                "queue_rank": rank,
                "company": scrub(listing.company),
                "title": scrub(listing.title),
                "location": scrub(listing.location),
                "location_tier": item.location_label,
                "type": scrub(listing.type),
                "job_id": scrub(listing.job_id),
                "link": scrub(listing.link),
                "score": item.score,
                "grade": item.grade,
                "verdict": item.verdict,
                "salary_state": item.salary_state,
                "referral_readiness": item.referral_readiness,
                "flags": ";".join(f.code for f in item.flags),
                "reasons": scrub(item.reasons),
                "source_ref": listing.ref,
            }
        )
    return buffer.getvalue()


def _pct(part: int, whole: int) -> str:
    return f"{part} of {whole} ({100 * part / whole:.1f}%)" if whole else "0 of 0"


def render_audit_markdown(
    audited: list[AuditedListing],
    input_counts: dict[str, int],
    duplicate_count: int,
    as_of: date,
    salary_floor_lpa: float,
) -> str:
    total_in = sum(input_counts.values())
    total = len(audited)
    flag_counts = Counter(f.code for item in audited for f in item.flags)
    verdict_counts = Counter(item.verdict for item in audited)
    grade_counts = Counter(item.grade for item in audited)
    salary_counts = Counter(item.salary_state for item in audited)
    tier_counts = Counter(item.location_label for item in audited)
    readiness_counts = Counter(item.referral_readiness for item in audited)
    companies = len({item.listing.company.lower() for item in audited if item.listing.company})

    lines: list[str] = []
    lines.append("# Opportunity Integrity Audit Report")
    lines.append("")
    lines.append(f"Run date (audit date): {as_of.isoformat()}")
    lines.append("")
    lines.append("## Inputs")
    lines.append("")
    for name, count in input_counts.items():
        lines.append(f"- `{name}`: {count} rows")
    lines.append(f"- Total input rows: {total_in}")
    lines.append(f"- Exact duplicates removed: {duplicate_count}")
    lines.append(f"- Listings audited after deduplication: {total}")
    lines.append(f"- Distinct companies: {companies}")
    lines.append("")
    lines.append("## Verdicts")
    lines.append("")
    for verdict in ("apply", "verify first", "skip"):
        lines.append(f"- {verdict}: {_pct(verdict_counts.get(verdict, 0), total)}")
    lines.append("")
    lines.append("## Integrity grades")
    lines.append("")
    for grade in ("A", "B", "C", "D", "E"):
        lines.append(f"- Grade {grade}: {_pct(grade_counts.get(grade, 0), total)}")
    lines.append("")
    lines.append("## Findings")
    lines.append("")
    lines.append("| Flag | Listings affected |")
    lines.append("| --- | --- |")
    for code, count in flag_counts.most_common():
        lines.append(f"| {code} | {_pct(count, total)} |")
    lines.append("")
    lines.append(f"## Salary against the {salary_floor_lpa:g} LPA floor")
    lines.append("")
    for state in ("meets_floor", "straddles_floor", "below_floor", "undisclosed"):
        lines.append(f"- {state}: {_pct(salary_counts.get(state, 0), total)}")
    lines.append("")
    lines.append("## Location tiers")
    lines.append("")
    for tier in ("Bengaluru", "Hyderabad", "remote", "other"):
        lines.append(f"- {tier}: {_pct(tier_counts.get(tier, 0), total)}")
    lines.append("")
    lines.append("## Referral readiness")
    lines.append("")
    for state, count in readiness_counts.most_common():
        lines.append(f"- {state}: {_pct(count, total)}")
    lines.append("")
    lines.append("## Caveats")
    lines.append("")
    lines.append(
        "The source files have no dedicated salary, deadline, fee, "
        "experience or posted-date columns. Those signals are parsed "
        "from free-text notes, so an undisclosed salary means the notes "
        "recorded none, not that the employer published none. Freshness "
        "is judged from recorded dates only; no listing page was fetched "
        "for this report. Raw notes and referral contact details are "
        "excluded from every output."
    )
    lines.append("")
    return "\n".join(lines)
