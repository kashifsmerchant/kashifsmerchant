"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const { create } = require("./engine.js");

test("two current approvals produce a single simulated receipt", () => {
  const { act, view } = create();
  assert.equal(view("theo").phase, "queued");
  assert.deepEqual(act("june", "run"), {
    ok: true,
    code: "BOOKED",
    bookings: 1,
  });
  const final = view("theo");
  assert.deepEqual(final.receipt, {
    id: "FL-001",
    revision: 1,
    time: "10:30 am",
    price: 48,
  });
  assert.equal(final.phase, "booked");
  assert.equal(final.job, null);
  for (const command of ["run", "approve", "withdraw", "change"]) {
    assert.deepEqual(act("june", command), {
      ok: false,
      code: "FINAL",
      bookings: 1,
    });
  }
  assert.deepEqual(view("theo"), final);
});

for (const person of ["theo", "june"]) {
  test(
    person + " can stop a queued rental without changing the rest of the day",
    () => {
      const { act, view } = create();
      const plan = view("lee").itinerary;
      assert.equal(act(person, "withdraw").code, "WITHDRAWN");
      assert.equal(view(person).phase, "invalid");
      assert.deepEqual(act("theo", "run"), {
        ok: false,
        code: "REVOKED",
        bookings: 0,
      });
      assert.equal(view(person).phase, "held");
      assert.deepEqual(view("lee").itinerary, plan);
      assert.equal(act("june", "run").code, "NOT_QUEUED");
      assert.equal(act(person, "approve").code, "APPROVED");
      assert.equal(view(person).job.id, 2);
      assert.equal(act("theo", "run").code, "BOOKED");
      const final = view(person);
      assert.deepEqual(
        final.log.map((event) => event.code),
        [
          "APPROVED",
          "APPROVED",
          "QUEUED",
          "WITHDRAWN",
          "REVOKED",
          "APPROVED",
          "QUEUED",
          "BOOKED",
        ],
      );
      assert.deepEqual(
        final.log.map((event) => event.bookings),
        [0, 0, 0, 0, 0, 0, 0, 1],
      );
      assert.equal(final.receipt.id, "FL-002");
      assert.equal(view("lee").itinerary[1].status, "booked");
    },
  );
}

test("renewing before the check cannot revive a withdrawn grant", () => {
  const { act, view } = create();
  act("theo", "withdraw");
  act("theo", "approve");
  assert.ok(view("theo").approvals.every((entry) => entry.approved));
  assert.equal(view("theo").job.check, "REVOKED");
  assert.equal(act("theo", "run", 1, 1).code, "REVOKED");
  assert.equal(view("theo").job.id, 2);
  assert.equal(act("theo", "run", 1, 1).code, "STALE_JOB");
  assert.equal(view("theo").bookings, 0);
  assert.equal(act("theo", "run", 1, 2).code, "BOOKED");
});

test("a revised price and time require two new approvals", () => {
  const { act, view } = create();
  assert.equal(act("theo", "change").code, "FORBIDDEN");
  assert.equal(act("june", "change").code, "EDITED");
  assert.equal(view("june").revision, 2);
  assert.ok(view("theo").approvals.every((entry) => !entry.approved));
  assert.equal(act("theo", "approve", 1).code, "STALE_VIEW");
  assert.equal(act("june", "run").code, "CHANGED");
  assert.equal(act("june", "approve", 2).code, "APPROVED");
  assert.equal(act("june", "approve", 2).code, "ALREADY_APPROVED");
  assert.equal(act("june", "run").code, "NOT_QUEUED");
  act("theo", "approve", 2);
  assert.equal(act("june", "run").code, "BOOKED");
  assert.deepEqual(view("theo").receipt, {
    id: "FL-002",
    revision: 2,
    time: "11:00 am",
    price: 54,
  });
});

test("switching back to identical terms does not revive an older request", () => {
  const { act, view } = create();
  act("june", "change");
  act("june", "change");
  act("theo", "approve");
  act("june", "approve");
  assert.equal(act("theo", "run").code, "CHANGED");
  assert.equal(view("theo").job.revision, 3);
  assert.equal(view("theo").bookings, 0);
});

test("guest view has no cost, decision history or controls", () => {
  const { act, view } = create();
  const original = view("theo");
  for (const who of ["lee", "visitor", "constructor", null]) {
    for (const action of ["change", "approve", "withdraw", "run"]) {
      assert.deepEqual(act(who, action), { ok: false, code: "FORBIDDEN" });
    }
  }
  assert.deepEqual(view("theo"), original);
  assert.throws(() => view("constructor"), RangeError);
  assert.throws(() => view(["theo"]), RangeError);
  for (const state of [view("lee"), (act("june", "run"), view("lee"))]) {
    assert.deepEqual(Object.keys(state).sort(), [
      "actor",
      "itinerary",
      "name",
      "role",
    ]);
    assert.doesNotMatch(
      JSON.stringify(state),
      /48|price|approved|receipt|FL-/i,
    );
  }
});

test("a modified view cannot approve a request or affect another session", () => {
  const { act, view } = create();
  const other = create();
  act("theo", "withdraw");
  const draft = view("june");
  draft.rental.price = 0;
  draft.approvals[0].approved = true;
  draft.job.check = "READY";
  draft.log.length = 0;
  assert.equal(act("june", "run").code, "REVOKED");
  assert.equal(view("june").rental.price, 48);
  assert.equal(view("june").log.length, 5);
  assert.equal(other.act("theo", "run").code, "BOOKED");
  assert.equal(view("theo").bookings, 0);
});
