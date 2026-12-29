"use strict";

const GroundTruth = (() => {
  const asOf = "2026-06-30";
  const windows = [30, 90, 180];
  const day = 86400000;
  const iso = (v) =>
    typeof v === "string" &&
    /^\d{4}-\d{2}-\d{2}$/.test(v) &&
    Number.isFinite(Date.parse(v)) &&
    new Date(v).toISOString().slice(0, 10) === v;
  const age = (date) => Math.floor((Date.parse(asOf) - Date.parse(date)) / day);
  const past = (days) =>
    new Date(Date.parse(asOf) - days * day).toISOString().slice(0, 10);
  const doc = (id, title, days, checked, quote, options = {}) => ({
    id,
    title,
    days,
    checked,
    quote,
    scope: "Standard",
    approved: true,
    effective: checked,
    ...options,
  });

  const library = [
    {
      id: "guests",
      name: "Guest access",
      question: "How long can guests keep workspace access?",
      subject: "Guest access",
      docs: [
        doc(
          "A-14",
          "Access standard",
          14,
          "2026-06-12",
          "Guest access ends 14 days after the invitation is accepted.",
          { owner: "Identity team", replaces: "A-09" },
        ),
        doc(
          "P-07",
          "Partner guide",
          30,
          "2026-06-25",
          "Guest access ends 30 days after the invitation is accepted.",
          { owner: "Partner team" },
        ),
        doc(
          "A-09",
          "Access standard, prior edition",
          45,
          "2026-05-22",
          "Guest access ends 45 days after acceptance.",
          { owner: "Identity team" },
        ),
        doc(
          "H-42",
          "Onboarding handbook",
          60,
          "2026-02-10",
          "Guest access ends 60 days after acceptance.",
          { owner: "Support team" },
        ),
      ],
    },
    {
      id: "exports",
      name: "Export links",
      question: "When do shared export links expire?",
      subject: "Export link lifetime",
      docs: [
        doc(
          "E-03",
          "Export handbook",
          7,
          "2026-05-10",
          "A link remains valid for 7 days after creation.",
          { owner: "Data team", expires: "2026-06-01" },
        ),
        doc(
          "S-05",
          "Sharing standard",
          3,
          "2026-02-20",
          "A share link remains valid for 3 days after creation.",
          { owner: "Identity team" },
        ),
        doc(
          "S-06",
          "Sharing standard, next edition",
          5,
          "2026-06-28",
          "Export links remain active for 5 days after creation.",
          { owner: "Identity team", effective: "2026-07-15", replaces: "S-05" },
        ),
      ],
    },
    {
      id: "versions",
      name: "Version history",
      question: "How long do we keep previous file versions?",
      subject: "Version history",
      docs: [
        doc(
          "V-12",
          "File retention standard",
          90,
          "2026-06-11",
          "Previous versions remain available for 90 days.",
          { owner: "Storage team", replaces: "V-08" },
        ),
        doc(
          "B-04",
          "Recovery guide",
          90,
          "2026-05-18",
          "Previous file versions can be restored for 90 days.",
          { owner: "Support team" },
        ),
        doc(
          "V-08",
          "File retention standard, prior edition",
          45,
          "2026-05-15",
          "Previous versions remain available for 45 days.",
          { owner: "Storage team" },
        ),
        doc(
          "X-08",
          "Enterprise addendum",
          120,
          "2026-06-13",
          "Enterprise subscriptions keep previous versions for 120 days.",
          { owner: "Storage team", scope: "Enterprise" },
        ),
      ],
    },
  ];

  function decide(rows, limit = 90) {
    if (!windows.includes(limit))
      throw new RangeError("Unsupported evidence window");
    const ids = new Set();
    const facts = rows.map((d) => {
      if (!d.id || ids.has(d.id))
        throw new Error("Missing or duplicate source ID");
      ids.add(d.id);
      const daysOld = age(d.checked);
      let reason = "";
      if (d.scope !== "Standard") reason = "Other plan";
      else if (d.approved !== true) reason = "Unapproved";
      else if (
        !iso(d.checked) ||
        daysOld < 0 ||
        !iso(d.effective) ||
        ("expires" in d && (!iso(d.expires) || d.expires <= d.effective)) ||
        !Number.isSafeInteger(d.days) ||
        d.days < 1 ||
        typeof d.quote !== "string" ||
        !d.quote.trim()
      )
        reason = "Incomplete";
      else if (d.effective > asOf) reason = "Future";
      else if (d.expires && d.expires <= asOf) reason = "Expired";
      return { ...d, daysOld, reason };
    });
    // An edition that took effect permanently retires its predecessor.
    const preceding = new Map();
    for (const d of facts)
      if (d.replaces && (!d.reason || d.reason === "Expired"))
        preceding.set(d.replaces, d.id);
    for (const d of facts) {
      if (d.reason) continue;
      if (preceding.has(d.id)) {
        d.reason = "Superseded";
        d.successor = preceding.get(d.id);
      } else if (d.daysOld > limit) d.reason = "Stale";
    }
    const eligible = facts.filter((d) => !d.reason);
    const values = new Set(eligible.map((d) => d.days));
    const verdict =
      values.size === 0
        ? "insufficient"
        : values.size === 1
          ? "answer"
          : "conflict";
    return {
      verdict,
      days: verdict === "answer" ? eligible[0].days : null,
      citations: verdict === "answer" ? eligible.map((d) => d.id) : [],
      eligible,
      facts,
      limit,
    };
  }

  const reasons = ["Owner confirmation", "Signed exception"];
  function session() {
    let history = [];
    const find = (key) => {
      const c = library.find((d) => d.id === key);
      if (!c) throw new Error("Unknown question");
      return c;
    };
    function read(key) {
      const c = find(key);
      const rule = decide(c.docs);
      const events = history.filter((e) => e.key === key);
      const last = events.at(-1);
      const choice =
        last?.action === "review"
          ? rule.eligible.find((x) => x.id === last.source)
          : null;
      return {
        rule,
        events: events.map((e) => ({ ...e })),
        choice,
        days: choice?.days ?? rule.days,
        citations: choice ? [choice.id] : rule.citations,
      };
    }
    function review(key, source, reason) {
      const { rule, choice } = read(key);
      if (
        rule.verdict !== "conflict" ||
        choice ||
        !rule.eligible.some((d) => d.id === source) ||
        !reasons.includes(reason)
      )
        throw new Error("Invalid review");
      history.push({
        key,
        source,
        reason,
        action: "review",
        step: history.length + 1,
      });
      return read(key);
    }
    function undo(key) {
      const { choice } = read(key);
      if (!choice) throw new Error("No active review");
      history.push({
        key,
        source: choice.id,
        action: "undo",
        step: history.length + 1,
      });
      return read(key);
    }
    return {
      read,
      review,
      undo,
      reset() {
        history = [];
      },
    };
  }
  return { asOf, windows, past, doc, library, decide, reasons, session };
})();
if (typeof module !== "undefined") module.exports = GroundTruth;
if (typeof window !== "undefined") window.GroundTruth = GroundTruth;
