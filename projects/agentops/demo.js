"use strict";
const Walkthrough = (({ workspace, PAY, BANNER, SCOPE }) => {
  function create() {
    const w = workspace();
    let stage = "start",
      tests = [],
      changeRef;
    let id = w.reserve("Atlas", SCOPE).id;
    w.stage("Atlas", id, PAY, "Pay now");
    const snapshot = () => ({
      ...w.snapshot(),
      stage,
      tests: structuredClone(tests),
      changeRef,
    });
    function expect(result, ok = true) {
      if (result.ok !== ok)
        throw new Error("Unexpected simulation outcome: " + result.action);
      return result;
    }
    function edit(actor, path, text) {
      const ticket = expect(w.reserve(actor, path));
      expect(w.stage(actor, ticket.id, path, text));
      expect(w.verify(actor, ticket.id));
      expect(w.commit(actor, ticket.id));
    }
    function next(alternate = false) {
      switch (stage) {
        case "start":
          expect(w.reserve("Nova", PAY), false);
          stage = "conflict";
          break;
        case "conflict":
          edit("Nova", BANNER, "Free shipping");
          stage = "separate";
          break;
        case "separate":
          expect(w.interrupt("Atlas", id));
          stage = "pause";
          break;
        case "pause":
          if (alternate) {
            expect(w.reserve("Nova", PAY), false);
            stage = "pausedBlock";
            break;
          }
        case "pausedBlock":
          id = expect(w.recover("Atlas", id)).id;
          stage = "recovered";
          break;
        case "recovered":
          expect(w.offer("Atlas", id, "Nova"));
          stage = "pending";
          break;
        case "pending":
          if (alternate) {
            expect(w.stage("Atlas", id, PAY, "Pay later"), false);
            stage = "pendingBlock";
            break;
          }
        case "pendingBlock":
          const nextId = expect(w.accept("Nova", id)).id;
          stage = "accepted";
          previous = id;
          id = nextId;
          break;
        case "accepted":
          expect(w.stage("Atlas", previous, PAY, "Pay later"), false);
          stage = "stale";
          break;
        case "stale":
          if (alternate) {
            expect(w.stage("Nova", id, PAY, "Go"));
            tests = expect(w.verify("Nova", id), false).checks;
            stage = "badDraft";
            break;
          }
        case "badDraft":
          if (stage === "badDraft") expect(w.stage("Nova", id, PAY, "Pay now"));
          tests = expect(w.verify("Nova", id)).checks;
          stage = "valid";
          break;
        case "valid":
          changeRef = expect(w.commit("Nova", id)).ref;
          stage = "committed";
          break;
        case "committed":
          if (alternate) {
            expect(w.rollback(changeRef));
            stage = "undone";
            break;
          }
          edit("Atlas", PAY, "Pay securely");
          stage = "later";
          break;
        case "later":
          expect(w.rollback(changeRef), false);
          stage = "protected";
          break;
      }
      return snapshot();
    }
    let previous;
    return { snapshot, next };
  }
  function scene(stage = "start") {
    const model = create();
    for (let step = 0; step <= 12; step++) {
      if (model.snapshot().stage === stage) return model;
      model.next();
    }
    throw new RangeError("Unknown chapter");
  }
  return { create, scene };
})(typeof module !== "undefined" ? require("./engine.js") : AgentOps);
if (typeof module !== "undefined") module.exports = Walkthrough;
