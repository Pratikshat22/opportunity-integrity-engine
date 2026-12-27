"""Static executive dashboard generated from the audit outputs.

Reads ``reports/audit-report.md`` and ``reports/apply-queue.csv`` (the
exact files the CLI writes) and renders one self-contained HTML page:
no JavaScript, no external assets, no invented numbers. Every figure
on the page is parsed from those two files, so regenerating the audit
and rerunning this module keeps the dashboard honest by construction.

Usage:
    PYTHONPATH=src python3 -m opportunity_integrity.dashboard reports
"""

from __future__ import annotations

import csv
import html
import re
import sys
from pathlib import Path

_COUNT_RE = re.compile(r"(\d+) of (\d+) \(([\d.]+)%\)")


def _parse_counts(section_lines: list[str]) -> dict[str, tuple[int, int, float]]:
    out: dict[str, tuple[int, int, float]] = {}
    for line in section_lines:
        m = _COUNT_RE.search(line)
        if not m:
            continue
        label = line.split(":")[0].strip(" -|").strip()
        if label:
            out[label] = (int(m.group(1)), int(m.group(2)), float(m.group(3)))
    return out


def parse_audit_report(text: str) -> dict:
    """Extract headline numbers from audit-report.md. Raises on missing data."""
    def need(pattern: str, name: str) -> str:
        m = re.search(pattern, text)
        if not m:
            raise ValueError(f"audit report is missing: {name}")
        return m.group(1)

    sections: dict[str, list[str]] = {}
    current = ""
    for line in text.splitlines():
        if line.startswith("## "):
            current = line[3:].strip()
            sections[current] = []
        elif current:
            sections[current].append(line)

    findings = {}
    for line in sections.get("Findings", []):
        m = re.match(r"\|\s*([\w_]+)\s*\|\s*(\d+) of (\d+) \(([\d.]+)%\)", line)
        if m:
            findings[m.group(1)] = (int(m.group(2)), int(m.group(3)), float(m.group(4)))

    salary_key = next((k for k in sections if k.startswith("Salary against")), "")
    return {
        "run_date": need(r"Run date \(audit date\): (\S+)", "run date"),
        "input_rows": int(need(r"Total input rows: (\d+)", "input rows")),
        "duplicates_removed": int(need(r"Exact duplicates removed: (\d+)", "duplicates")),
        "listings": int(need(r"Listings audited after deduplication: (\d+)", "listings")),
        "companies": int(need(r"Distinct companies: (\d+)", "companies")),
        "verdicts": _parse_counts(sections.get("Verdicts", [])),
        "grades": _parse_counts(sections.get("Integrity grades", [])),
        "findings": findings,
        "salary": _parse_counts(sections.get(salary_key, [])),
        "locations": _parse_counts(sections.get("Location tiers", [])),
        "readiness": _parse_counts(sections.get("Referral readiness", [])),
    }


