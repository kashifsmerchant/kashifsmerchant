const { test } = require("node:test");
const assert = require("node:assert/strict");
const {
  workspace,
  validPath,
  overlaps,
  PAY,
  BANNER,
  SCOPE,
} = require("./engine.js");

function start() {
  const w = workspace(),
    id = w.reserve("Atlas", SCOPE).id;
  assert.ok(w.stage("Atlas", id, PAY, "Pay now").ok);
  return { w, id };
}
function change(w, name, path, value) {
  const id = w.reserve(name, path).id;
  assert.ok(w.stage(name, id, path, value).ok);
  assert.ok(w.verify(name, id).ok);
  const c = w.commit(name, id);
  assert.ok(c.ok);
  return c.ref;
}
test("scope overlap respects path boundaries", () => {
  assert.equal(overlaps(SCOPE, PAY), true);
  assert.equal(overlaps(PAY, SCOPE), true);
  assert.equal(overlaps(PAY, PAY), true);
  assert.equal(overlaps(SCOPE, "checkout-next/pay.js"), false);
  assert.equal(overlaps(PAY, "checkout/total.js"), false);
  for (const bad of [
    "",
    "../checkout/pay.js",
    "checkout//pay.js",
    "checkout/./pay.js",
    "checkout/../pay.js",
    "/checkout/",
    "checkout\\pay.js",
    "%2F",
  ])
    assert.equal(validPath(bad), false);
});
test("the first request wins with either order of same-turn submissions", async () => {
  for (const first of ["Atlas", "Nova"]) {
    const w = workspace(),
      names = [first, first === "Atlas" ? "Nova" : "Atlas"];
    const results = await Promise.all(
      names.map((n) =>
        Promise.resolve().then(() => w.reserve(n, n === "Atlas" ? SCOPE : PAY)),
      ),
    );
    assert.deepEqual(
      results.map((r) => r.ok),
      [true, false],
    );
    assert.equal(w.snapshot().holds[0].owner, first);
    assert.equal(w.snapshot().holds.length, 1);
  }
});
test("another file can proceed while checkout is held", () => {
  const { w, id } = start();
  assert.ok(!w.stage("Atlas", id, BANNER, "New shipping").ok);
  change(w, "Nova", BANNER, "Free shipping");
  assert.equal(w.snapshot().files[BANNER].version, 3);
  assert.equal(w.snapshot().files[PAY].value, "Continue");
  assert.equal(w.snapshot().holds[0].draft.value, "Pay now");
});
test("only the paused owner can recover the draft, invalidating the previous session", () => {
  const { w, id } = start();
  w.verify("Atlas", id);
  assert.ok(w.interrupt("Atlas", id).ok);
  assert.ok(!w.stage("Atlas", id, PAY, "Pay twice").ok);
  assert.ok(!w.reserve("Nova", PAY).ok);
  assert.ok(!w.recover("Nova", id).ok);
  const next = w.recover("Atlas", id);
  assert.ok(next.ok);
  assert.notEqual(next.id, id);
  assert.ok(!w.recover("Atlas", id).ok);
  assert.ok(!w.stage("Atlas", id, PAY, "Pay later").ok);
  assert.ok(!w.commit("Atlas", next.id).ok);
  assert.equal(w.snapshot().holds[0].draft.value, "Pay now");
});
test("an offer freezes both writers until the named agent accepts", () => {
  const { w, id } = start();
  w.verify("Atlas", id);
  assert.ok(!w.accept("Nova", id).ok);
  assert.ok(!w.offer("Nova", id, "Atlas").ok);
  assert.ok(w.offer("Atlas", id, "Nova").ok);
  assert.ok(!w.reserve("Nova", PAY).ok);
  assert.ok(!w.accept("Atlas", id).ok);
  for (const actor of ["Atlas", "Nova"]) {
    assert.ok(!w.stage(actor, id, PAY, "Pay later").ok);
    assert.ok(!w.commit(actor, id).ok);
  }
  const n = w.accept("Nova", id);
  assert.ok(n.ok);
  assert.ok(!w.accept("Nova", id).ok);
  assert.ok(!w.commit("Nova", n.id).ok);
  assert.ok(!w.stage("Atlas", id, PAY, "Pay later").ok);
  assert.ok(w.verify("Nova", n.id).ok);
  assert.ok(w.commit("Nova", n.id).ok);
  assert.equal(w.snapshot().files[PAY].value, "Pay now");
});
test("no unchecked, changed, failed or repeated commit", () => {
  const { w, id } = start();
  assert.ok(!w.commit("Atlas", id).ok);
  w.verify("Atlas", id);
  w.stage("Atlas", id, PAY, "Go");
  assert.ok(!w.commit("Atlas", id).ok);
  assert.ok(!w.verify("Atlas", id).ok);
  assert.ok(!w.commit("Atlas", id).ok);
  w.stage("Atlas", id, PAY, "Pay now");
  w.verify("Atlas", id);
  assert.ok(w.commit("Atlas", id).ok);
  assert.ok(!w.commit("Atlas", id).ok);
  assert.equal(w.snapshot().commits.length, 1);
});
test("rollback adds a new revision and preserves unrelated work", () => {
  const w = workspace(),
    ref = change(w, "Nova", PAY, "Pay now");
  change(w, "Atlas", BANNER, "Free shipping");
  assert.ok(w.rollback(ref).ok);
  assert.deepEqual(w.snapshot().files[PAY], { version: 6, value: "Continue" });
  assert.equal(w.snapshot().files[BANNER].value, "Free shipping");
  assert.ok(!w.rollback(ref).ok);
});
test("rollback cannot overwrite a later change even if its text repeats", () => {
  for (const value of ["Pay later", "Pay now"]) {
    const w = workspace(),
      ref = change(w, "Nova", PAY, "Pay now");
    change(w, "Atlas", PAY, value);
    assert.ok(!w.rollback(ref).ok);
    assert.deepEqual(w.snapshot().files[PAY], { version: 6, value });
  }
});
test("a pending reservation blocks rollback before it writes", () => {
  const w = workspace(),
    ref = change(w, "Nova", PAY, "Pay now");
  w.reserve("Atlas", SCOPE);
  assert.ok(!w.rollback(ref).ok);
  assert.equal(w.snapshot().files[PAY].value, "Pay now");
});
test("inspection cannot mutate draft or committed state", () => {
  const { w, id } = start();
  let snap = w.snapshot();
  snap.holds[0].draft.value = "Surprise";
  snap.files[PAY].version = 91;
  assert.ok(w.verify("Atlas", id).ok);
  assert.ok(w.commit("Atlas", id).ok);
  assert.deepEqual(w.snapshot().files[PAY], { version: 5, value: "Pay now" });
});

