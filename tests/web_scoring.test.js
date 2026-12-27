"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const OI = require("../docs/scoring.js");

const CFG = {
  salaryFloorLpa: 12,
  preferredLocations: ["Bengaluru", "Hyderabad", "Remote"],
  experienceYears: 0,
  degreeKeywords: ["physics", "computer science", "science"],
  graduationDate: "2027-07-31",
  asOf: "2026-12-27"
};
const clean = {
  company: "Example Cloud", title: "Associate Data Analyst", location: "Bengaluru",
  type: "Full-time", jobId: "EC-1042", link: "https://example.com/careers/jobs/EC-1042",
  referralRoute: "linkedin-referral", salaryText: "Rs14-18 LPA",
  experienceText: "0-2 years", degreeText: "Any quantitative degree",
  notes: "Posted 20 Dec 2026. Python and SQL."
};

test("clean listing applies with a high score", () => {
  const [a] = OI.auditListings([clean], CFG);
  assert.equal(a.verdict, "Apply");
  assert.ok(a.score >= 85, `score ${a.score}`);
  assert.equal(a.salaryState, "meets_floor");
  assert.match(a.referralReadiness, /Referral ready/);
  assert.equal(a.referralChecklist.length, 6);
});

test("fee trap is a hard blocker forcing Skip", () => {
  const [a] = OI.auditListings([{ ...clean, notes: "Registration fee Rs500. Posted 20 Dec 2026." }], CFG);
  assert.equal(a.verdict, "Skip");
  assert.ok(a.flags.some(f => f.code === "fee_trap" && f.hardBlocker));
});

test("fee-free exemption is respected", () => {
  const [a] = OI.auditListings([{ ...clean, notes: "No fee. Women fully exempt. Posted 20 Dec 2026." }], CFG);
  assert.ok(!a.flags.some(f => f.code === "fee_trap"));
});

test("expired deadline and below-floor salary are flagged", () => {
  const [a] = OI.auditListings([{ ...clean, salaryText: "Rs7-9 LPA", deadline: "20 Dec 2026" }], CFG);
  assert.equal(a.verdict, "Skip");
  assert.ok(a.flags.some(f => f.code === "closed_or_expired"));
  assert.ok(a.flags.some(f => f.code === "salary_below_floor"));
});

test("salary floor commentary is not a disclosed salary", () => {
  assert.equal(OI.parseSalaryLpa("pay vs Rs12 LPA unverified"), null);
  assert.deepEqual(OI.parseSalaryLpa("Rs14-18 LPA"), { low: 14, high: 18, currency: "INR_LPA" });
  assert.equal(OI.parseSalaryLpa("INR 1,200,000 per annum").low, 12);
});

test("missing Job ID, board link and degree stretch reduce score", () => {
  const [a] = OI.auditListings([{
    ...clean, jobId: "not shown", link: "https://www.linkedin.com/jobs/view/123",
    degreeText: "B.Tech only", salaryText: "", experienceText: "3+ years"
  }], CFG);
  const codes = a.flags.map(f => f.code);
  for (const code of ["missing_job_id", "board_link", "degree_stretch", "salary_undisclosed", "experience_stretch_high"]) {
    assert.ok(codes.includes(code), code);
  }
  assert.notEqual(a.verdict, "Apply");
});

test("exact duplicate is skipped and ranked last", () => {
  const audited = OI.auditListings([clean, { ...clean }], CFG);
  assert.equal(audited[0].verdict, "Apply");
  assert.equal(audited[1].verdict, "Skip");
  assert.ok(audited[1].flags.some(f => f.code === "duplicate_exact"));
});

test("possible duplicate is flagged but not hard-blocked", () => {
  const audited = OI.auditListings([
    clean,
    { ...clean, jobId: "EC-2042", link: "https://example.com/careers/jobs/EC-2042" }
  ], CFG);
  assert.ok(audited.some(a => a.flags.some(f => f.code === "possible_duplicate" && !f.hardBlocker)));
});

test("location preference is configurable", () => {
  const pune = { ...clean, location: "Pune" };
  const [mismatch] = OI.auditListings([pune], CFG);
  assert.ok(mismatch.flags.some(f => f.code === "location_mismatch"));
  const [match] = OI.auditListings([pune], { ...CFG, preferredLocations: ["Pune"] });
  assert.ok(!match.flags.some(f => f.code === "location_mismatch"));
});

test("CSV parser handles quotes, aliases and extra columns", () => {
  const csv = 'company,job_title,city,job_id,url,salary,notes,source\n'
    + 'Example Cloud,"Analyst, Data",Bengaluru,EC-1,https://example.com/jobs/EC-1,Rs14-18 LPA,"Python, SQL",board\n';
  const rows = OI.parseCsv(csv);
  assert.equal(rows.length, 1);
  assert.equal(rows[0].title, "Analyst, Data");
  assert.equal(rows[0].location, "Bengaluru");
  assert.match(rows[0].notes, /board/);
});

test("paste parser extracts identity, salary, deadline and location", () => {
  const listing = OI.parseListingText([
    "Associate Business Analyst", "Example Fintech", "Location: Bengaluru",
    "Job ID: EF-2027-118", "https://example.com/careers/jobs/EF-2027-118",
    "Salary: Rs13-17 LPA", "Experience: 0-2 years", "Deadline: 15 Jan 2027"
  ].join("\n"));
  assert.equal(listing.company, "Example Fintech");
  assert.equal(listing.jobId, "EF-2027-118");
  assert.equal(listing.location, "Bengaluru");
  const [a] = OI.auditListings([listing], CFG);
  assert.equal(a.salaryState, "meets_floor");
  assert.equal(a.deadline, "2027-01-15");
});

test("exports contain verdicts, flags and privacy note", () => {
  const audited = OI.auditListings(OI.SAMPLE_LISTINGS, CFG);
  const summary = OI.summarize(audited);
  assert.equal(summary.total, 5);
  assert.ok(summary.feeTraps >= 1);
  assert.match(OI.toCsv(audited), /rank,company,title/);
  assert.match(OI.toCsv(audited), /fee_trap/);
  const json = JSON.parse(OI.toJson(audited, CFG));
  assert.equal(json.summary.total, 5);
  assert.match(json.privacy, /No listing data was uploaded/);
  assert.match(OI.toMarkdown(audited, CFG), /# Opportunity Integrity Report/);
  assert.match(OI.toMarkdown(audited, CFG), /never pay to apply/i);
});

test("experience parser ignores graduation years", () => {
  assert.equal(OI.minExperienceYears("Graduating in 2027, 0-2 years experience"), 0);
  assert.equal(OI.minExperienceYears("Minimum 3 years"), 3);
  assert.equal(OI.minExperienceYears("Fresher welcome"), 0);
});
