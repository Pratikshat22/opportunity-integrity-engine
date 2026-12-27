"""The audit checks.

The source CSVs have no dedicated salary, deadline, fee, experience or
posted-date columns, so those signals are parsed from the free-text
notes field with deliberately narrow patterns. When a signal is absent
the listing gets a missing-data flag instead of an invented value.

Scoring is a transparent deduction table (see DEDUCTIONS). A listing
starts at 100 and loses points per finding; hard blockers force a
"skip" verdict regardless of score.
"""

from __future__ import annotations

import re
from datetime import date
from urllib.parse import urlparse

from .ingest import has_real_job_id
from .models import AuditConfig, AuditedListing, Flag, Listing

DEDUCTIONS = {
    "fee_trap": 40,
    "closed_or_expired": 40,
    "ineligible_status": 40,
    "salary_below_floor": 25,
    "graduation_mismatch": 20,
    "missing_job_id": 12,
    "generic_link": 12,
    "missing_link": 15,
    "aggregator_link": 6,
    "board_link": 4,
    "salary_undisclosed": 8,
    "salary_straddles_floor": 5,
    "experience_stretch_high": 15,
    "experience_stretch": 8,
    "degree_stretch": 6,
    "stale_listing": 10,
    "no_date_signal": 4,
    "possible_duplicate": 6,
    "location_other": 6,
    "location_remote": 2,
    "missing_type": 3,
    "missing_location": 8,
    "not_referral_ready": 5,
}

AGGREGATOR_DOMAINS = (
    "getmereferred.com",
    "joinsaarthi.com",
    "koluvu.ai",
    "rezifi.com",
    "landed.jobs",
    "sponsorjobs.co",
    "internhunt.eu",
    "builtin.com",
)
BOARD_DOMAINS = (
    "linkedin.com",
    "unstop.com",
    "internshala.com",
    "naukri.com",
    "indeed.",
    "glassdoor.",
    "wellfound.com",
    "foundit.",
)

MONTHS = {
    name: index
    for index, name in enumerate(
        ("jan", "feb", "mar", "apr", "may", "jun",
         "jul", "aug", "sep", "oct", "nov", "dec"),
        start=1,
    )
}
_DATE_RE = re.compile(
    r"\b(\d{1,2})\s*(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s*(20\d{2})?\b"
    r"|\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s+(\d{1,2})(?:st|nd|rd|th)?,?\s*(20\d{2})?\b",
    re.IGNORECASE,
)


def _parse_date(match: re.Match, as_of: date) -> date | None:
    groups = match.groups()
    if groups[0] is not None:
        day, month, year = int(groups[0]), MONTHS[groups[1].lower()], groups[2]
    else:
        month, day, year = MONTHS[groups[3].lower()], int(groups[4]), groups[5]
    try:
        return date(int(year) if year else as_of.year, month, day)
    except ValueError:
        return None


def _dates_near(notes: str, keywords: tuple[str, ...], as_of: date) -> list[date]:
    """Dates that appear shortly after one of the keywords.

    Negated mentions are skipped: "no deadline shown; verified live
    26 Dec 2026" records a verification date, not a deadline, and
    treating it as one would wrongly expire a live listing.
    """
    found: list[date] = []
    lowered = notes.lower()
    for keyword in keywords:
        # Word boundaries matter: "pay not disclosed" must not match
        # the deadline keyword "close".
        for hit in re.finditer(r"\b" + re.escape(keyword) + r"\b", lowered):
            before = lowered[max(0, hit.start() - 16): hit.start()]
            if re.search(r"\b(no|not|without)\s+(?:\w+/\s*)?$", before):
                continue
            window = notes[hit.end(): hit.end() + 40]
            if re.match(r"\s*(?:/\w+\s+)?(?:not shown|not stated|not disclosed|unknown)\b",
                        window, re.IGNORECASE):
                continue
            match = _DATE_RE.search(window)
            if match:
                parsed = _parse_date(match, as_of)
                if parsed:
                    found.append(parsed)
    return found


def _flag(code: str, reason: str, hard: bool = False) -> Flag:
    return Flag(code=code, deduction=DEDUCTIONS[code], reason=reason, hard_blocker=hard)


