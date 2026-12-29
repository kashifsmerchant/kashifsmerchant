"use strict";

const PortfolioChecks = (() => {
  function groundtruth(engine) {
    const desk = engine.session();
    const conflict = desk.read("guests");
    const limits = conflict.rule.eligible
      .map((source) => source.days)
      .sort((a, b) => a - b);
    const review = desk.review("guests", "A-14", engine.reasons[0]);
    const restored = desk.undo("guests");
    const pass =
      limits.length === 2 &&
      limits[0] === 14 &&
      limits[1] === 30 &&
      conflict.rule.verdict === "conflict" &&
      conflict.days === null &&
      conflict.citations.length === 0 &&
      review.days === 14 &&
      review.citations.length === 1 &&
      review.citations[0] === "A-14" &&
      restored.rule.verdict === "conflict" &&
      restored.days === null &&
      restored.citations.length === 0;
    return {
      pass,
      summary: pass
        ? "The assistant withheld an answer when policies said " +
          limits.join(" and ") +
          " days. Undo reopened the conflict."
        : "The source conflict, citation or undo result differed from the expected decision.",
    };
  }
  function agentops(engine) {
    const { SCOPE, PAY, BANNER } = engine;
    const repo = engine.workspace();
    const original = repo.reserve("Atlas", SCOPE);
    const overlap = repo.reserve("Nova", PAY);
    const separate = repo.reserve("Nova", BANNER);
    const draft = repo.stage("Atlas", original.id, PAY, "Pay now");
    const paused = repo.interrupt("Atlas", original.id);
    const recovered = repo.recover("Atlas", original.id);
    const offered = repo.offer("Atlas", recovered.id, "Nova");
    const accepted = repo.accept("Nova", recovered.id);
    const late = repo.stage("Atlas", recovered.id, PAY, "Pay again");
    const checked = repo.verify("Nova", accepted.id);
    const committed = repo.commit("Nova", accepted.id);
    const { files, holds, commits } = repo.snapshot();
    const pass =
      [
        original,
        separate,
        draft,
        paused,
        recovered,
        offered,
        accepted,
        checked,
        committed,
      ].every((event) => event.ok === true) &&
      overlap.ok === false &&
      late.ok === false &&
      files[PAY].value === "Pay now" &&
      commits.length === 1 &&
      holds.length === 1 &&
      holds[0].scope === BANNER &&
      holds[0].owner === "Nova";
    return {
      pass,
      summary: pass
        ? "The handoff blocked a late edit from Atlas. Nova committed the recovered draft once."
        : "The conflict, handoff or final file state differed from the expected result.",
    };
  }
  function morrow(engine) {
    const plan = engine.create();
    plan.act("theo", "withdraw");
    const prevented = plan.act("theo", "run");
    const before = plan.view("theo");
    plan.act("theo", "approve");
    const renewed = plan.act("june", "run");
    const after = plan.view("theo");
    const pass =
      prevented.ok === false &&
      prevented.code === "REVOKED" &&
      prevented.bookings === 0 &&
      before.bookings === 0 &&
      before.itinerary.length === 3 &&
      before.itinerary[0].status === "planned" &&
      before.itinerary[2].status === "planned" &&
      renewed.ok === true &&
      renewed.code === "BOOKED" &&
      renewed.bookings === 1 &&
      after.bookings === 1;
    return {
      pass,
      summary: pass
        ? "Withdrawing approval stopped the rental. The walk and picnic stayed. A new approval allowed one booking."
        : "The booking count or the remaining activities differed from the expected plan.",
    };
  }
  return Object.freeze({ groundtruth, agentops, morrow });
})();
if (typeof module !== "undefined") module.exports = PortfolioChecks;
