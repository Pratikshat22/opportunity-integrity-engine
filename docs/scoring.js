/*
 * Opportunity Integrity Engine — browser scoring core.
 * Pure functions, no network, no storage. The same file runs in the
 * browser (window.OpportunityIntegrity) and under Node for tests.
 * Scoring mirrors the Python engine's transparent deduction table.
 */
(function (root, factory) {
  const api = factory();
  if (typeof module === "object" && module.exports) module.exports = api;
  root.OpportunityIntegrity = api;
})(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  const DEDUCTIONS = {
    fee_trap: 40,
    closed_or_expired: 40,
    ineligible_status: 40,
    duplicate_exact: 40,
    salary_below_floor: 25,
    graduation_mismatch: 20,
    missing_link: 15,
    experience_stretch_high: 15,
    personal_contact_only: 15,
    missing_job_id: 12,
    generic_link: 12,
    stale_listing: 10,
    salary_undisclosed: 8,
    experience_stretch: 8,
    missing_location: 8,
    aggregator_link: 6,
    degree_stretch: 6,
    possible_duplicate: 6,
    location_mismatch: 6,
    salary_straddles_floor: 5,
    not_referral_ready: 5,
    board_link: 4,
    no_date_signal: 4,
    salary_currency_unconverted: 4,
    missing_type: 3,
    location_remote: 2
  };

  const AGGREGATOR_DOMAINS = [
    "getmereferred.com", "joinsaarthi.com", "koluvu.ai", "rezifi.com",
    "landed.jobs", "sponsorjobs.co", "internhunt.eu", "builtin.com"
  ];
  const BOARD_DOMAINS = [
    "linkedin.com", "unstop.com", "internshala.com", "naukri.com",
    "indeed.", "glassdoor.", "wellfound.com", "foundit."
  ];
  const MONTHS = {
    jan: 0, feb: 1, mar: 2, apr: 3, may: 4, jun: 5,
    jul: 6, aug: 7, sep: 8, oct: 9, nov: 10, dec: 11
  };
  const KNOWN_PLACES = [
    "Bengaluru", "Bangalore", "Hyderabad", "Remote", "Mumbai", "Pune",
    "Delhi", "New Delhi", "Gurugram", "Gurgaon", "Noida", "Chennai",
    "Kolkata", "Ahmedabad", "Jaipur", "Kochi", "Coimbatore", "Indore",
    "Lucknow", "Chandigarh", "Bhubaneswar", "Visakhapatnam", "Mysuru",
    "Mangalore", "Surathkal", "London", "Singapore", "Dubai", "Berlin",
    "Amsterdam", "Toronto", "New York", "San Francisco", "Seattle"
  ];

  const DEFAULT_CONFIG = {
    salaryFloorLpa: 12,
    preferredLocations: ["Bengaluru", "Hyderabad", "Remote"],
    experienceYears: 0,
    degreeKeywords: ["physics", "computer science", "science", "mathematics", "statistics"],
    graduationDate: "2027-07-31",
    staleAfterDays: 45,
    asOf: null // defaults to today at audit time
  };

  function clean(value) {
    return String(value == null ? "" : value).replace(/\s+/g, " ").trim();
  }
  function lower(value) { return clean(value).toLowerCase(); }
  function isRealJobId(value) {
    const v = lower(value);
    return Boolean(v) && !["not shown", "unknown", "n/a", "na", "-", "none", "not stated"].includes(v);
  }
  function parseDateValue(value, asOf) {
    const text = clean(value);
    if (!text) return null;
    let m = text.match(/\b(20\d{2})-(\d{1,2})-(\d{1,2})\b/);
    if (m) return safeDate(+m[1], +m[2] - 1, +m[3]);
    m = text.match(/\b(\d{1,2})[\/](\d{1,2})[\/](20\d{2})\b/); // dd/mm/yyyy
    if (m) return safeDate(+m[3], +m[2] - 1, +m[1]);
    m = text.match(/\b(\d{1,2})(?:st|nd|rd|th)?\s+(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s*,?\s*(20\d{2})?\b/i);
    if (m) return safeDate(m[3] ? +m[3] : asOf.getFullYear(), MONTHS[m[2].toLowerCase()], +m[1]);
    m = text.match(/\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s+(\d{1,2})(?:st|nd|rd|th)?\s*,?\s*(20\d{2})?\b/i);
    if (m) return safeDate(m[3] ? +m[3] : asOf.getFullYear(), MONTHS[m[1].toLowerCase()], +m[2]);
    return null;
  }
  function safeDate(y, mo, d) {
    const dt = new Date(Date.UTC(y, mo, d));
    return dt.getUTCFullYear() === y && dt.getUTCMonth() === mo && dt.getUTCDate() === d ? dt : null;
  }
  function isoDate(dt) { return dt ? dt.toISOString().slice(0, 10) : ""; }
  function datesNear(text, keywords, asOf) {
    const found = [];
    const hay = String(text || "");
    const low = hay.toLowerCase();
    keywords.forEach(function (keyword) {
      const re = new RegExp("\\b" + keyword.replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + "\\b", "gi");
      let hit;
      while ((hit = re.exec(low)) !== null) {
        const before = low.slice(Math.max(0, hit.index - 16), hit.index);
        if (/\b(no|not|without)\s+(?:\w+\/\s*)?$/.test(before)) continue;
        const windowText = hay.slice(hit.index + keyword.length, hit.index + keyword.length + 48);
        if (/^\s*(?:\/\w+\s+)?(?:not shown|not stated|not disclosed|unknown)\b/i.test(windowText)) continue;
        const parsed = parseDateValue(windowText, asOf);
        if (parsed) found.push(parsed);
      }
    });
    return found;
  }

  function parseSalaryLpa(text) {
    let notes = String(text || "");
    // Strip floor commentary such as "pay vs 12 LPA unverified".
    notes = notes.replace(/(?:vs\.?|below|under|above|against|at\/below|>|<)\s*(?:rs\.?|inr|₹)?\s*\d+(?:\.\d+)?\s*lpa(?:\s*target)?/gi, " ");
    let m = notes.match(/(?:rs\.?|inr|₹)?\s*(\d+(?:\.\d+)?)\s*(?:-|–|—|to)\s*(\d+(?:\.\d+)?)\s*lpa\b/i)
      || notes.match(/(?:rs\.?|inr|₹)\s*(\d+(?:\.\d+)?)\s*(?:-|–|—|to)\s*(\d+(?:\.\d+)?)\s*l(?![a-z])/i)
      || notes.match(/(\d+(?:\.\d+)?)\s*(?:-|–|—|to)\s*(\d+(?:\.\d+)?)\s*(?:lakh|lakhs)\b/i);
    if (m) {
      const a = parseFloat(m[1]), b = parseFloat(m[2]);
      return { low: Math.min(a, b), high: Math.max(a, b), currency: "INR_LPA" };
    }
    m = notes.match(/(?:rs\.?|inr|₹)\s*(\d+(?:\.\d+)?)\s*lpa\b/i)
      || notes.match(/\b(\d+(?:\.\d+)?)\s*lpa\b/i)
      || notes.match(/\b(\d+(?:\.\d+)?)\s*(?:lakh|lakhs)(?:\s*(?:per annum|p\.?a\.?|annually))?\b/i);
    if (m) {
      const v = parseFloat(m[1]);
      return { low: v, high: v, currency: "INR_LPA" };
    }
    // Annual INR amounts: ₹12,00,000 / INR 1,200,000 per annum.
    m = notes.match(/(?:rs\.?|inr|₹)\s*([\d,]{6,})(?:\s*(?:per annum|p\.?a\.?|annually|\/year))?/i);
    if (m) {
      const annual = parseFloat(m[1].replace(/,/g, ""));
      if (annual >= 100000) return { low: annual / 100000, high: annual / 100000, currency: "INR_LPA" };
    }
    if (/\$\s*\d+(?:\.\d+)?\s*k\b/i.test(notes) || /\busd\s*\d/i.test(notes)) {
      return { low: null, high: null, currency: "USD_UNCONVERTED" };
    }
    return null;
  }

  function minExperienceYears(text) {
    const hay = String(text || "");
    if (/\bfresher(?:s)?\b|\bentry[-\s]?level\b|\bno (?:prior )?experience (?:required|needed)\b/i.test(hay)
        && !/\b[1-9]\d*\s*(?:\+|-|–|to)?\s*(?:\d+\s*)?(?:yrs?|years?)\b/i.test(hay)) return 0;
    const values = [];
    const re = /(\d+(?:\.\d+)?)\s*(?:-|–|—|to|\+)?\s*(?:\d+(?:\.\d+)?)?\s*(?:yrs?|years?)\b/gi;
    let m;
    while ((m = re.exec(hay)) !== null) {
      const v = parseFloat(m[1]);
      if (v <= 15) values.push(v);
    }
    return values.length ? Math.min.apply(null, values) : null;
  }

  function flag(code, reason, hard) {
    return { code: code, deduction: DEDUCTIONS[code], reason: reason, hardBlocker: Boolean(hard) };
  }

  function locationTier(location, config) {
    const loc = lower(location);
    const prefs = (config.preferredLocations || []).map(lower).filter(Boolean);
    for (let i = 0; i < prefs.length; i++) {
      const pref = prefs[i];
      const aliases = pref === "bengaluru" ? ["bengaluru", "bangalore"]
        : pref === "bangalore" ? ["bangalore", "bengaluru"] : [pref];
      if (aliases.some(function (a) { return loc.includes(a); })) return i;
    }
    return prefs.length; // outside preferences
  }

  function referralChecklist(listing) {
    const hasId = isRealJobId(listing.jobId);
    const hasLink = /^https?:\/\//i.test(clean(listing.link));
    const route = lower(listing.referralRoute);
    return [
      { label: "Official listing link saved", done: hasLink, hint: hasLink ? "Open it once more before asking anyone." : "Find the employer's own posting, not only a mirror." },
      { label: "Job ID ready to quote", done: hasId, hint: hasId ? "Quote this exact ID in the referral request." : "Search the official portal by title and copy the requisition ID." },
      { label: "Company, title and location confirmed", done: Boolean(clean(listing.company) && clean(listing.title) && clean(listing.location)), hint: "A referrer should not have to guess which opening you mean." },
      { label: "Route chosen: referral or direct apply", done: Boolean(route), hint: route ? "Route recorded: " + clean(listing.referralRoute) + "." : "Decide before messaging anyone; one clear ask per person." },
      { label: "Tailored resume ready for this role", done: false, hint: "Tick this yourself when the role-specific resume is final." },
      { label: "One short, specific message drafted", done: false, hint: "Name the role, Job ID, location and your strongest proof point." }
    ];
  }

  function auditListing(listing, config, context) {
    const cfg = Object.assign({}, DEFAULT_CONFIG, config || {});
    const asOf = cfg.asOf ? parseDateValue(cfg.asOf, new Date()) || new Date() : new Date();
    const asOfUtc = safeDate(asOf.getFullYear(), asOf.getMonth(), asOf.getDate()) || asOf;
    const flags = [];
    const text = [listing.title, listing.company, listing.location, listing.type,
      listing.status, listing.salaryText, listing.experienceText, listing.degreeText,
      listing.notes].join(" ");
    const notes = [listing.notes, listing.salaryText, listing.experienceText, listing.degreeText].join(" ");

    // Identity and link quality
    if (!isRealJobId(listing.jobId)) {
      flags.push(flag("missing_job_id", "No Job ID recorded, so the listing cannot be matched to an official requisition or a referral form."));
    }
    const link = clean(listing.link);
    if (!/^https?:\/\//i.test(link)) {
      flags.push(flag("missing_link", "No usable application link recorded."));
    } else {
      let host = "", path = "";
      try { const u = new URL(link); host = u.hostname.toLowerCase(); path = u.pathname.replace(/^\/+|\/+$/g, ""); } catch (e) { /* treated below */ }
      if (!host) flags.push(flag("missing_link", "Application link could not be parsed as a web address."));
      else if (link.includes("/company/") || path.length < 4) flags.push(flag("generic_link", "Link leads to a company or landing page, not the specific listing."));
      else if (AGGREGATOR_DOMAINS.some(function (d) { return host.includes(d); })) flags.push(flag("aggregator_link", "Link is an aggregator mirror, not the employer's own posting."));
      else if (BOARD_DOMAINS.some(function (d) { return host.includes(d); })) flags.push(flag("board_link", "Link is a job-board copy; the employer's page is the source of truth."));
    }
    if (/\b(?:whatsapp|telegram)\s+(?:only|to apply|us|me)\b/i.test(text)
        || /[\w.+-]+@(?:gmail|yahoo|hotmail|outlook)\.com/i.test(text) && !/^https?:\/\//i.test(link)) {
      flags.push(flag("personal_contact_only", "Application appears to run through a personal chat or free email account, a common scam pattern. Verify on the employer's official site first."));
    }

    // Fee trap
    const feeFree = /fee\s*:\s*none|no fee|fee[-\s]?free|women (?:fully )?exempt|exempt[^.;]{0,20}fee/i.test(notes);
    if (!feeFree && /fee blocker|application fee|registration fee|exam fee|training fee|security deposit|refundable deposit|fee\s*:\s*(?:rs\.?|inr|₹|\d)|fee of\s*(?:rs\.?|inr|₹|\d)|pay[^.;]{0,30}(?:to apply|for applying|registration|deposit)/i.test(notes)) {
      flags.push(flag("fee_trap", "Listing records an application, registration, training or deposit fee. Legitimate employers do not charge candidates to apply; skip or seek a written waiver first.", true));
    }

    // Freshness
    const status = lower(listing.status);
    let deadline = listing.deadline ? parseDateValue(listing.deadline, asOfUtc) : null;
    const deadlineDates = datesNear(notes, ["closes", "close", "closing", "deadline", "apply by", "last date"], asOfUtc);
    if (!deadline && deadlineDates.length) deadline = deadlineDates.sort(function (a, b) { return b - a; })[0];
    let posted = listing.postedDate ? parseDateValue(listing.postedDate, asOfUtc) : null;
    const postedDates = datesNear(notes, ["posted", "published", "verified live", "seen live", "still listed", "checked"], asOfUtc);
    if (!posted && postedDates.length) posted = postedDates.sort(function (a, b) { return b - a; })[0];

    if (status.includes("ineligible")) {
      flags.push(flag("ineligible_status", "Status already marks this listing ineligible.", true));
    }
    if (status.includes("closed") || /\bno longer (?:posted|available|open|accepting)\b/i.test(notes)) {
      flags.push(flag("closed_or_expired", "Listing is recorded as closed or no longer posted.", true));
    } else if (deadline && deadline < asOfUtc) {
      flags.push(flag("closed_or_expired", "Recorded deadline " + isoDate(deadline) + " has passed as of " + isoDate(asOfUtc) + ".", true));
    } else if (posted) {
      const age = Math.round((asOfUtc - posted) / 86400000);
      if (age > cfg.staleAfterDays && !(deadline && deadline >= asOfUtc)) {
        flags.push(flag("stale_listing", "Newest date signal is " + isoDate(posted) + ", " + age + " days before the audit date, with no future deadline recorded."));
      }
    } else if (!deadline) {
      flags.push(flag("no_date_signal", "No posted date or deadline recorded, so freshness cannot be judged."));
    }

    // Salary vs floor
    const salary = parseSalaryLpa(notes);
    let salaryState = "undisclosed";
    if (!salary) {
      flags.push(flag("salary_undisclosed", "No salary recorded, so the listing cannot be checked against your " + cfg.salaryFloorLpa + " LPA floor before time is spent on it."));
    } else if (salary.currency === "USD_UNCONVERTED") {
      salaryState = "disclosed_unconverted";
      flags.push(flag("salary_currency_unconverted", "Salary is stated in USD and was not converted, so it cannot be checked against your LPA floor automatically."));
    } else if (salary.high < cfg.salaryFloorLpa) {
      salaryState = "below_floor";
      flags.push(flag("salary_below_floor", "Recorded pay tops out at " + salary.high + " LPA, below your " + cfg.salaryFloorLpa + " LPA floor."));
    } else if (salary.low < cfg.salaryFloorLpa) {
      salaryState = "straddles_floor";
      flags.push(flag("salary_straddles_floor", "Recorded pay range " + salary.low + " to " + salary.high + " LPA straddles your " + cfg.salaryFloorLpa + " LPA floor, so the offer level matters."));
    } else {
      salaryState = "meets_floor";
    }

    // Experience and degree stretch
    const minExp = minExperienceYears([listing.experienceText, listing.notes].join(" "));
    const userExp = Number(cfg.experienceYears) || 0;
    if (minExp !== null && minExp >= userExp + 3) {
      flags.push(flag("experience_stretch_high", "Listing asks for at least " + minExp + " years of experience, a large stretch from your stated " + userExp + " years."));
    } else if (minExp !== null && minExp >= userExp + 2) {
      flags.push(flag("experience_stretch", "Listing asks for at least " + minExp + " years of experience, above your stated " + userExp + " years."));
    }
    const degreeText = lower([listing.degreeText, listing.notes].join(" "));
    const userDegrees = (cfg.degreeKeywords || []).map(lower).filter(Boolean);
    const restrictiveDegree = /\b(?:b\.?\s?tech|b\.?\s?e\.?|be\/btech|btech only|engineering degree only|mba only|ca only|cpa only)\b/.test(degreeText);
    const degreeMatches = userDegrees.some(function (k) { return degreeText.includes(k); });
    if (/\bdegree stretch\b|\bphysics stretch\b/.test(degreeText) || (restrictiveDegree && !degreeMatches)) {
      flags.push(flag("degree_stretch", "Stated degree list looks restrictive for your profile, so eligibility needs an explicit argument or confirmation."));
    }
    // Graduation cut-off
    if (cfg.graduationDate) {
      const grad = parseDateValue(cfg.graduationDate, asOfUtc);
      const m = lower(notes).match(/graduat\w*[^.;]{0,30}?(?:by|before|in)\s+(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s+(20\d{2})/);
      if (grad && m) {
        const cutoff = safeDate(+m[2], MONTHS[m[1]], 1);
        if (cutoff && cutoff < safeDate(grad.getUTCFullYear(), grad.getUTCMonth(), 1)) {
          flags.push(flag("graduation_mismatch", "Listing expects graduation by " + isoDate(cutoff).slice(0, 7) + ", before your graduation date " + cfg.graduationDate + "."));
        }
      }
    }

    // Location
    const tier = locationTier(listing.location, cfg);
    const prefCount = (cfg.preferredLocations || []).filter(Boolean).length;
    if (!clean(listing.location)) {
      flags.push(flag("missing_location", "No location recorded."));
    } else if (tier >= prefCount) {
      if (/\bremote\b/i.test(listing.location)) {
        flags.push(flag("location_remote", "Remote role, outside your stated location preference order."));
      } else {
        flags.push(flag("location_mismatch", "Location " + clean(listing.location) + " is outside your preference order (" + (cfg.preferredLocations || []).join(", ") + ")."));
      }
    }
    if (!clean(listing.type)) flags.push(flag("missing_type", "Employment type not recorded."));

    // Duplicates (context supplied by auditListings)
    let duplicateOf = "";
    if (context && context.exactDuplicateOf) {
      duplicateOf = context.exactDuplicateOf;
      flags.push(flag("duplicate_exact", "Exact duplicate of " + duplicateOf + " (same company and Job ID, or same listing link). Keep one record.", true));
    } else if (context && context.possibleDuplicates && context.possibleDuplicates.length) {
      flags.push(flag("possible_duplicate", "Another row shares this company, title and location (" + context.possibleDuplicates.join(", ") + "); confirm it is a separate opening."));
    }

    // Referral readiness
    const route = lower(listing.referralRoute);
    let readiness;
    if (["referral-requested", "referral-received", "referral requested", "referral received"].includes(route)) readiness = "Referral in progress";
    else if (route === "direct") readiness = "Direct apply";
    else if (route && isRealJobId(listing.jobId)) readiness = "Referral ready (Job ID recorded)";
    else if (route) {
      readiness = "Referral route noted, Job ID missing";
      flags.push(flag("not_referral_ready", "A referral route is noted but there is no Job ID to quote in the referral request."));
    } else if (isRealJobId(listing.jobId)) readiness = "No route recorded, Job ID present";
    else {
      readiness = "No route recorded";
      flags.push(flag("not_referral_ready", "No referral route and no Job ID recorded."));
    }

    flags.sort(function (a, b) { return b.deduction - a.deduction; });
    const score = Math.max(0, 100 - flags.reduce(function (s, f) { return s + f.deduction; }, 0));
    const grade = score >= 85 ? "A" : score >= 70 ? "B" : score >= 55 ? "C" : score >= 40 ? "D" : "E";
    const hard = flags.some(function (f) { return f.hardBlocker; });
    const verdict = hard ? "Skip" : score < 70 ? "Verify first" : "Apply";

    const nextActions = [];
    if (verdict === "Skip") nextActions.push("Do not spend application time unless the hard blocker is proven wrong on the official posting.");
    if (flags.some(function (f) { return f.code === "missing_job_id"; })) nextActions.push("Find the official requisition and copy its Job ID.");
    if (flags.some(function (f) { return ["missing_link", "generic_link", "aggregator_link", "board_link"].includes(f.code); })) nextActions.push("Replace the link with the employer's own listing page.");
    if (salaryState === "undisclosed") nextActions.push("Check pay on the official posting or ask before investing in a long form.");
    if (flags.some(function (f) { return f.code === "degree_stretch" || f.code.startsWith("experience_stretch"); })) nextActions.push("Confirm eligibility in writing or prepare a proof-led stretch argument.");
    if (verdict === "Apply") nextActions.push("Apply or request the referral now, quoting the Job ID.");
    if (!nextActions.length) nextActions.push("Verify the flagged items, then decide.");

    return {
      listing: listing,
      score: score,
      grade: grade,
      verdict: verdict,
      flags: flags,
      salary: salary,
      salaryState: salaryState,
      minExperienceYears: minExp,
      deadline: deadline ? isoDate(deadline) : "",
      postedDate: posted ? isoDate(posted) : "",
      locationTier: tier,
      referralReadiness: readiness,
      referralChecklist: referralChecklist(listing),
      nextActions: nextActions,
      duplicateOf: duplicateOf
    };
  }

  function listingRef(listing, index) {
    return clean(listing.company || "Listing") + " — " + clean(listing.title || "Untitled") + " (#" + (index + 1) + ")";
  }

  function auditListings(listings, config) {
    const exactSeen = new Map();
    const possibleSeen = new Map();
    const contexts = listings.map(function (listing, index) {
      const company = lower(listing.company);
      const exactKey = isRealJobId(listing.jobId)
        ? "id:" + company + "|" + lower(listing.jobId)
        : (/^https?:\/\//i.test(clean(listing.link)) ? "link:" + lower(listing.link).replace(/\/$/, "") : "");
      const possibleKey = [company, lower(listing.title), lower(listing.location)].join("|");
      const ctx = { exactDuplicateOf: "", possibleDuplicates: [] };
      if (exactKey && exactSeen.has(exactKey)) ctx.exactDuplicateOf = exactSeen.get(exactKey);
      else if (exactKey) exactSeen.set(exactKey, listingRef(listing, index));
      if (!ctx.exactDuplicateOf && company && clean(listing.title)) {
        if (possibleSeen.has(possibleKey)) ctx.possibleDuplicates = [possibleSeen.get(possibleKey)];
        else possibleSeen.set(possibleKey, listingRef(listing, index));
      }
      return ctx;
    });
    const audited = listings.map(function (listing, i) { return auditListing(listing, config, contexts[i]); });
    const verdictOrder = { "Apply": 0, "Verify first": 1, "Skip": 2 };
    audited.sort(function (a, b) {
      return verdictOrder[a.verdict] - verdictOrder[b.verdict]
        || a.locationTier - b.locationTier
        || b.score - a.score
        || String(a.deadline || "9999").localeCompare(String(b.deadline || "9999"));
    });
    audited.forEach(function (item, i) { item.rank = i + 1; });
    return audited;
  }

  function summarize(audited) {
    const total = audited.length;
    const count = function (fn) { return audited.filter(fn).length; };
    const companies = new Set(audited.map(function (a) { return lower(a.listing.company); }).filter(Boolean));
    return {
      total: total,
      companies: companies.size,
      apply: count(function (a) { return a.verdict === "Apply"; }),
      verifyFirst: count(function (a) { return a.verdict === "Verify first"; }),
      skip: count(function (a) { return a.verdict === "Skip"; }),
      feeTraps: count(function (a) { return a.flags.some(function (f) { return f.code === "fee_trap"; }); }),
      expiredOrClosed: count(function (a) { return a.flags.some(function (f) { return f.code === "closed_or_expired"; }); }),
      missingJobId: count(function (a) { return a.flags.some(function (f) { return f.code === "missing_job_id"; }); }),
      salaryUndisclosed: count(function (a) { return a.salaryState === "undisclosed"; }),
      referralReady: count(function (a) { return a.referralReadiness.startsWith("Referral ready"); }),
      averageScore: total ? Math.round(audited.reduce(function (s, a) { return s + a.score; }, 0) / total) : 0
    };
  }

  // ---------- CSV ----------
  function parseCsv(text) {
    const rows = [];
    let row = [], cell = "", quoted = false;
    const src = String(text || "").replace(/^\uFEFF/, "");
    for (let i = 0; i < src.length; i++) {
      const ch = src[i], next = src[i + 1];
      if (quoted) {
        if (ch === '"' && next === '"') { cell += '"'; i++; }
        else if (ch === '"') quoted = false;
        else cell += ch;
      } else if (ch === '"') quoted = true;
      else if (ch === ",") { row.push(cell); cell = ""; }
      else if (ch === "\n" || ch === "\r") {
        if (ch === "\r" && next === "\n") i++;
        row.push(cell); cell = "";
        if (row.some(function (c) { return clean(c); })) rows.push(row);
        row = [];
      } else cell += ch;
    }
    row.push(cell);
    if (row.some(function (c) { return clean(c); })) rows.push(row);
    if (!rows.length) return [];
    const headers = rows[0].map(function (h) { return lower(h).replace(/[^a-z0-9]+/g, "_").replace(/^_|_$/g, ""); });
    const aliases = {
      company: ["company", "employer", "organisation", "organization"],
      title: ["title", "job_title", "role", "position", "job"],
      location: ["location", "city", "work_location"],
      type: ["type", "employment_type", "job_type"],
      jobId: ["job_id", "jobid", "requisition_id", "req_id", "id"],
      link: ["link", "url", "apply_link", "application_link", "job_url"],
      status: ["status", "stage"],
      referralRoute: ["referral_route", "route", "referral", "apply_route"],
      salaryText: ["salary", "pay", "ctc", "compensation", "salary_text"],
      experienceText: ["experience", "experience_required", "years_experience"],
      degreeText: ["degree", "education", "qualification", "eligibility"],
      deadline: ["deadline", "apply_by", "closing_date", "last_date"],
      postedDate: ["posted_date", "posted", "published_date", "date_posted"],
      notes: ["notes", "note", "description", "details", "jd", "job_description"]
    };
    return rows.slice(1).map(function (cells, index) {
      const record = { sourceRow: index + 2 };
      Object.keys(aliases).forEach(function (field) {
        const idx = headers.findIndex(function (h) { return aliases[field].includes(h); });
        record[field] = idx >= 0 ? clean(cells[idx]) : "";
      });
      // Keep unmapped text as notes so fee/deadline signals are not lost.
      const mapped = new Set();
      Object.values(aliases).forEach(function (list) { list.forEach(function (a) { mapped.add(a); }); });
      const extra = headers.map(function (h, i) { return mapped.has(h) ? "" : clean(cells[i]); }).filter(Boolean).join("; ");
      if (extra) record.notes = clean(record.notes + "; " + extra);
      return record;
    }).filter(function (r) { return r.company || r.title || r.link || r.notes; });
  }

  // ---------- Paste-a-listing parser ----------
  function labelled(text, labels) {
    for (const label of labels) {
      const re = new RegExp("^\\s*" + label + "\\s*[:\\-]\\s*(.+)$", "im");
      const m = String(text).match(re);
      if (m) return clean(m[1]);
    }
    return "";
  }
  function parseListingText(text) {
    const raw = String(text || "").trim();
    const lines = raw.split(/\r?\n/).map(clean).filter(Boolean);
    const url = (raw.match(/https?:\/\/[^\s)]+/i) || [""])[0].replace(/[.,;]+$/, "");
    const jobId = labelled(raw, ["job id", "requisition id", "req id", "job requisition"])
      || (raw.match(/\b(?:job\s*id|requisition\s*id|req\.?\s*id)\s*[:#-]?\s*([A-Za-z0-9][A-Za-z0-9\-_\/]{2,})/i) || [])[1]
      || "";
    let location = labelled(raw, ["location", "work location", "city"]);
    if (!location) {
      const found = KNOWN_PLACES.filter(function (place) {
        return new RegExp("\\b" + place.replace(/ /g, "\\s+") + "\\b", "i").test(raw);
      });
      location = found.slice(0, 2).join(", ");
    }
    let company = labelled(raw, ["company", "employer", "organisation", "organization"]);
    let title = labelled(raw, ["title", "job title", "role", "position"]);
    if (!title && lines.length) title = lines[0].slice(0, 120);
    if (!company && lines.length > 1 && lines[1].length <= 80 && !/https?:|salary|experience|location/i.test(lines[1])) {
      company = lines[1].replace(/\s*[|•·-]\s*.*$/, "");
    }
    const salaryMatch = raw.match(/(?:salary|ctc|compensation|pay)\s*[:\-]?\s*([^\n;]{0,60})/i);
    const expMatch = raw.match(/(?:experience|exp\.?)\s*[:\-]?\s*([^\n;]{0,60})/i);
    const degreeMatch = raw.match(/(?:education|degree|qualification|eligibility)\s*[:\-]?\s*([^\n;]{0,100})/i);
    return {
      company: company,
      title: title,
      location: location,
      type: labelled(raw, ["type", "employment type", "job type"])
        || (/\binternship\b/i.test(raw) ? "Internship" : /\bfull[-\s]?time\b/i.test(raw) ? "Full-time" : /\bcontract\b/i.test(raw) ? "Contract" : ""),
      jobId: clean(jobId),
      link: url,
      status: labelled(raw, ["status"]),
      referralRoute: labelled(raw, ["referral route", "route"]),
      salaryText: salaryMatch ? clean(salaryMatch[1]) : "",
      experienceText: expMatch ? clean(expMatch[1]) : "",
      degreeText: degreeMatch ? clean(degreeMatch[1]) : "",
      deadline: labelled(raw, ["deadline", "apply by", "closing date", "last date"]),
      postedDate: labelled(raw, ["posted", "posted date", "published"]),
      notes: raw
    };
  }

  // ---------- Exports ----------
  function csvCell(value) {
    const s = String(value == null ? "" : value);
    return /[",\n]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s;
  }
  function toCsv(audited) {
    const header = ["rank", "company", "title", "location", "type", "job_id", "link",
      "score", "grade", "verdict", "salary_state", "deadline", "referral_readiness",
      "flags", "reasons", "next_actions"];
    const lines = [header.join(",")];
    audited.forEach(function (a) {
      lines.push([
        a.rank, a.listing.company, a.listing.title, a.listing.location, a.listing.type,
        a.listing.jobId, a.listing.link, a.score, a.grade, a.verdict, a.salaryState,
        a.deadline, a.referralReadiness,
        a.flags.map(function (f) { return f.code + "(-" + f.deduction + ")"; }).join("; "),
        a.flags.map(function (f) { return f.reason; }).join(" ") || "No issues found in the recorded data.",
        a.nextActions.join(" ")
      ].map(csvCell).join(","));
    });
    return lines.join("\n") + "\n";
  }
  function toJson(audited, config) {
    return JSON.stringify({
      product: "Opportunity Integrity Engine",
      generatedAt: new Date().toISOString(),
      privacy: "Generated locally in the browser. No listing data was uploaded.",
      config: config || {},
      summary: summarize(audited),
      results: audited.map(function (a) {
        return {
          rank: a.rank, company: a.listing.company, title: a.listing.title,
          location: a.listing.location, type: a.listing.type, jobId: a.listing.jobId,
          link: a.listing.link, score: a.score, grade: a.grade, verdict: a.verdict,
          salaryState: a.salaryState, salary: a.salary, deadline: a.deadline,
          referralReadiness: a.referralReadiness,
          flags: a.flags, nextActions: a.nextActions,
          referralChecklist: a.referralChecklist
        };
      })
    }, null, 2);
  }
  function toMarkdown(audited, config) {
    const s = summarize(audited);
    const lines = [
      "# Opportunity Integrity Report",
      "",
      "Generated locally in the browser. No listing data was uploaded.",
      "",
      "## Summary",
      "",
      "- Listings audited: " + s.total + " across " + s.companies + " companies",
      "- Apply: " + s.apply + " · Verify first: " + s.verifyFirst + " · Skip: " + s.skip,
      "- Average integrity score: " + s.averageScore + "/100",
      "- Fee traps: " + s.feeTraps + " · Expired/closed: " + s.expiredOrClosed,
      "- Missing Job ID: " + s.missingJobId + " · Salary undisclosed: " + s.salaryUndisclosed,
      "- Referral ready: " + s.referralReady,
      "",
      "## Ranked queue",
      ""
    ];
    audited.forEach(function (a) {
      lines.push("### " + a.rank + ". " + (a.listing.company || "Unknown company") + " — " + (a.listing.title || "Untitled role"));
      lines.push("");
      lines.push("- Score: **" + a.score + "/100 (" + a.grade + ")** · Verdict: **" + a.verdict + "**");
      lines.push("- Location: " + (a.listing.location || "Not recorded") + " · Job ID: " + (a.listing.jobId || "Missing") + " · Deadline: " + (a.deadline || "Not recorded"));
      lines.push("- Referral readiness: " + a.referralReadiness);
      if (a.listing.link) lines.push("- Link: " + a.listing.link);
      lines.push("- Flags: " + (a.flags.length ? a.flags.map(function (f) { return f.code + " (-" + f.deduction + ")"; }).join(", ") : "None"));
      a.flags.forEach(function (f) { lines.push("  - " + f.reason); });
      lines.push("- Next: " + a.nextActions.join(" "));
      lines.push("");
    });
    lines.push("## Method and limits", "");
    lines.push("Transparent deduction scoring from the recorded listing data. A clean score means no problem was found in the supplied text, not that a listing is guaranteed genuine, live or suitable. Always confirm on the employer's official posting before applying, and never pay to apply.");
    return lines.join("\n") + "\n";
  }

  const SAMPLE_LISTINGS = [
    {
      company: "Example Cloud", title: "Associate Data Analyst", location: "Bengaluru",
      type: "Full-time", jobId: "EC-1042", link: "https://example.com/careers/jobs/EC-1042",
      status: "collected", referralRoute: "linkedin-referral",
      salaryText: "Rs14-18 LPA", experienceText: "0-2 years", degreeText: "Bachelor or master in any quantitative field",
      deadline: "", postedDate: "", notes: "Posted 20 Dec 2026. Python, SQL and dashboards."
    },
    {
      company: "Example Bank", title: "Technology Risk Analyst", location: "Hyderabad",
      type: "Full-time", jobId: "not shown", link: "https://www.linkedin.com/jobs/view/0000000000",
      status: "collected", referralRoute: "linkedin-referral",
      salaryText: "", experienceText: "2+ years", degreeText: "B.Tech only",
      deadline: "", postedDate: "", notes: "Salary not shown. Access reviews and vendor risk."
    },
    {
      company: "Sample Institute", title: "Research Intern", location: "Remote India",
      type: "Internship", jobId: "SI-333", link: "https://example.org/jobs/SI-333",
      status: "collected", referralRoute: "direct",
      salaryText: "", experienceText: "Fresher", degreeText: "Master's students",
      deadline: "12 Jan 2027", postedDate: "", notes: "FEE: Rs500 registration fee. Deadline 12 Jan 2027."
    },
    {
      company: "Example Health", title: "Business Analyst", location: "Pune",
      type: "Full-time", jobId: "EH-778", link: "https://example.net/careers/EH-778",
      status: "collected", referralRoute: "",
      salaryText: "Rs7-9 LPA", experienceText: "1-3 years", degreeText: "Any graduate",
      deadline: "20 Dec 2026", postedDate: "", notes: "Deadline 20 Dec 2026. Excel and SQL."
    },
    {
      company: "Example Cloud", title: "Associate Data Analyst", location: "Bengaluru",
      type: "Full-time", jobId: "EC-1042", link: "https://example.com/careers/jobs/EC-1042",
      status: "collected", referralRoute: "linkedin-referral",
      salaryText: "Rs14-18 LPA", experienceText: "0-2 years", degreeText: "Quantitative degree",
      deadline: "", postedDate: "", notes: "Duplicate copy collected from a second board. Posted 20 Dec 2026."
    }
  ];

  const CSV_TEMPLATE = "company,title,location,type,job_id,link,status,referral_route,salary,experience,degree,deadline,posted_date,notes\n"
    + "Example Cloud,Associate Data Analyst,Bengaluru,Full-time,EC-1042,https://example.com/careers/jobs/EC-1042,collected,linkedin-referral,Rs14-18 LPA,0-2 years,Any quantitative degree,,2026-12-20,\"Python, SQL, dashboards\"\n";

  return {
    DEDUCTIONS: DEDUCTIONS,
    DEFAULT_CONFIG: DEFAULT_CONFIG,
    SAMPLE_LISTINGS: SAMPLE_LISTINGS,
    CSV_TEMPLATE: CSV_TEMPLATE,
    parseCsv: parseCsv,
    parseListingText: parseListingText,
    parseSalaryLpa: parseSalaryLpa,
    minExperienceYears: minExperienceYears,
    auditListing: auditListing,
    auditListings: auditListings,
    summarize: summarize,
    toCsv: toCsv,
    toJson: toJson,
    toMarkdown: toMarkdown
  };
});