# ---------------------------------------------------------------- checks

def check_identity(listing: Listing) -> list[Flag]:
    flags: list[Flag] = []
    if not has_real_job_id(listing.job_id):
        flags.append(_flag(
            "missing_job_id",
            "No Job ID recorded, so the listing cannot be matched to an "
            "official requisition or a referral form",
        ))
    link = listing.link.strip()
    if not link.startswith("http"):
        flags.append(_flag("missing_link", "No usable application link recorded"))
        return flags
    host = urlparse(link).netloc.lower()
    path = urlparse(link).path.strip("/")
    if "/company/" in link or len(path) < 4:
        flags.append(_flag(
            "generic_link",
            "Link leads to a company or landing page, not the specific listing",
        ))
    elif any(domain in host for domain in AGGREGATOR_DOMAINS):
        flags.append(_flag(
            "aggregator_link",
            "Link is an aggregator mirror, not the employer's own posting",
        ))
    elif any(domain in host for domain in BOARD_DOMAINS):
        flags.append(_flag(
            "board_link",
            "Link is a job board copy; the employer's page is the source of truth",
        ))
    return flags


_FEE_FREE_RE = re.compile(
    r"fee\s*:\s*none|no fee|fee[-\s]?free|women (?:fully )?exempt|exempt.*fee",
    re.IGNORECASE,
)
_FEE_RE = re.compile(
    r"fee blocker|application fee|registration fee|exam fee|"
    r"fee\s*:\s*(?:rs\.?|inr|₹|\d)|fee of\s*(?:rs\.?|inr|₹|\d)|"
    r"pay[^.;]{0,30}(?:to apply|for applying|registration)",
    re.IGNORECASE,
)


def check_fee(listing: Listing) -> list[Flag]:
    notes = listing.notes
    if _FEE_FREE_RE.search(notes):
        return []
    if _FEE_RE.search(notes):
        return [_flag(
            "fee_trap",
            "Notes record an application or registration fee; a zero-budget "
            "search should skip or seek a waiver first",
            hard=True,
        )]
    return []


def check_freshness(listing: Listing, as_of: date, config: AuditConfig) -> list[Flag]:
    flags: list[Flag] = []
    status = listing.status.lower()
    notes = listing.notes
    if "ineligible" in status:
        flags.append(_flag(
            "ineligible_status",
            "Tracker status already marks this listing ineligible",
            hard=True,
        ))
    if "closed" in status or re.search(r"\bno longer (?:posted|available|open)\b", notes, re.I):
        flags.append(_flag(
            "closed_or_expired",
            "Listing is recorded as closed or no longer posted",
            hard=True,
        ))
        return flags

    deadlines = _dates_near(
        notes, ("closes", "close", "closing", "deadline", "apply by", "last date"), as_of
    )
    past = [d for d in deadlines if d < as_of]
    future = [d for d in deadlines if d >= as_of]
    if past and not future:
        flags.append(_flag(
            "closed_or_expired",
            f"Recorded deadline {max(past).isoformat()} has passed as of {as_of.isoformat()}",
            hard=True,
        ))
        return flags

    posted = _dates_near(
        notes,
        ("posted", "published", "verified live", "seen live", "still listed", "checked"),
        as_of,
    )
    if posted:
        newest = max(posted)
        age = (as_of - newest).days
        if age > config.stale_after_days and not future:
            flags.append(_flag(
                "stale_listing",
                f"Newest date signal is {newest.isoformat()}, {age} days before "
                f"the audit date, with no future deadline recorded",
            ))
    elif not deadlines:
        flags.append(_flag(
            "no_date_signal",
            "No posted date or deadline recorded, so freshness cannot be judged",
        ))
    return flags


