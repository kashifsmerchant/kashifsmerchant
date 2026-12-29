"use strict";

(function () {
  const people = Object.freeze({
    theo: { name: "Theo", role: "Co-planner" },
    june: { name: "June", role: "Organizer" },
    lee: { name: "Lee", role: "Guest" },
  });
  const required = ["theo", "june"];
  const rentals = [
    { time: "10:30 am", price: 48 },
    { time: "11:00 am", price: 54 },
  ];

  function create() {
    let option = 0;
    let revision = 1;
    let sequence = 0;
    let grantNumber = 0;
    let queued = null;
    let receipt = null;
    let rejected = null;
    const grants = new Map();
    const log = [];
    const record = (code, text) =>
      log.push({
        index: log.length + 1,
        revision,
        code,
        text,
        bookings: receipt ? 1 : 0,
      });

    function grant(actor) {
      grants.set(actor, { revision, number: ++grantNumber });
      const rental = rentals[option];
      record(
        "APPROVED",
        people[actor].name +
          " approved the $" +
          rental.price +
          " canoe at " +
          rental.time +
          ".",
      );
    }
    function ready() {
      return required.every((id) => grants.get(id)?.revision === revision);
    }
    function enqueue() {
      if (receipt || queued || !ready()) return;
      queued = Object.freeze({
        id: ++sequence,
        revision,
        ...rentals[option],
        grants: Object.freeze(required.map((id) => grants.get(id).number)),
      });
      record("QUEUED", "Request " + queued.id + " queued for a final check.");
    }
    function check(job) {
      const rental = rentals[option];
      if (
        job.revision !== revision ||
        job.time !== rental.time ||
        job.price !== rental.price
      )
        return "CHANGED";
      if (
        !ready() ||
        !required.every((id, i) => grants.get(id).number === job.grants[i])
      )
        return "REVOKED";
      return "READY";
    }
    function phase() {
      if (receipt) return "booked";
      if (queued) return check(queued) === "READY" ? "queued" : "invalid";
      return "held";
    }

    function view(actor) {
      if (typeof actor !== "string" || !Object.hasOwn(people, actor))
        throw new RangeError("Unknown household member");
      const rental = rentals[option];
      const itinerary = [
        {
          name: "Shoreline walk",
          time: "9:00 am",
          detail: "Meet by the boathouse",
          status: "planned",
        },
        {
          name: "Canoe for three",
          time: rental.time,
          detail: "One hour on the lake",
          status: receipt ? "booked" : "tentative",
        },
        {
          name: "Picnic under the pines",
          time: "12:30 pm",
          detail: "Lunch at the north cove",
          status: "planned",
        },
      ];
      const common = { actor, ...people[actor], itinerary };
      if (actor === "lee") return common;
      return {
        ...common,
        revision,
        option,
        rental: { ...rental },
        alternative: { ...rentals[1 - option] },
        phase: phase(),
        bookings: receipt ? 1 : 0,
        receipt: receipt && { ...receipt },
        approvals: required.map((id) => ({
          id,
          name: people[id].name,
          approved: grants.has(id),
        })),
        job: queued && {
          id: queued.id,
          revision: queued.revision,
          time: queued.time,
          price: queued.price,
          check: check(queued),
        },
        lastBlock: rejected,
        log: log.map((event) => ({ ...event })),
      };
    }

    // Passing the displayed revision prevents an old click from approving a revised plan.
    function act(
      actor,
      command,
      displayedRevision = revision,
      expectedJob = queued?.id,
    ) {
      if (!required.includes(actor)) return { ok: false, code: "FORBIDDEN" };
      const result = (ok, code) => ({ ok, code, bookings: receipt ? 1 : 0 });
      if (receipt) return result(false, "FINAL");
      if (displayedRevision !== revision) return result(false, "STALE_VIEW");
      if (command === "withdraw") {
        if (!grants.delete(actor)) return result(false, "MISSING");
        record(
          "WITHDRAWN",
          people[actor].name +
            " withdrew approval. The free plans stay in place.",
        );
        return result(true, "WITHDRAWN");
      }
      if (command === "approve") {
        if (grants.has(actor)) return result(false, "ALREADY_APPROVED");
        grant(actor);
        enqueue();
        return result(true, "APPROVED");
      }
      if (command === "change") {
        if (actor !== "june") return result(false, "FORBIDDEN");
        option = 1 - option;
        ++revision;
        grants.clear();
        const rental = rentals[option];
        record(
          "EDITED",
          "June changed the rental to " +
            rental.time +
            " for $" +
            rental.price +
            ". Both approvals reset.",
        );
        return result(true, "EDITED");
      }
      if (command !== "run") return result(false, "UNKNOWN");
      if (!queued) return result(false, "NOT_QUEUED");
      if (expectedJob !== queued.id) return result(false, "STALE_JOB");
      const job = queued;
      queued = null;
      const decision = check(job);
      if (decision !== "READY") {
        rejected = decision;
        record(
          decision,
          "Request " +
            job.id +
            " cancelled. " +
            (decision === "CHANGED"
              ? "The time or price changed."
              : "An original approval was withdrawn.") +
            " No booking made.",
        );
        enqueue();
        return result(false, decision);
      }
      receipt = Object.freeze({
        id: "FL-" + String(job.id).padStart(3, "0"),
        revision: job.revision,
        time: job.time,
        price: job.price,
      });
      record(
        "BOOKED",
        "Request " +
          job.id +
          " passed both approval checks. One simulated booking, " +
          receipt.id +
          ".",
      );
      return result(true, "BOOKED");
    }

    required.forEach(grant);
    enqueue();
    return Object.freeze({ act, view });
  }
  const api = Object.freeze({ create });
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else globalThis.Morrow = api;
})();
