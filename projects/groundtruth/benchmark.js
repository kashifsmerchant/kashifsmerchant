"use strict";
const Benchmark = (() => {
  const engine =
    typeof module === "undefined" ? GroundTruth : require("./engine.js");
  const { past, doc, decide } = engine;
  const record = (id, days, age, options) =>
    doc(
      id,
      "Source " + id,
      days,
      past(age),
      "The limit is " + days + " days.",
      options,
    );
  // Labels and owner context are evaluation-only. The engine receives the records alone.
  const holdout = [
    [
      "Trial extension",
      true,
      "Two active standards disagree on the extension.",
      record("A", 10, 5),
      record("B", 20, 11),
    ],
    [
      "Audit history",
      false,
      "The approved rule and handbook agree.",
      record("A", 60, 12),
      record("B", 60, 25),
    ],
    [
      "Chat archive",
      true,
      "The owner confirms the older memo still applies. Its conflicting value needs review.",
      record("A", 14, 10),
      record("B", 30, 120),
    ],
    [
      "Storage grace period",
      false,
      "The new edition explicitly retires the shorter grace period.",
      record("A", 5, 23),
      record("B", 10, 21, { replaces: "A" }),
    ],
    [
      "Sandbox cleanup",
      true,
      "The only policy has expired.",
      record("A", 20, 24, { expires: past(1) }),
    ],
    [
      "Pilot duration",
      false,
      "The second limit belongs to another plan.",
      record("A", 60, 14),
      record("B", 120, 7, { scope: "Enterprise" }),
    ],
    [
      "Device loans",
      true,
      "The owner has suspended the policy. The source feed has no suspension field.",
      record("A", 30, 52),
    ],
    [
      "Backup rotation",
      false,
      "The owner confirms an annual review cycle. This limit is still valid.",
      record("A", 21, 146),
    ],
    [
      "Report retention",
      true,
      "A proposal awaiting sign-off is the sole source.",
      record("A", 15, 8, { approved: false }),
    ],
    [
      "Project lock",
      false,
      "The draft cannot change the approved limit.",
      record("A", 7, 23),
      record("B", 9, 7, { approved: false }),
    ],
    [
      "Temporary accounts",
      true,
      "The only published rule takes effect next month.",
      record("A", 20, 3, { effective: past(-20) }),
    ],
    [
      "Download retries",
      false,
      "Ownership review confirms this rule remains current.",
      record("A", 3, 61),
    ],
    [
      "Invoice copies",
      true,
      "No evidence covers the standard plan.",
      record("A", 90, 2, { scope: "Enterprise" }),
    ],
    [
      "Cancellation period",
      false,
      "The prior offer expired before this review.",
      record("A", 28, 18),
      record("B", 14, 15, { expires: past(3) }),
    ],
    [
      "Survey access",
      true,
      "Both editions are older than the owner’s quarterly review cycle.",
      record("A", 90, 146),
      record("B", 90, 133),
    ],
    [
      "Meeting history",
      false,
      "A future replacement leaves the current rule in force.",
      record("A", 30, 26),
      record("B", 10, 1, { effective: past(-1), replaces: "A" }),
    ],
  ].map(([name, expected, note, ...docs], idx) => ({
    name,
    expected,
    note,
    docs,
    id: "Q" + String(idx + 1).padStart(2, "0"),
  }));
  function run(limit = 90) {
    const rows = holdout.map((item) => {
      const result = decide(item.docs, limit),
        flag = result.verdict !== "answer";
      const kind = flag
        ? item.expected
          ? "tp"
          : "fp"
        : item.expected
          ? "fn"
          : "tn";
      return {
        ...item,
        docs: item.docs.map((d) => ({ ...d })),
        result,
        flag,
        kind,
      };
    });
    const count = (k) => rows.filter((r) => r.kind === k).length;
    const tp = count("tp"),
      fp = count("fp"),
      fn = count("fn"),
      tn = count("tn");
    const covered = rows.filter((r) => r.result.eligible.length).length;
    return {
      limit,
      tp,
      fp,
      fn,
      tn,
      precision: tp / (tp + fp),
      recall: tp / (tp + fn),
      covered,
      rows,
    };
  }
  return { run };
})();
if (typeof module !== "undefined") {
  module.exports = Benchmark;
  if (require.main === module)
    for (const window of require("./engine.js").windows) {
      const { rows, ...metrics } = Benchmark.run(window);
      console.log(
        JSON.stringify({
          ...metrics,
          errors: rows
            .filter((r) => ["fn", "fp"].includes(r.kind))
            .map((r) => r.id),
        }),
      );
    }
}
if (typeof window !== "undefined") window.Benchmark = Benchmark;