_SALARY_RANGE_RE = re.compile(
    r"(?:rs\.?|inr|₹)?\s*(\d+(?:\.\d+)?)\s*(?:-|–|to)\s*(\d+(?:\.\d+)?)\s*lpa",
    re.IGNORECASE,
)
# Aggregator style ranges such as "Rs7.9-11L typical for role".
_SALARY_LAKH_RANGE_RE = re.compile(
    r"(?:rs\.?|inr|₹)\s*(\d+(?:\.\d+)?)\s*(?:-|–|to)\s*(\d+(?:\.\d+)?)\s*l(?![a-z])",
    re.IGNORECASE,
)
_SALARY_SINGLE_RE = re.compile(
    r"(?:rs\.?|inr|₹)\s*(\d+(?:\.\d+)?)\s*lpa", re.IGNORECASE
)
# Commentary about the floor itself, for example "pay vs Rs12 LPA
# unverified" or "below Rs12 LPA target flag". These phrases must be
# removed before parsing or the floor value looks like a disclosed salary.
_FLOOR_COMMENTARY_RE = re.compile(
    r"(?:vs\.?|below|under|above|against|at/below|>|<)\s*"
    r"(?:rs\.?|inr|₹)?\s*\d+(?:\.\d+)?\s*lpa(?:\s*target)?",
    re.IGNORECASE,
)


def parse_salary_lpa(notes: str) -> tuple[float, float] | None:
    """Extract an explicit LPA range from notes, or None.

    Mentions such as "pay unverified vs 12 LPA" or "below 12 LPA flag"
    are commentary about the floor, not a disclosed salary, so they are
    stripped first, and a bare number only counts when it carries a
    currency marker or forms a range.
    """
    notes = _FLOOR_COMMENTARY_RE.sub(" ", notes)
    match = _SALARY_RANGE_RE.search(notes) or _SALARY_LAKH_RANGE_RE.search(notes)
    if match:
        low, high = float(match.group(1)), float(match.group(2))
        return (min(low, high), max(low, high))
    match = _SALARY_SINGLE_RE.search(notes)
    if match:
        value = float(match.group(1))
        return (value, value)
    return None


def check_salary(listing: Listing, config: AuditConfig) -> tuple[list[Flag], str]:
    salary = parse_salary_lpa(listing.notes)
    floor = config.salary_floor_lpa
    if salary is None:
        return [_flag(
            "salary_undisclosed",
            f"No salary recorded, so the listing cannot be checked against "
            f"the {floor:g} LPA floor before time is spent on it",
        )], "undisclosed"
    low, high = salary
    if high < floor:
        return [_flag(
            "salary_below_floor",
            f"Recorded pay tops out at {high:g} LPA, below the {floor:g} LPA floor",
        )], "below_floor"
    if low < floor:
        return [_flag(
            "salary_straddles_floor",
            f"Recorded pay range {low:g} to {high:g} LPA straddles the "
            f"{floor:g} LPA floor, so the offer level matters",
        )], "straddles_floor"
    return [], "meets_floor"


_EXPERIENCE_RE = re.compile(
    r"(\d+(?:\.\d+)?)\s*(?:-|–|to|\+)?\s*(?:\d+(?:\.\d+)?)?\s*(?:yrs?|years?)\b",
    re.IGNORECASE,
)


def min_experience_years(notes: str) -> float | None:
    """Smallest stated experience minimum, ignoring graduation years."""
    values = []
    for match in _EXPERIENCE_RE.finditer(notes):
        value = float(match.group(1))
        if value <= 15:  # larger numbers are calendar years, not experience
            values.append(value)
    return min(values) if values else None