const walkthrough = require("./demo.js");

test("the walkthrough replays both rollback outcomes and keeps the banner", () => {
  for (const immediate of [false, true]) {
    const scene = walkthrough.scene("committed");
    const before = scene.snapshot();
    assert.equal(before.holds.length, 0);
    assert.deepEqual(before.files[PAY], { version: 5, value: "Pay now" });
    let after = scene.next(immediate);
    if (!immediate) after = scene.next();
    assert.equal(after.stage, immediate ? "undone" : "protected");
    assert.equal(after.log.at(-1).ok, immediate);
    assert.deepEqual(after.files[PAY], {
      version: 6,
      value: immediate ? "Continue" : "Pay securely",
    });
    assert.deepEqual(after.files[BANNER], {
      version: 3,
      value: "Free shipping",
    });
  }
});

test("the walkthrough can recover from every optional failure", () => {
  const scene = walkthrough.scene("pause");
  for (const [stage, alternate] of [
    ["pausedBlock", true],
    ["recovered"],
    ["pending"],
    ["pendingBlock", true],
    ["accepted"],
    ["stale"],
    ["badDraft", true],
    ["valid"],
    ["committed"],
  ]) {
    const snap = scene.next(alternate);
    assert.equal(snap.stage, stage);
    if (alternate) assert.equal(snap.log.at(-1).ok, false);
    if (stage === "badDraft")
      assert.deepEqual(
        snap.tests.map((c) => c.ok),
        [true, true, false],
      );
    if (stage === "valid")
      assert.deepEqual(
        snap.tests.map((c) => c.ok),
        [true, true, true],
      );
  }
  assert.deepEqual(scene.snapshot().files[PAY], {
    version: 5,
    value: "Pay now",
  });
});
