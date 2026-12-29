"use strict";
const steps = {
  start: [
    1,
    1,
    "Draft saved",
    "Can both agents edit?",
    "Atlas holds the checkout folder and has a new payment label ready. Nova wants to edit one file inside that folder.",
    "Try the same file",
  ],
  conflict: [
    1,
    2,
    "Blocked",
    "The paths overlap",
    "Atlas still owns checkout/. Nova cannot reserve checkout/pay.js, but a change to the home banner can proceed.",
    "Update the banner",
  ],
  separate: [
    1,
    3,
    "Committed",
    "A separate change ships",
    "Nova checked and committed the banner. Atlas still has a payment draft. What happens if Atlas goes offline?",
    "Interrupt Atlas",
  ],
  pause: [
    2,
    4,
    "Interrupted",
    "The draft survives",
    "Atlas is offline. The payment draft and its hold remain in this session. Restore the checkpoint or try to claim the file.",
    "Recover Atlas",
    "Test a takeover",
  ],
  pausedBlock: [
    2,
    4,
    "Blocked",
    "The hold stays in place",
    "An interruption did not release checkout/. Nova must wait for an explicit transfer.",
    "Recover Atlas",
  ],
  recovered: [
    2,
    5,
    "Restored",
    "A fresh session",
    "Atlas gets its saved label back under a new session number. It can now offer the draft to Nova.",
    "Offer handoff",
  ],
  pending: [
    2,
    6,
    "Pending",
    "Both writers pause",
    "The offer freezes checkout/. Nova must accept the transfer before it can change the draft.",
    "Accept as Nova",
    "Try writing as Atlas",
  ],
  pendingBlock: [
    2,
    6,
    "Blocked",
    "The transfer is pending",
    "Even the previous owner cannot edit while the handoff is open. The saved label remains intact.",
    "Accept as Nova",
  ],
  accepted: [
    2,
    7,
    "Transferred",
    "Nova owns the draft",
    "Nova has the payment label. A delayed edit from Atlas arrives under its old session number.",
    "Try the stale edit",
  ],
  stale: [
    2,
    8,
    "Blocked",
    "A stale write stops",
    "Atlas cannot overwrite Nova’s draft. Nova must check its own version before committing. Try a vague label to see a check fail.",
    "Run checks",
    "Test a vague label",
  ],
  badDraft: [
    2,
    8,
    "Checks failed",
    "“Go” hides the action",
    "A payment button needs to say what it does. The failed check prevents a commit. Restore “Pay now” and verify again.",
    "Restore and recheck",
  ],
  valid: [
    2,
    9,
    "3 checks passed",
    "Ready to commit",
    "The saved label names the action, has text and fits the length limit. Any new edit would require another check.",
    "Commit as Nova",
  ],
  committed: [
    3,
    10,
    "Committed",
    "Is it safe to undo?",
    "Nova’s label is now v5. Undo it directly, or let Atlas commit a later change first to test the version guard.",
    "Add a later edit",
    "Undo v5 now",
  ],
  later: [
    3,
    11,
    "New revision",
    "The target has moved",
    "Atlas committed “Pay securely” at v6. Undoing Nova’s v5 would overwrite that newer label. Try it.",
    "Try to undo v5",
  ],
  protected: [
    3,
    12,
    "Undo blocked",
    "Later work is safe",
    "The version check expected v5 and found v6. “Pay securely” and the independent banner stay intact.",
    "Replay without later edit",
    "Restart walkthrough",
  ],
  undone: [
    3,
    12,
    "Undo applied",
    "Only the label reverts",
    "The file still matched v5. Undo restored “Continue” as v6. The banner remains “Free shipping”.",
    "Replay with a later edit",
    "Restart walkthrough",
  ],
};
const $ = (id) => document.getElementById(id);
const { PAY, BANNER } = AgentOps;
let model = Walkthrough.create(),
  file = PAY,
  playing = false,
  timer;
