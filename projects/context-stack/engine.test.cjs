const { test } = require("node:test"),
  assert = require("node:assert/strict");
const { corpus, query, sources } = require("./engine.js");
const rows = corpus(),
  read = (p = {}) => query(rows, { persona: 0, account: 0, ...p });
test("ten versioned sources, unique keys", () => {
  assert.equal(new Set(rows.map((r) => r.ref)).size, 20000);
  for (const i of sources.keys())
    assert.equal(rows.filter((r) => r.source === i).length, 2000);
});
test("latest version is independent of input order", () => {
  const r = read();
  assert.equal(r.scopeCount, 10000);
  assert.equal(r.matchCount, 100);
  assert.ok(r.evidence.every((x) => x.day === 10));
  assert.deepEqual(r, query([...rows].reverse(), { persona: 0, account: 0 }));
});
test("a same-name account in another workspace has different evidence", () => {
  const n = read(),
    s = read({ persona: 2 });
  assert.equal(s.account, n.account);
  assert.notEqual(s.id, n.id);
  assert.notEqual(s.metric.value, n.metric.value);
  assert.ok(s.evidence.every((r) => r.tenant === 1 && r.id === s.id));
});
test("a revised reading gets its own receipt without changing the baseline", () => {
  const r = read({ revise: true });
  assert.equal(r.metric.value, 73);
  assert.match(r.metric.refs[0], /R2$/);
  assert.equal(read().metric.value, 72);
});
test("ledger access is checked again after a revision", () => {
  const r = read({ revoke: true, revise: true });
  assert.equal(r.metric, null);
  assert.ok(r.evidence.some((x) => x.source === 5));
  assert.ok(!r.evidence.some((x) => x.source === 1));
  assert.doesNotMatch(JSON.stringify(r), /N-101-02|73 of 100/);
});
test("contractor citations only target permitted rows", () => {
  const r = read({ persona: 1 });
  assert.deepEqual(
    r.evidence.map((x) => x.source),
    [0, 2, 8, 9],
  );
  assert.equal(r.metric, null);
  assert.ok(r.facts.every((f) => r.evidence.some((x) => x.ref === f.ref)));
  assert.ok(!r.facts.some((f) => f.label === "Sponsor"));
});
test("invalid denominator, missing definition and invalid role cannot produce a reading", () => {
  const q = { persona: 0, account: 0 };
  assert.equal(
    query(
      rows.map((x) => (x.source === 1 ? { ...x, seats: 0 } : x)),
      q,
    ).metric,
    null,
  );
  assert.equal(
    query(
      rows.filter((x) => x.source !== 4),
      q,
    ).metric,
    null,
  );
  assert.throws(() => read({ persona: 3 }), RangeError);
});

test("the public forecast is independent of the ledger revision", () => {
  const forecast = (p) => read(p).evidence.find((r) => r.source === 5).value;
  assert.equal(forecast({}), "Earlier forecast: 67% adoption");
  assert.equal(forecast({ revise: true }), forecast({ revoke: true }));
  assert.equal(forecast({ account: 1 }), "Earlier forecast: 74% adoption");
});

test("an invalid latest reading or definition prevents calculation and revision", () => {
  const sample = rows.filter((r) => r.id === "N-101");
  for (const [source, change] of [
    [1, { seats: Infinity, value: "72 of Infinity seats active" }],
    [1, { seats: "100" }],
    [1, { active: 72.5, value: "72.5 of 100 seats active" }],
    [1, { active: -1, value: "-1 of 100 seats active" }],
    [1, { active: 101, value: "101 of 100 seats active" }],
    [1, { value: "70 of 100 seats active" }],
    [4, { value: null }],
    [4, { value: "7-day active seats ÷ contracted seats" }],
  ]) {
    const records = sample.map((r) =>
      r.source === source && r.day === 10 ? { ...r, ...change } : r,
    );
    for (const revise of [false, true]) {
      const result = query(records, { persona: 0, account: 0, revise });
      assert.equal(result.metric, null);
      assert.ok(result.evidence.every((r) => !r.ref.endsWith("-R2")));
    }
  }
});

test("a full account cannot receive a phantom revision", () => {
  const records = rows.map((r) =>
    r.id === "N-101" && r.source === 1
      ? { ...r, active: 100, value: "100 of 100 seats active" }
      : r,
  );
  const params = { persona: 0, account: 0 };
  const full = query(records, params);
  assert.equal(full.metric.value, 100);
  assert.deepEqual(query(records, { ...params, revise: true }), full);
});
