"use strict";

const AgentOps = (() => {
  const PAY = "checkout/pay.js";
  const BANNER = "home/banner.js";
  const SCOPE = "checkout/";
  const agents = ["Atlas", "Nova"];

  function validPath(path) {
    if (typeof path !== "string") return false;
    return /^(?:[A-Za-z0-9_-]+\/)*(?:[A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+)*\/?)$/.test(
      path,
    );
  }
  function contains(scope, path) {
    return scope === path || (scope.endsWith("/") && path.startsWith(scope));
  }
  function overlaps(a, b) {
    return contains(a, b) || contains(b, a);
  }
  function checks(path, value) {
    return [
      {
        label: "Nonempty text",
        ok: typeof value === "string" && value.trim().length > 0,
      },
      {
        label: "At most 24 characters",
        ok: typeof value === "string" && value.length <= 24,
      },
      path === PAY
        ? { label: "Names the payment action", ok: /^pay\b/i.test(value) }
        : { label: "Names the offer", ok: /shipping/i.test(value) },
    ];
  }

  function workspace() {
    const files = new Map([
      [PAY, { value: "Continue", version: 4 }],
      [BANNER, { value: "Shop now", version: 2 }],
    ]);
    const grants = new Map();
    const commits = [];
    const log = [];
    let next = 0;
    function event(actor, action, reason, ok = true, extra = {}) {
      const record = { step: log.length + 1, actor, action, reason, ok };
      log.push(record);
      return { ...record, ...extra };
    }
    function deny(actor, action, reason) {
      return event(actor, action, reason, false);
    }
    function find(scope) {
      return [...grants.values()].find((g) => overlaps(scope, g.scope));
    }
    function reserve(actor, scope) {
      if (
        !agents.includes(actor) ||
        !validPath(scope) ||
        ![...files.keys()].some((p) => contains(scope, p))
      ) {
        return deny(
          actor,
          "Unknown scope",
          "Choose a file or folder in this workspace.",
        );
      }
      const other = find(scope);
      if (other)
        return deny(
          actor,
          "Reservation blocked",
          scope +
            " overlaps " +
            other.owner +
            "’s hold on " +
            other.scope +
            ".",
        );
      const grant = {
        scope,
        owner: actor,
        id: ++next,
        mode: "active",
        draft: null,
        verified: null,
      };
      grants.set(scope, grant);
      return event(
        actor,
        "Reserved " + scope,
        "This hold excludes overlapping edits.",
        true,
        { id: grant.id },
      );
    }
    function active(actor, id) {
      return [...grants.values()].find(
        (g) => g.id === id && g.owner === actor && g.mode === "active",
      );
    }
    function stage(actor, id, path, value) {
      const grant = active(actor, id);
      if (!grant)
        return deny(
          actor,
          "Stale write blocked",
          "The old session no longer owns this path.",
        );
      if (
        !validPath(path) ||
        !files.has(path) ||
        !contains(grant.scope, path) ||
        typeof value !== "string"
      )
        return deny(
          actor,
          "Edit blocked",
          "The hold does not cover that edit.",
        );
      grant.draft = { path, value, base: files.get(path).version };
      grant.verified = null;
      return event(
        actor,
        "Saved draft",
        path + " is checkpointed at v" + grant.draft.base + ".",
      );
    }
    function interrupt(actor, id) {
      const grant = active(actor, id);
      if (!grant) return deny(actor, "Pause blocked", "No current session.");
      grant.mode = "paused";
      grant.verified = null;
      return event(
        actor,
        "Session interrupted",
        "The hold and checkpoint remain. Writes are frozen.",
      );
    }
    function recover(actor, id) {
      const grant = [...grants.values()].find(
        (g) => g.id === id && g.owner === actor && g.mode === "paused",
      );
      if (!grant)
        return deny(
          actor,
          "Recovery blocked",
          "Only a paused owner can resume this session.",
        );
      grant.id = ++next;
      grant.mode = "active";
      return event(
        actor,
        "Session restored",
        "A new session owns the checkpoint. Old writes are invalid.",
        true,
        { id: grant.id },
      );
    }
    function offer(actor, id, to) {
      const grant = active(actor, id);
      if (!grant || !agents.includes(to) || to === actor)
        return deny(
          actor,
          "Transfer blocked",
          "Only the current owner can offer a hold to another agent.",
        );
      grant.mode = "pending";
      grant.to = to;
      grant.verified = null;
      return event(
        actor,
        "Handoff offered",
        to + " must accept. Neither agent can write yet.",
      );
    }
    function accept(actor, id) {
      const grant = [...grants.values()].find(
        (g) => g.id === id && g.mode === "pending" && g.to === actor,
      );
      if (!grant)
        return deny(
          actor,
          "Acceptance blocked",
          "A matching offer is required.",
        );
      grant.id = ++next;
      grant.owner = actor;
      grant.mode = "active";
      delete grant.to;
      return event(
        actor,
        "Handoff accepted",
        "The new owner inherits the draft and must run fresh checks.",
        true,
        { id: grant.id },
      );
    }
    function verify(actor, id) {
      const grant = active(actor, id);
      if (!grant?.draft)
        return deny(
          actor,
          "Checks blocked",
          "An active owner and a draft are required.",
        );
      const d = grant.draft,
        result = checks(d.path, d.value);
      const passed =
        result.every((check) => check.ok) &&
        files.get(d.path).version === d.base;
      grant.verified = passed ? { ...d, id } : null;
      return event(
        actor,
        passed ? "Checks passed" : "Checks failed",
        passed
          ? "All three checks passed on " + d.path + "."
          : "Correct the draft before committing.",
        passed,
        { checks: result },
      );
    }
    function commit(actor, id) {
      const g = active(actor, id),
        d = g?.draft,
        v = g?.verified;
      if (
        !d ||
        !v ||
        v.id !== id ||
        v.path !== d.path ||
        v.value !== d.value ||
        v.base !== d.base ||
        d.base !== files.get(d.path).version
      )
        return deny(
          actor,
          "Commit blocked",
          "A current hold and verified draft are required.",
        );
      const before = files.get(d.path);
      const after = { value: d.value, version: before.version + 1 };
      const change = { ref: commits.length + 1, path: d.path, before, after };
      files.set(d.path, after);
      commits.push(change);
      grants.delete(g.scope);
      return event(
        actor,
        "Committed " + d.path,
        "v" + before.version + " → v" + after.version + ". Hold released.",
        true,
        { ref: change.ref },
      );
    }
    function rollback(ref) {
      const target = commits.find((c) => c.ref === ref);
      if (!target)
        return deny("Review", "Undo blocked", "This change does not exist.");
      if (find(target.path))
        return deny(
          "Review",
          "Undo blocked",
          "An active hold covers this path.",
        );
      const current = files.get(target.path);
      if (
        current.version !== target.after.version ||
        current.value !== target.after.value
      )
        return deny(
          "Review",
          "Undo blocked",
          "Expected v" +
            target.after.version +
            ", found v" +
            current.version +
            ". The newer change stays.",
        );
      const after = {
        value: target.before.value,
        version: current.version + 1,
      };
      files.set(target.path, after);
      commits.push({
        ref: commits.length + 1,
        path: target.path,
        before: current,
        after,
        undoOf: ref,
      });
      return event(
        "Review",
        "Undo applied",
        "Original text restored at v" +
          after.version +
          ". Other files stay unchanged.",
      );
    }
    function snapshot() {
      return structuredClone({
        files: Object.fromEntries(files),
        holds: [...grants.values()],
        commits,
        log,
      });
    }
    return {
      reserve,
      stage,
      interrupt,
      recover,
      offer,
      accept,
      verify,
      commit,
      rollback,
      snapshot,
    };
  }
  return { workspace, validPath, overlaps, PAY, BANNER, SCOPE };
})();
if (typeof module !== "undefined") module.exports = AgentOps;
if (typeof window !== "undefined") window.AgentOps = AgentOps;