const closed = (s) => ["protected", "undone"].includes(s);
function jump(stage) {
  model = Walkthrough.scene(stage);
  file = PAY;
  render();
}
function step(alternate = false) {
  const s = model.snapshot().stage;
  if (closed(s)) {
    if (alternate) return jump("start");
    model = Walkthrough.scene("committed");
    model.next(s === "protected");
  } else model.next(alternate);
  const stage = model.snapshot().stage;
  file = stage === "separate" ? BANNER : PAY;
  render();
  if (closed(stage)) setPlay(false);
}
function node(name, text, cls = "") {
  const el = document.createElement(name);
  el.className = cls;
  el.textContent = text;
  return el;
}
function draw(data) {
  const s = data.stage,
    g = data.holds[0],
    a = g?.owner === "Atlas",
    n = g?.owner === "Nova";
  const paused = g?.mode === "paused",
    pending = g?.mode === "pending";
  $("atlasState").textContent = paused
    ? "Offline"
    : pending
      ? "Offering"
      : a
        ? "Holds checkout/"
        : ["later", "protected"].includes(s)
          ? "Committed v6"
          : "Released";
  $("novaState").textContent = n
    ? "Holds checkout/"
    : pending
      ? "Invited"
      : s === "start"
        ? "Requesting"
        : s === "conflict" || s === "pausedBlock"
          ? "Blocked"
          : g
            ? "Banner done"
            : "Committed v5";
  $("payOwner").textContent = paused
    ? "Held offline"
    : pending
      ? "Transferring"
      : g
        ? g.owner + " holds"
        : s === "undone"
          ? "Restored"
          : "Committed";
  $("bannerOwner").textContent =
    data.files[BANNER].version === 2 ? "Available" : "Committed";
  $("payVersion").textContent = "v" + data.files[PAY].version;
  $("bannerVersion").textContent = "v" + data.files[BANNER].version;
  $("atlasLine").setAttribute(
    "class",
    "line " +
      (paused || pending
        ? "waiting"
        : a
          ? "atlasStroke"
          : s === "later" || s === "protected"
            ? "atlasStroke past"
            : "idle"),
  );
  $("novaLine").setAttribute(
    "class",
    "line " + (data.files[BANNER].version === 2 ? "idle" : "novaStroke past"),
  );
  $("crossLine").setAttribute(
    "class",
    "line " +
      (n
        ? "novaStroke"
        : s === "start" || pending
          ? "request"
          : s === "conflict" || s === "pausedBlock"
            ? "waiting"
            : s === "committed"
              ? "novaStroke past"
              : "off"),
  );
  const badge =
    s === "start"
      ? "?"
      : s === "conflict" || s === "pausedBlock"
        ? "×"
        : pending
          ? "…"
          : n
            ? "✓"
            : "";
  $("junction").hidden = !badge;
  $("junction").textContent = badge;
  $("junction").className = n ? "done" : "";
  $("payFile").className =
    "file " + (pending || paused ? "amber" : a ? "mint" : n ? "blue" : "");
  $("bannerFile").className = "file " + (s === "separate" ? "blue" : "");
  $("routeText").textContent = paused
    ? "Hold retained"
    : pending
      ? "Writes paused"
      : g
        ? "Owner · " + g.owner
        : "No active holds";
  $("total").textContent =
    data.commits.length + " commit" + (data.commits.length === 1 ? "" : "s");
}
function showChanges(data) {
  const current = data.files[file],
    draft = data.holds[0]?.draft;
  const d = draft?.path === file ? draft : null;
  const committed = data.commits.filter((c) => c.path === file).at(-1);
  const before = d ? current : committed?.before,
    after = d || current;
  const active = !!d;
  $("pay").setAttribute("aria-pressed", file === PAY);
  $("banner").setAttribute("aria-pressed", file === BANNER);
  const line = (tag, value, cls) => {
    const el = node("div", "", cls);
    el.append(node("span", tag), node("code", "“" + value + "”"));
    return el;
  };
  const box = $("change");
  box.replaceChildren(node("code", file, "path"));
  if (before) box.append(line("v" + before.version, before.value, "before"));
  box.append(
    line(
      active ? "Draft" : "v" + current.version,
      after.value,
      before ? "after" : "",
    ),
  );
  const info = $("checks");
  info.replaceChildren();
  if (
    file === PAY &&
    data.tests.length &&
    ["badDraft", "valid", "committed"].includes(data.stage)
  ) {
    for (const c of data.tests)
      info.append(
        node("span", (c.ok ? "✓ " : "× ") + c.label, c.ok ? "pass" : "fail"),
      );
  } else
    info.textContent = active
      ? "Payment label saved in the workspace."
      : committed?.undoOf
        ? "Undo recorded as a new version."
        : committed
          ? "Verified change committed."
          : "No change to this file.";
}
function showLog(data) {
  $("count").textContent = data.log.length + " events";
  const view = $("events");
  view.replaceChildren();
  for (const e of data.log.slice().reverse()) {
    const row = node("details", ""),
      summary = node("summary", "");
    summary.append(
      node("span", String(e.step).padStart(2, "0"), "num"),
      node("span", e.actor, "actor"),
      node("span", e.action, e.ok ? "" : "warn"),
    );
    row.append(summary, node("p", e.reason));
    view.append(row);
  }
  view.firstChild.open = true;
  view.scrollTop = 0;
}
function render() {
  const data = model.snapshot(),
    [chapter, i, badge, title, text, main, secondary] = steps[data.stage];
  for (const btn of document.querySelectorAll("[data-start]"))
    btn.setAttribute(
      "aria-pressed",
      String(chapter) === btn.querySelector("b").textContent,
    );
  $("badge").textContent = badge;
  $("badge").className = /blocked|failed|paused|interrupted|pending/i.test(
    badge,
  )
    ? "warn"
    : "";
  $("step").textContent = i + " / 12";
  $("stepTitle").textContent = title;
  $("explain").textContent = text;
  $("primary").textContent = main;
  $("secondary").hidden = !secondary;
  $("secondary").textContent = secondary || "";
  draw(data);
  showChanges(data);
  showLog(data);
}
function setPlay(enable) {
  clearInterval(timer);
  playing = enable;
  $("auto")
    .querySelector("use")
    .setAttribute("href", enable ? "#pauseGlyph" : "#playGlyph");
  $("auto").lastChild.textContent = enable
    ? "Pause walkthrough"
    : "Play walkthrough";
  if (enable) {
    if (closed(model.snapshot().stage)) jump("start");
    timer = setInterval(() => step(), 3400);
  }
}
$("auto").onclick = () => setPlay(!playing);
$("reset").onclick = () => {
  setPlay(false);
  jump("start");
};
for (const btn of document.querySelectorAll("[data-start]"))
  btn.onclick = () => {
    setPlay(false);
    jump(btn.dataset.start);
  };
$("primary").onclick = () => {
  setPlay(false);
  step();
};
$("secondary").onclick = () => {
  setPlay(false);
  step(true);
  $("primary").focus({ preventScroll: true });
};
for (const [id, f] of [
  ["pay", PAY],
  ["banner", BANNER],
])
  $(id).onclick = () => {
    setPlay(false);
    file = f;
    showChanges(model.snapshot());
  };
render();
