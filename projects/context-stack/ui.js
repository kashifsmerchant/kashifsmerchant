const rows = Stack.corpus(),
  $ = (id) => document.getElementById(id);
let revoke = false,
  revise = false;
Stack.personas.forEach((r, i) => $("role").add(new Option(r.name, i)));
Stack.names.forEach((r, i) => $("account").add(new Option(r, i)));
const descriptions = [
  "The most recent directory assignment establishes the owner.",
  "The ledger supplies the active and contracted counts for the calculation.",
  "Current support status describes any unresolved delivery issues.",
  "This note captures the sponsor’s position at the last meeting.",
  "The calculation requires this approved definition.",
  "This is an estimate. It cannot supply a measured adoption value.",
  "The roster corroborates team membership. Account ownership comes from the directory.",
  "A scheduled review is separate from a signed renewal.",
  "The open task supplies the next step.",
  "A calendar entry confirms timing only.",
];
function cite(ref) {
  const source = Stack.sources[Number(ref.split("-")[2]) - 1];
  return (
    '<button class="citation" aria-label="Inspect ' +
    source +
    " record " +
    ref +
    '" data-ref="' +
    ref +
    '">' +
    ref +
    "</button>"
  );
}
function render() {
  const persona = Number($("role").value),
    account = Number($("account").value);
  const {
    id,
    account: name,
    scopeCount,
    matchCount,
    metric,
    facts,
    evidence,
  } = Stack.query(rows, { persona, account, revoke, revise });
  $("key").textContent = id;
  $("name").textContent = name;
  $("funnel").innerHTML = [
    ["Generated records", rows.length],
    ["Allowed for role", scopeCount],
    ["Match the account", matchCount],
    ["Latest per source", evidence.length],
  ]
    .map(
      ([k, v], i) =>
        "<div><span>0" +
        (i + 1) +
        "</span><strong>" +
        v.toLocaleString("en-US") +
        "</strong>" +
        k +
        "</div>",
    )
    .join("");
  $("facts").innerHTML = facts
    .map(
      (f) =>
        '<div class="fact"><span>' +
        f.label +
        "</span><div>" +
        f.text +
        " " +
        cite(f.ref) +
        "</div></div>",
    )
    .join("");
  $("metric").className = metric ? "" : "held";
  $("metric").innerHTML = metric
    ? '<div><div class="label">Seat adoption</div><b>' +
      metric.value +
      "%</b><p>" +
      metric.receipt +
      '</p></div><div class="ring" style="--ratio:' +
      metric.value +
      '%"></div><div class="refs">' +
      metric.refs.map(cite).join(" ") +
      "</div>"
    : '<div><div class="label">Seat adoption</div><h3>Withheld</h3><p>This view lacks an authorized reading and definition together. A forecast cannot stand in for the ledger.</p></div>';
  $("revise").disabled = !metric;
  $("revise").textContent = revise ? "Undo seat change" : "Add one active seat";
  $("revoke").disabled = persona === 1;
  $("revoke").textContent = revoke
    ? "Restore ledger access"
    : "Revoke ledger access";
  $("count").textContent = evidence.length + " visible";
  $("records").innerHTML = evidence
    .map(
      (r) =>
        '<details id="' +
        r.ref +
        '"><summary><b>' +
        String(r.source + 1).padStart(2, "0") +
        "</b><span>" +
        Stack.sources[r.source] +
        "</span><small>" +
        r.ref +
        "</small></summary><section><strong>" +
        r.value +
        "</strong><p>" +
        descriptions[r.source] +
        "</p><small>" +
        name +
        " · June " +
        r.day +
        "</small></section></details>",
    )
    .join("");
}
$("records").addEventListener(
  "toggle",
  (e) => {
    if (e.target.open)
      for (const d of $("records").children) if (d !== e.target) d.open = false;
  },
  true,
);
document.addEventListener("click", (e) => {
  const ref = e.target.dataset.ref;
  if (!ref) return;
  const target = $(ref);
  target.open = true;
  target.querySelector("summary").focus({ preventScroll: true });
  target.scrollIntoView({ block: "nearest" });
});
function reset() {
  revoke = false;
  revise = false;
  render();
}
$("role").onchange = $("account").onchange = reset;
$("restart").onclick = () => {
  $("role").value = 0;
  $("account").value = 0;
  reset();
};
$("revise").onclick = () => {
  revise = !revise;
  render();
};
$("revoke").onclick = () => {
  revoke = !revoke;
  render();
};
render();
