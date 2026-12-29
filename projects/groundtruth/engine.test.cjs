"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const {
  asOf,
  past,
  doc,
  library,
  decide,
  reasons,
  session,
} = require("./engine.js");
const { run } = require("./benchmark.js");

const policy = (id, days, age = 0, options = {}) =>
  doc(
    id,
    "Policy " + id,
    days,
    past(age),
    "The limit is " + days + " days.",
    options,
  );

test("A conflict withholds both the duration and its citations", () => {
  const { rule, days, citations } = session().read("guests");
  assert.equal(rule.verdict, "conflict");
  assert.equal(days, null);
  assert.deepEqual(citations, []);
  assert.deepEqual(
    rule.eligible.map((d) => d.days),
    [14, 30],
  );
  assert.deepEqual(
    rule.facts.map((d) => d.reason),
    ["", "", "Superseded", "Stale"],
  );
});

test("An empty evidence set and an entirely excluded set both withhold the answer", () => {
  assert.equal(decide([]).verdict, "insufficient");
  const { rule, days, citations } = session().read("exports");
  assert.equal(rule.verdict, "insufficient");
  assert.equal(days, null);
  assert.deepEqual(citations, []);
  assert.deepEqual(
    rule.facts.map((d) => d.reason),
    ["Expired", "Stale", "Future"],
  );
});

test("Agreement returns all eligible citations and excludes superseded or differently scoped sources", () => {
  const { rule, days, citations } = session().read("versions");
  assert.equal(rule.verdict, "answer");
  assert.equal(days, 90);
  assert.deepEqual(citations, ["V-12", "B-04"]);
  assert.deepEqual(
    rule.facts.map((d) => d.reason),
    ["", "", "Superseded", "Other plan"],
  );
});

test("The decision is independent of retrieval order and leaves source records unchanged", () => {
  for (const { docs } of library) {
    const original = structuredClone(docs);
    const a = decide(docs),
      b = decide([...docs].reverse());
    assert.equal(a.verdict, b.verdict);
    assert.equal(a.days, b.days);
    assert.deepEqual(a.citations.sort(), b.citations.sort());
    assert.deepEqual(docs, original);
  }
});

test("The last day of the freshness window is inclusive", () => {
  for (const limit of [30, 90, 180]) {
    const result = decide(
      [policy("A", 10, limit), policy("B", 15, limit + 1)],
      limit,
    );
    assert.equal(result.days, 10);
    assert.equal(result.facts[1].reason, "Stale");
  }
  assert.throws(() => decide([], 0), RangeError);
});

test("Effective dates are inclusive and expiration dates are exclusive", () => {
  const result = decide([
    policy("A", 4, 3, { expires: asOf }),
    policy("B", 5, 1, { effective: asOf }),
  ]);
  assert.equal(result.days, 5);
  assert.equal(result.facts[0].reason, "Expired");
});

test("A future, unapproved or out-of-scope successor cannot retire a policy", () => {
  for (const opts of [
    { effective: past(-1) },
    { approved: false },
    { scope: "Enterprise" },
  ]) {
    const result = decide([
      policy("A", 14, 20),
      policy("B", 30, 10, { replaces: "A", ...opts }),
    ]);
    assert.equal(result.days, 14);
    assert.deepEqual(result.citations, ["A"]);
  }
});

test("A successor with an overdue review does not revive the edition it retired", () => {
  const result = decide([
    policy("A", 14, 5, { effective: past(140) }),
    policy("B", 30, 95, { replaces: "A" }),
  ]);
  assert.equal(result.verdict, "insufficient");
  assert.deepEqual(
    result.facts.map((d) => d.reason),
    ["Superseded", "Stale"],
  );
});

test("An expired replacement cannot bring a retired policy back into force", () => {
  const result = decide([
    policy("A", 14, 60),
    policy("B", 30, 20, { replaces: "A", expires: past(5) }),
  ]);
  assert.equal(result.verdict, "insufficient");
  assert.equal(result.days, null);
  assert.deepEqual(result.citations, []);
  assert.deepEqual(
    result.facts.map((d) => d.reason),
    ["Superseded", "Expired"],
  );
});

test("A replacement with an empty or reversed validity period never took effect", () => {
  for (const expires of [past(20), past(21)]) {
    const result = decide([
      policy("A", 14, 60),
      policy("B", 30, 20, { replaces: "A", expires }),
    ]);
    assert.equal(result.facts[1].reason, "Incomplete");
    assert.deepEqual(result.citations, ["A"]);
  }
});

