"""Data structures shared across the engine."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date


@dataclass(frozen=True)
class AuditConfig:
    """Personal audit settings. Defaults match the profile in the README."""

    salary_floor_lpa: float = 12.0
    graduation: date = date(2027, 7, 31)
    stale_after_days: int = 45
    # Location tiers, best first. Matching is substring based on the
    # normalised location text.
    location_tiers: tuple[tuple[str, ...], ...] = (
        ("bengaluru", "bangalore"),
        ("hyderabad",),
        ("remote",),
    )


@dataclass
class Listing:
    """One row from an input CSV, normalised but not yet audited."""

    source_file: str
    source_row: int  # 1-based data row number inside the source file
    company: str = ""
    title: str = ""
    location: str = ""
    type: str = ""
    job_id: str = ""
    link: str = ""
    track: str = ""
    status: str = ""
    referral_route: str = ""
    notes: str = ""

    @property
    def ref(self) -> str:
        return f"{self.source_file}#{self.source_row}"


@dataclass
class Flag:
    """A single audit finding with its score deduction and reason."""

    code: str
    deduction: int
    reason: str
    hard_blocker: bool = False


@dataclass
class AuditedListing:
    listing: Listing
    flags: list[Flag] = field(default_factory=list)
    location_tier: int = 3
    location_label: str = "other"
    referral_readiness: str = "unknown"
    salary_state: str = "undisclosed"
    duplicate_of: str = ""  # ref of the kept listing, when this is a copy

    @property
    def score(self) -> int:
        return max(0, 100 - sum(f.deduction for f in self.flags))

    @property
    def grade(self) -> str:
        s = self.score
        if s >= 85:
            return "A"
        if s >= 70:
            return "B"
        if s >= 55:
            return "C"
        if s >= 40:
            return "D"
        return "E"

    @property
    def verdict(self) -> str:
        if self.duplicate_of or any(f.hard_blocker for f in self.flags):
            return "skip"
        if self.score < 70:
            return "verify first"
        return "apply"

    @property
    def reasons(self) -> str:
        if not self.flags:
            return "No issues found in the recorded data."
        return "; ".join(f.reason for f in self.flags)