def check_eligibility(
    listing: Listing, as_of: date, config: AuditConfig
) -> list[Flag]:
    flags: list[Flag] = []
    notes = listing.notes
    lowered = notes.lower()

    minimum = min_experience_years(notes)
    if minimum is not None and minimum >= 3:
        flags.append(_flag(
            "experience_stretch_high",
            f"Listing asks for at least {minimum:g} years of experience, a "
            "large stretch for a final-year student",
        ))
    elif minimum is not None and minimum >= 2:
        flags.append(_flag(
            "experience_stretch",
            f"Listing asks for at least {minimum:g} years of experience, "
            "above entry level",
        ))

    # Graduation cut-offs that end before the July 2027 graduation date.
    cutoff_patterns = (
        r"graduat\w*[^.;]{0,30}?(?:by|before|in)\s+"
        r"(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s+(20\d{2})",
        r"degree (?:complete|completed|before)[^.;]{0,20}?"
        r"(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s+(20\d{2})",
    )
    for pattern in cutoff_patterns:
        match = re.search(pattern, lowered)
        if match:
            cutoff = date(int(match.group(2)), MONTHS[match.group(1)], 1)
            if cutoff < config.graduation.replace(day=1):
                flags.append(_flag(
                    "graduation_mismatch",
                    f"Listing expects graduation by {cutoff.strftime('%B %Y')}, "
                    f"before the {config.graduation.strftime('%B %Y')} graduation date",
                ))
            break

    if re.search(r"\bdegree stretch\b|\bphysics stretch\b", lowered):
        flags.append(_flag(
            "degree_stretch",
            "Notes mark the stated degree list as a stretch for an "
            "M.Sc. Physics profile, so eligibility needs an argument",
        ))
    return flags


def location_tier(location: str, config: AuditConfig) -> tuple[int, str]:
    lowered = location.lower()
    labels = ("Bengaluru", "Hyderabad", "remote")
    for tier, markers in enumerate(config.location_tiers):
        if any(marker in lowered for marker in markers):
            return tier, labels[tier] if tier < len(labels) else "other"
    return len(config.location_tiers), "other"


def check_location(listing: Listing, config: AuditConfig) -> tuple[list[Flag], int, str]:
    if not listing.location:
        return [_flag("missing_location", "No location recorded")], 3, "other"
    tier, label = location_tier(listing.location, config)
    if tier == 3:
        return [_flag(
            "location_other",
            f"Location {listing.location} is outside the Bengaluru, "
            "Hyderabad and remote preference order",
        )], tier, label
    if tier == 2:
        return [_flag(
            "location_remote",
            "Remote role, ranked after Bengaluru and Hyderabad in the "
            "stated preference order",
        )], tier, label
    return [], tier, label


def referral_readiness(listing: Listing) -> tuple[str, list[Flag]]:
    """Can this listing be acted on through a referral right away?"""
    route = listing.referral_route.strip().lower()
    status = listing.status.strip().lower()
    if status in ("referral-requested", "referral-received"):
        return "referral in progress", []
    if route == "direct":
        return "direct apply", []
    if route == "list-only":
        return "list only, not ready", [_flag(
            "not_referral_ready",
            "Listing is parked as list-only, with no application route chosen",
        )]
    if route:
        if has_real_job_id(listing.job_id):
            return "referral ready (Job ID recorded)", []
        return "referral route noted, Job ID missing", [_flag(
            "not_referral_ready",
            "A referral route is noted but there is no Job ID to quote in "
            "the referral request",
        )]
    if has_real_job_id(listing.job_id):
        return "no route recorded, Job ID present", []
    return "no route recorded", [_flag(
        "not_referral_ready",
        "No referral route and no Job ID recorded",
    )]


def audit_listing(
    listing: Listing,
    as_of: date,
    config: AuditConfig,
    possible_duplicates: list[str] | None = None,
) -> AuditedListing:
    audited = AuditedListing(listing=listing)
    audited.flags.extend(check_identity(listing))
    audited.flags.extend(check_fee(listing))
    audited.flags.extend(check_freshness(listing, as_of, config))
    salary_flags, audited.salary_state = check_salary(listing, config)
    audited.flags.extend(salary_flags)
    audited.flags.extend(check_eligibility(listing, as_of, config))
    location_flags, audited.location_tier, audited.location_label = check_location(
        listing, config
    )
    audited.flags.extend(location_flags)
    audited.referral_readiness, referral_flags = referral_readiness(listing)
    audited.flags.extend(referral_flags)
    if not listing.type:
        audited.flags.append(_flag("missing_type", "Employment type not recorded"))
    if possible_duplicates:
        audited.flags.append(_flag(
            "possible_duplicate",
            "Another row shares this company, title and location "
            f"({', '.join(possible_duplicates)}); confirm it is a separate opening",
        ))
    audited.flags.sort(key=lambda f: f.deduction, reverse=True)
    return audited