test("Malformed and incomplete records cannot support an answer", () => {
  for (const opts of [
    { checked: past(-1) },
    { checked: "2026-02-30" },
    { effective: "bad" },
    { expires: "" },
    { days: 0 },
    { days: 2.5 },
    { days: "14" },
    { quote: " " },
  ]) {
    const result = decide([policy("A", 14, 0, opts)]);
    assert.equal(result.verdict, "insufficient");
    assert.equal(result.facts[0].reason, "Incomplete");
  }
  assert.throws(() => decide([policy("", 14)]), /source ID/);
  assert.throws(() => decide([policy("A", 14), policy("A", 30)]), /source ID/);
});

test("A reviewer can resolve only an open conflict using eligible evidence and a known reason", () => {
  const desk = session();
  assert.throws(
    () => desk.review("guests", "H-42", reasons[0]),
    /Invalid review/,
  );
  assert.throws(() => desk.review("guests", "A-14", ""), /Invalid review/);
  assert.throws(
    () => desk.review("versions", "V-12", reasons[0]),
    /Invalid review/,
  );
  assert.throws(
    () => desk.review("exports", "E-03", reasons[0]),
    /Invalid review/,
  );
  assert.throws(() => desk.read("unknown"), /Unknown question/);
  const result = desk.review("guests", "A-14", reasons[0]);
  assert.deepEqual(result.citations, ["A-14"]);
  assert.equal(result.days, 14);
  assert.equal(result.rule.verdict, "conflict");
  assert.throws(
    () => desk.review("guests", "P-07", reasons[1]),
    /Invalid review/,
  );
});

test("Review history stays scoped to one question and one session. Undo preserves evidence and reset clears history", () => {
  const desk = session();
  const first = desk.review("guests", "A-14", reasons[0]);
  first.events[0].source = "P-07";
  assert.equal(desk.read("guests").days, 14);
  assert.equal(desk.read("versions").events.length, 0);
  assert.equal(session().read("guests").days, null);
  assert.equal(desk.undo("guests").days, null);
  assert.throws(() => desk.undo("guests"), /No active review/);
  const next = desk.review("guests", "P-07", reasons[1]);
  assert.equal(next.days, 30);
  assert.deepEqual(
    next.events.map((e) => e.action),
    ["review", "undo", "review"],
  );
  assert.deepEqual(
    next.events.map((e) => e.step),
    [1, 2, 3],
  );
  desk.reset();
  assert.deepEqual(desk.read("guests"), session().read("guests"));
});

test("Holdout labels stay outside the rule inputs and evaluation reruns are independent", () => {
  const a = run();
  assert.equal(a.rows.length, 16);
  assert.equal(new Set(a.rows.map((r) => r.id)).size, 16);
  assert.equal(a.rows.filter((r) => r.expected).length, 8);
  for (const row of a.rows) {
    assert.ok(!library.some((c) => c.name === row.name));
    assert.ok(row.docs.every((d) => !("expected" in d || "note" in d)));
    assert.deepEqual(row.result, decide(row.docs));
  }
  a.rows[0].docs[0].days = 999;
  a.rows[0].expected = false;
  assert.deepEqual(
    run().rows[0].docs.map((d) => d.days),
    [10, 20],
  );
  assert.equal(run().rows[0].expected, true);
});

for (const [window, counts, errors] of [
  [30, [7, 2, 1, 6, 8], ["Q03", "Q08", "Q12"]],
  [90, [6, 1, 2, 7, 10], ["Q03", "Q07", "Q08"]],
  [180, [6, 0, 2, 8, 12], ["Q07", "Q15"]],
]) {
  test(
    "The " +
      window +
      "-day holdout reproduces the confusion matrix and individual errors",
    () => {
      const { tp, fp, fn, tn, covered, rows, precision, recall } = run(window);
      assert.deepEqual([tp, fp, fn, tn, covered], counts);
      assert.equal(tp + fp + fn + tn, 16);
      assert.equal(precision, tp / (tp + fp));
      assert.equal(recall, tp / (tp + fn));
      assert.deepEqual(
        rows.filter((r) => r.expected !== r.flag).map((r) => r.id),
        errors,
      );
    },
  );
}
