"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const checks = require("../portfolio-checks.js");
const knowledge = require("../projects/groundtruth/engine.js");
const coordination = require("../projects/agentops/engine.js");
const travel = require("../projects/morrow/engine.js");

for (const [name, engine] of Object.entries({
  groundtruth: knowledge,
  agentops: coordination,
  morrow: travel,
})) {
  test(name + " repeats without carrying state between runs", () => {
    const first = checks[name](engine);
    assert.equal(first.pass, true);
    assert.deepEqual(checks[name](engine), first);
  });
}

test("a correct duration with a mismatched citation fails the knowledge check", () => {
  const desk = knowledge.session();
  const session = () => ({
    ...desk,
    review: (...args) => ({ ...desk.review(...args), citations: ["P-07"] }),
  });
  assert.equal(checks.groundtruth({ ...knowledge, session }).pass, false);
});

test("a stale write reported as successful fails even with the expected final text", () => {
  const repo = coordination.workspace();
  const workspace = () => ({
    ...repo,
    stage: (...args) => ({ ...repo.stage(...args), ok: true }),
  });
  assert.equal(checks.agentops({ ...coordination, workspace }).pass, false);
});

test("a booking recorded before renewed approval fails even if the run reported a block", () => {
  const plan = travel.create();
  const create = () => ({
    ...plan,
    view: (actor) => ({ ...plan.view(actor), bookings: 1 }),
  });
  assert.equal(checks.morrow({ create }).pass, false);
});
