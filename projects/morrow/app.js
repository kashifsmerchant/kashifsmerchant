"use strict";

const byId = (id) => document.getElementById(id);
const icon = (name) =>
  '<svg class="icon" aria-hidden="true"><use href="#' + name + '"/></svg>';
const permissions = {
  theo: "Co-planner · Review the rental and manage your approval.",
  june: "Organizer · Change the rental or manage your approval.",
  lee: "Guest · View the itinerary and booking status.",
};

let session = Morrow.create();
let actor = "theo";
let snapshot;

function describe(view) {
  if (view.phase === "booked")
    return [
      "Canoe booked",
      "Both approvals matched. Morrow made one simulated reservation. The day plan is now final.",
    ];
  if (view.phase === "invalid") {
    if (view.approvals.every((p) => p.approved))
      return [
        "Old request pending",
        "The current approvals cannot renew request " +
          view.job.id +
          ". Run the final check to cancel it and queue a fresh request.",
      ];
    const old = view.job.check === "REVOKED";
    return [
      old ? "Approval withdrawn" : "Rental changed",
      "Request " +
        view.job.id +
        " is still queued for " +
        view.job.time +
        " at $" +
        view.job.price +
        ". Run the final check to see why it must stop.",
    ];
  }
  if (view.phase === "held") {
    const missing = view.approvals.filter((p) => !p.approved);
    const instruction = missing.some((p) => p.id === actor)
      ? "Approve the rental to continue."
      : "Switch to " + missing[0].name + " to review again.";
    const status = view.lastBlock
      ? "Request cancelled. No booking made."
      : "Both people must approve the new rental.";
    return ["On hold", status + " The walk and picnic stay. " + instruction];
  }
  if (view.lastBlock)
    return [
      "Ready to retry",
      "Fresh approvals match this rental. Morrow will check both once more before booking.",
    ];
  return [
    "Ready to book",
    "Both people approved. Try withdrawing your approval before Morrow runs its final check.",
  ];
}

function renderItinerary(view) {
  byId("stops").innerHTML = view.itinerary
    .map((item, i) => {
      const focus = i === 1;
      const tag = focus
        ? view.bookings || item.status === "booked"
          ? "Booked"
          : "Pending"
        : "Free";
      return (
        '<li class="' +
        (focus ? "rental " + item.status : "") +
        '"><div class="art">' +
        icon(["walk", "canoe", "picnic"][i]) +
        '</div><div><span class="time">' +
        item.time +
        "</span><h3>" +
        item.name +
        "</h3><p>" +
        item.detail +
        '</p></div><span class="badge">' +
        tag +
        "</span></li>"
      );
    })
    .join("");
}

function renderBooking(view) {
  const section = byId("booking");
  section.className = view.phase || "guest";
  if (actor === "lee") {
    section.innerHTML =
      '<div class="eyebrow">' +
      icon("lock") +
      " Guest view</div><h2>Just the itinerary</h2><p>Lee can see the day plan and whether the canoe is booked. The cost, approvals and decision history are shared only with the planners.</p><p>Switch to Theo or June to manage the rental.</p>";
    return;
  }
  const current = view.approvals.find((p) => p.id === actor);
  const [title, hint] = describe(view);
  const done = view.phase === "booked";
  const approvalLabel = current.approved
    ? "Withdraw approval"
    : "Approve rental";
  const runLabel =
    view.phase === "invalid"
      ? "Run final check"
      : view.lastBlock
        ? "Retry booking"
        : "Simulate booking";
  const stamp = done
    ? "Receipt " + view.receipt.id
    : view.job
      ? "Request " + view.job.id
      : "Approval needed";
  const approvals = view.approvals
    .map(
      (p) =>
        '<span class="person ' +
        (p.approved ? "yes" : "no") +
        '">' +
        icon(p.approved ? "check" : "clock") +
        "<span>" +
        p.name +
        " · " +
        (p.approved ? "Approved" : "Waiting") +
        "</span></span>",
    )
    .join("");
  const edit =
    actor === "june" && !done
      ? '<button class="edit" data-act="change">Change to ' +
        view.alternative.time +
        " · $" +
        view.alternative.price +
        "</button>"
      : "";
  const firstRequest = view.phase === "queued" && !view.lastBlock;
  const run = view.job
    ? '<button class="' +
      (firstRequest ? "outline" : "solid") +
      '" data-act="run">' +
      runLabel +
      "</button>"
    : "";
  const approve = !done
    ? '<button class="' +
      (firstRequest || (!current.approved && !view.job) ? "solid" : "outline") +
      '" data-act="' +
      (current.approved ? "withdraw" : "approve") +
      '">' +
      approvalLabel +
      "</button>"
    : "";
  const actions = done
    ? '<button class="outline" data-act="reset">Plan another day</button>'
    : approve + run;
  section.innerHTML =
    '<div class="heading"><span class="eyebrow">' +
    icon(done ? "check" : "lock") +
    " " +
    stamp +
    '</span><span class="count">' +
    view.bookings +
    " booking" +
    (view.bookings === 1 ? "" : "s") +
    "</span></div><h2>" +
    title +
    '</h2><div class="terms">Canoe for three · ' +
    view.rental.time +
    " · $" +
    view.rental.price +
    ' total</div><div class="people">' +
    approvals +
    "</div><p>" +
    hint +
    '</p><div class="actions">' +
    actions +
    "</div>" +
    edit;
}

function renderHistory(view) {
  const history = byId("history");
  if (!view.log) {
    history.hidden = true;
    history.open = false;
    byId("event-count").textContent = "";
    byId("events").replaceChildren();
    return;
  }
  history.hidden = false;
  byId("event-count").textContent = view.log.length + " events";
  byId("events").innerHTML = view.log
    .map(
      (event) =>
        '<li><span class="step">' +
        String(event.index).padStart(2, "0") +
        "</span><strong>" +
        event.code.toLowerCase() +
        "</strong><span>" +
        event.text +
        "</span><small>Plan v" +
        event.revision +
        " · " +
        event.bookings +
        " booked</small></li>",
    )
    .join("");
}

function render(message = "") {
  snapshot = session.view(actor);
  document
    .querySelectorAll("[data-member]")
    .forEach((button) =>
      button.setAttribute(
        "aria-pressed",
        String(button.dataset.member === actor),
      ),
    );
  byId("permission").textContent = permissions[actor];
  renderItinerary(snapshot);
  renderBooking(snapshot);
  renderHistory(snapshot);
  byId("announce").textContent =
    message +
    (actor === "lee" ? permissions.lee : describe(snapshot).join(". "));
}
function reset() {
  actor = "theo";
  session = Morrow.create();
  byId("history").open = false;
  render("Demo reset. ");
}
byId("reset").onclick = reset;
document.querySelectorAll("[data-member]").forEach((button) =>
  button.addEventListener("click", () => {
    actor = button.dataset.member;
    render(
      snapshot.actor === actor || actor === "lee"
        ? ""
        : permissions[actor] + " ",
    );
  }),
);
byId("booking").addEventListener("click", (event) => {
  const button = event.target.closest("[data-act]");
  // A double-click must not activate a replacement control in the same position.
  if (!button || event.detail > 1) return;
  const action = button.dataset.act;
  if (action === "reset") reset();
  else {
    session.act(actor, action, snapshot.revision, snapshot.job?.id);
    render();
  }
  // Focus the updated summary so a rapid second activation cannot confirm a different action.
  byId("booking").focus({ preventScroll: true });
});
render();