def load_queue(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def _bar(label: str, count: int, total: int, pct: float, cls: str = "") -> str:
    width = max(0.0, min(100.0, pct))
    return (
        f'<div class="bar-row"><span class="bar-label">{html.escape(label)}</span>'
        f'<span class="bar-track"><span class="bar-fill {cls}" style="width:{width:.1f}%"></span></span>'
        f'<span class="bar-value">{count} of {total} ({pct:.1f}%)</span></div>'
    )


def _kpi(value: str, label: str, note: str) -> str:
    return (
        f'<div class="kpi"><div class="kpi-value">{html.escape(value)}</div>'
        f'<div class="kpi-label">{html.escape(label)}</div>'
        f'<div class="kpi-note">{html.escape(note)}</div></div>'
    )


FINDING_LABELS = {
    "salary_undisclosed": "No salary recorded",
    "no_date_signal": "No date signal (freshness unknowable)",
    "missing_job_id": "Missing Job ID",
    "not_referral_ready": "Not referral ready",
    "location_other": "Outside preferred locations",
    "board_link": "Job-board copy, not employer page",
    "experience_stretch": "Asks 2+ years experience",
    "degree_stretch": "Degree list is a stretch",
    "aggregator_link": "Aggregator mirror link",
    "closed_or_expired": "Already expired or closed",
    "salary_below_floor": "Recorded pay below 12 LPA floor",
    "possible_duplicate": "Possible duplicate",
    "fee_trap": "Application fee (hard blocker)",
}


def render_dashboard_html(report: dict, queue: list[dict[str, str]]) -> str:
    total = report["listings"]
    v = report["verdicts"]
    f = report["findings"]
    salary = report["salary"]
    readiness = report["readiness"]

    def pct_of(d: dict, key: str) -> float:
        return d.get(key, (0, total, 0.0))[2]

    def count_of(d: dict, key: str) -> int:
        return d.get(key, (0, total, 0.0))[0]

    apply_pct = pct_of(v, "apply")
    verify_pct = pct_of(v, "verify first")
    donut = (
        f"background: conic-gradient(#1a7f4b 0 {apply_pct:.1f}%, "
        f"#e0a100 {apply_pct:.1f}% {apply_pct + verify_pct:.1f}%, "
        f"#c0392b {apply_pct + verify_pct:.1f}% 100%)"
    )

    kpis = "".join([
        _kpi(str(total), "listings audited", f'across {report["companies"]} companies'),
        _kpi(f"{count_of(v, 'apply')}", "apply verdicts", f"{apply_pct:.1f}% of pipeline, ranked first"),
        _kpi(f"{pct_of(f, 'salary_undisclosed'):.1f}%", "no salary recorded",
             f"{count_of(f, 'salary_undisclosed')} of {total} cannot be checked vs 12 LPA floor"),
        _kpi(f"{pct_of(f, 'missing_job_id'):.1f}%", "missing Job ID",
             f"{count_of(f, 'missing_job_id')} of {total} cannot be quoted in a referral"),
        _kpi(f"{count_of(readiness, 'referral ready (Job ID recorded)')}",
             "referral ready", f"{pct_of(readiness, 'referral ready (Job ID recorded)'):.1f}% actionable today"),
        _kpi(f"{count_of(f, 'closed_or_expired')}", "expired / closed",
             f"plus {count_of(f, 'fee_trap')} fee traps removed from the queue top"),
    ])

    verdict_bars = "".join(
        _bar(name.title(), *v[name], cls={"apply": "ok", "verify first": "warn", "skip": "bad"}[name])
        for name in ("apply", "verify first", "skip") if name in v
    )
    grade_bars = "".join(
        _bar(name, *report["grades"][name]) for name in sorted(report["grades"])
    )
    finding_bars = "".join(
        _bar(FINDING_LABELS.get(code, code), count, tot, pct,
             cls="bad" if code in ("closed_or_expired", "fee_trap") else "warn")
        for code, (count, tot, pct) in
        sorted(f.items(), key=lambda kv: -kv[1][0])[:10]
    )
    salary_bars = "".join(
        _bar(name.replace("_", " ").title(), *salary[name],
             cls={"meets_floor": "ok", "below_floor": "bad", "undisclosed": "warn"}.get(name, ""))
        for name in ("meets_floor", "straddles_floor", "below_floor", "undisclosed")
        if name in salary
    )
    location_bars = "".join(
        _bar(name.title(), *report["locations"][name])
        for name in ("Bengaluru", "Hyderabad", "remote", "other")
        if name in report["locations"]
    )
    readiness_bars = "".join(
        _bar(name, count, tot, pct, cls="ok" if name.startswith("referral ready") else "")
        for name, (count, tot, pct) in
        sorted(readiness.items(), key=lambda kv: -kv[1][0])
    )

    top_rows = "".join(
        "<tr>"
        f"<td>{html.escape(r['queue_rank'])}</td>"
        f"<td>{html.escape(r['company'])}</td>"
        f"<td>{html.escape(r['title'])}</td>"
        f"<td>{html.escape(r['location_tier'])}</td>"
        f"<td>{html.escape(r['score'])} ({html.escape(r['grade'])})</td>"
        f"<td>{html.escape(r['verdict'])}</td>"
        "</tr>"
        for r in queue[:10]
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Opportunity Integrity Engine — Executive Dashboard</title>
<style>
  :root {{ --ink:#14213d; --muted:#5b6b82; --line:#d9e1ec; --bg:#f6f8fb; --card:#fff; }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; font-family:Georgia,'Times New Roman',serif; background:var(--bg); color:var(--ink); }}
  header {{ background:var(--ink); color:#fff; padding:2.2rem 1.5rem 1.8rem; }}
  header h1 {{ margin:0 0 .4rem; font-size:1.9rem; letter-spacing:.01em; }}
  header p {{ margin:.2rem 0; color:#c8d4e6; max-width:56rem; line-height:1.5; }}
  main {{ max-width:72rem; margin:0 auto; padding:1.5rem; }}
  .kpis {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(10.5rem,1fr)); gap:1rem; }}
  .kpi {{ background:var(--card); border:1px solid var(--line); border-top:4px solid var(--ink);
          border-radius:.5rem; padding:1rem; }}
  .kpi-value {{ font-size:2rem; font-weight:700; }}
  .kpi-label {{ font-weight:700; margin:.15rem 0; }}
  .kpi-note {{ color:var(--muted); font-size:.85rem; line-height:1.4; }}
  section {{ background:var(--card); border:1px solid var(--line); border-radius:.5rem;
             padding:1.2rem 1.4rem; margin-top:1rem; }}
  h2 {{ margin:.1rem 0 .8rem; font-size:1.15rem; }}
  .split {{ display:grid; grid-template-columns:1fr 1fr; gap:1rem; }}
  @media (max-width:44rem) {{ .split {{ grid-template-columns:1fr; }} }}
  .donut-wrap {{ display:flex; align-items:center; gap:1.2rem; flex-wrap:wrap; }}
  .donut {{ width:9rem; height:9rem; border-radius:50%; flex:none;
            -webkit-mask:radial-gradient(circle, transparent 58%, #000 59%);
                    mask:radial-gradient(circle, transparent 58%, #000 59%); }}
  .bar-row {{ display:grid; grid-template-columns:minmax(9rem,1.2fr) 2fr minmax(8.5rem,auto);
              gap:.7rem; align-items:center; padding:.28rem 0; font-size:.92rem; }}
  .bar-track {{ background:#e8edf4; border-radius:1rem; height:.65rem; overflow:hidden; }}
  .bar-fill {{ display:block; height:100%; background:#33507e; border-radius:1rem; }}
  .bar-fill.ok {{ background:#1a7f4b; }} .bar-fill.warn {{ background:#e0a100; }}
  .bar-fill.bad {{ background:#c0392b; }}
  .bar-value {{ color:var(--muted); text-align:right; white-space:nowrap; }}
  table {{ width:100%; border-collapse:collapse; font-size:.92rem; }}
  th, td {{ text-align:left; padding:.45rem .5rem; border-bottom:1px solid var(--line); }}
  th {{ color:var(--muted); font-weight:700; }}
  .insight {{ font-size:1.02rem; line-height:1.6; }}
  footer {{ color:var(--muted); font-size:.85rem; line-height:1.55; padding:1rem 0 2rem; }}
</style>
</head>
<body>
<header>
  <h1>Opportunity Integrity Engine</h1>
  <p>An audit of a real job-search pipeline: {total} listings from
  {report['companies']} companies, every one checked for expiry, fees,
  missing Job IDs, salary opacity, eligibility stretch and referral
  readiness — then re-ranked so the cleanest, actionable roles come first.</p>
  <p>Audit date: {html.escape(report['run_date'])} · Input rows:
  {report['input_rows']} · Exact duplicates removed:
  {report['duplicates_removed']} · Generated from
  <code>reports/audit-report.md</code> and <code>reports/apply-queue.csv</code></p>
</header>
<main>
  <div class="kpis">{kpis}</div>

  <section>
    <h2>The headline finding</h2>
    <p class="insight">The pipeline was not short of opportunities; it was
    short of <em>actionable</em> ones. {count_of(f, 'salary_undisclosed')} of
    {total} listings ({pct_of(f, 'salary_undisclosed'):.1f}%) record no salary,
    so they cannot be checked against the 12 LPA floor before time is spent.
    {count_of(f, 'missing_job_id')} ({pct_of(f, 'missing_job_id'):.1f}%) have no
    Job ID to quote in a referral request, and only
    {count_of(readiness, 'referral ready (Job ID recorded)')}
    ({pct_of(readiness, 'referral ready (Job ID recorded)'):.1f}%) are referral
    ready today. The engine turns that hidden rot into a ranked queue with a
    written reason for every deduction — no black box.</p>
  </section>

  <div class="split">
    <section>
      <h2>Verdicts</h2>
      <div class="donut-wrap">
        <div class="donut" style="{donut}" role="img"
             aria-label="Apply {apply_pct:.1f} percent, verify first {verify_pct:.1f} percent"></div>
        <div style="flex:1;min-width:14rem">{verdict_bars}</div>
      </div>
    </section>
    <section><h2>Integrity grades</h2>{grade_bars}</section>
  </div>

  <section><h2>Top findings (exceptions with evidence)</h2>{finding_bars}</section>

  <div class="split">
    <section><h2>Salary vs 12 LPA floor</h2>{salary_bars}</section>
    <section><h2>Location mix</h2>{location_bars}</section>
  </div>

  <section><h2>Referral readiness</h2>{readiness_bars}</section>

  <section>
    <h2>Top of the ranked apply queue</h2>
    <table>
      <thead><tr><th>#</th><th>Company</th><th>Role</th><th>Tier</th>
      <th>Score</th><th>Verdict</th></tr></thead>
      <tbody>{top_rows}</tbody>
    </table>
    <p>Full ranked queue with per-listing flags and reasons:
    <code>reports/apply-queue.csv</code> ({len(queue)} rows).</p>
  </section>

  <footer>
    Honest limits: salary, deadline, fee and experience signals are parsed
    from free-text notes in the source trackers. “No salary recorded” means
    the notes recorded none — it does not prove the employer published none.
    No listing page was fetched for this audit, so freshness is judged from
    recorded dates only. Raw notes and referral contact details are excluded
    from every output by design (column allowlist + output scrubbing).
  </footer>
</main>
</body>
</html>
"""


def build_dashboard(reports_dir: Path) -> Path:
    report = parse_audit_report(
        (reports_dir / "audit-report.md").read_text(encoding="utf-8"))
    queue = load_queue(reports_dir / "apply-queue.csv")
    out = reports_dir / "executive-dashboard.html"
    out.write_text(render_dashboard_html(report, queue), encoding="utf-8")
    return out


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    reports_dir = Path(args[0]) if args else Path("reports")
    print(build_dashboard(reports_dir))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
