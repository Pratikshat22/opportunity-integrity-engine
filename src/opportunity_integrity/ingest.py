"""CSV ingestion and deduplication.

Input files are expected to carry some subset of the known columns
(company, title, location, type, job_id, link, track, status,
referral_route, notes). Unknown columns are ignored on purpose: fields
such as referral contact names must never reach public outputs.
"""

from __future__ import annotations

import csv
import re
from pathlib import Path

from .models import Listing

KNOWN_COLUMNS = (
    "company",
    "title",
    "location",
    "type",
    "job_id",
    "link",
    "track",
    "status",
    "referral_route",
    "notes",
)

PLACEHOLDER_JOB_IDS = {"", "not shown", "n/a", "na", "none", "-", "unknown", "tbd"}


def has_real_job_id(job_id: str) -> bool:
    return job_id.strip().lower() not in PLACEHOLDER_JOB_IDS


def load_listings(paths: list[Path]) -> tuple[list[Listing], dict[str, int]]:
    """Load every CSV, returning listings and per-file row counts."""
    listings: list[Listing] = []
    counts: dict[str, int] = {}
    for path in paths:
        with path.open(newline="", encoding="utf-8-sig") as handle:
            rows = list(csv.DictReader(handle))
        counts[path.name] = len(rows)
        for index, row in enumerate(rows, start=1):
            values = {
                column: (row.get(column) or "").strip()
                for column in KNOWN_COLUMNS
            }
            listings.append(
                Listing(source_file=path.name, source_row=index, **values)
            )
    return listings, counts


def _normalise(text: str) -> str:
    text = text.lower().replace("bangalore", "bengaluru")
    return re.sub(r"[^a-z0-9]+", " ", text).strip()


def _is_specific_link(link: str) -> bool:
    """A link points at one listing, not a company or search page."""
    lowered = link.lower()
    if not lowered.startswith("http"):
        return False
    generic_markers = ("/company/", "/jobs/?", "/jobs?", "search", "/careers/?")
    if any(marker in lowered for marker in generic_markers):
        return False
    # A bare domain or a short path is a landing page, not a listing.
    path = re.sub(r"^https?://[^/]+", "", lowered).strip("/")
    return len(path) >= 4


def dedup_key(listing: Listing) -> tuple[str, str] | None:
    """Conservative identity key.

    Two rows are the same listing only when they share a real Job ID at
    the same company, or the exact same specific listing URL. Similar
    titles at the same company are flagged as possible duplicates by the
    checks instead of being silently merged, because employers do run
    several near-identical openings at once.
    """
    if has_real_job_id(listing.job_id):
        return ("job_id", f"{_normalise(listing.company)}|{listing.job_id.strip().lower()}")
    if _is_specific_link(listing.link):
        return ("link", listing.link.strip().lower().rstrip("/"))
    return None


def _completeness(listing: Listing) -> int:
    fields = (
        listing.company,
        listing.title,
        listing.location,
        listing.type,
        listing.job_id if has_real_job_id(listing.job_id) else "",
        listing.link,
        listing.notes,
    )
    return sum(1 for value in fields if value)


def deduplicate(
    listings: list[Listing],
) -> tuple[list[Listing], list[tuple[Listing, Listing]]]:
    """Split listings into kept rows and (duplicate, kept) pairs.

    When copies collide, the most complete record is kept so the audit
    works from the richest data available.
    """
    groups: dict[tuple[str, str], list[Listing]] = {}
    unkeyed: list[Listing] = []
    for listing in listings:
        key = dedup_key(listing)
        if key is None:
            unkeyed.append(listing)
        else:
            groups.setdefault(key, []).append(listing)

    kept: list[Listing] = list(unkeyed)
    duplicates: list[tuple[Listing, Listing]] = []
    for group in groups.values():
        group.sort(key=_completeness, reverse=True)
        kept.append(group[0])
        duplicates.extend((copy, group[0]) for copy in group[1:])
    return kept, duplicates


def possible_duplicate_refs(listings: list[Listing]) -> dict[str, list[str]]:
    """Map each listing ref to refs sharing company, title and location."""
    buckets: dict[tuple[str, str, str], list[Listing]] = {}
    for listing in listings:
        key = (
            _normalise(listing.company),
            _normalise(listing.title),
            _normalise(listing.location),
        )
        if all(key):
            buckets.setdefault(key, []).append(listing)
    result: dict[str, list[str]] = {}
    for group in buckets.values():
        if len(group) > 1:
            for listing in group:
                result[listing.ref] = [other.ref for other in group if other is not listing]
    return result
