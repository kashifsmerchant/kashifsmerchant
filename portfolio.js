const times = document.querySelectorAll("[data-hour]");
const outcome = document.querySelector(".decision");
const choices = {
  10: ["Proceed", "The request matches your approval. Submit the move once."],
  16: ["Hold", "The time changed. Ask for a new approval."],
  twice: [
    "Hold",
    "The time looks right, but the extra call fails one of 73 checks.",
  ],
};
for (const choice of times) {
  choice.addEventListener("click", () => {
    for (const time of times)
      time.setAttribute("aria-pressed", time === choice);
    const [label, reason] = choices[choice.dataset.hour];
    outcome.classList.toggle("approved", label === "Proceed");
    outcome.querySelector("b").textContent = label;
    outcome.querySelector("span").textContent = reason;
  });
}

const menu = document.getElementById("menu");
function toggleMenu(open) {
  menu.setAttribute("aria-expanded", open);
}
menu.addEventListener("click", () =>
  toggleMenu(menu.getAttribute("aria-expanded") !== "true"),
);
document.addEventListener("click", (e) => {
  if (!menu.contains(e.target)) toggleMenu(false);
});
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape" && menu.getAttribute("aria-expanded") === "true") {
    toggleMenu(false);
    menu.focus();
  }
});
const filters = document.getElementById("filters");
const rows = document.querySelectorAll("[data-group]");
function filter(id) {
  for (const button of filters.children)
    button.setAttribute("aria-pressed", button.dataset.filter === id);
  for (const row of rows) row.hidden = id !== "0" && row.dataset.group !== id;
}
filters.hidden = false;
for (const button of filters.children)
  button.addEventListener("click", () => filter(button.dataset.filter));
window.addEventListener("hashchange", () => {
  const target = document.getElementById(location.hash.slice(1));
  if (target?.hidden && target.dataset.group) {
    filter("0");
    target.scrollIntoView();
  }
});
const runChecks = document.getElementById("run-checks");
const results = document.getElementById("check-results");
const summary = document.getElementById("check-summary");
const cases = [
  { key: "groundtruth", name: "GroundTruth", engine: () => GroundTruth },
  { key: "agentops", name: "AgentOps", engine: () => AgentOps },
  { key: "morrow", name: "Morrow", engine: () => Morrow },
];
const scripts = new Map();
function loadEngine(test) {
  if (!scripts.has(test.key)) {
    const ready = new Promise((resolve, reject) => {
      const script = document.createElement("script");
      script.src = "projects/" + test.key + "/engine.js";
      script.onload = resolve;
      script.onerror = () => {
        scripts.delete(test.key);
        script.remove();
        reject(new Error("Unavailable demo"));
      };
      document.head.append(script);
    });
    scripts.set(test.key, ready);
  }
  return scripts.get(test.key);
}
function renderResult(test, outcome) {
  const item = document.createElement("li");
  const label = document.createElement("a");
  label.href = "projects/" + test.key + "/index.html";
  label.setAttribute("aria-label", "Open " + test.name + " demo");
  label.textContent = test.name;
  const status = document.createElement("span");
  status.className = "check-status" + (outcome.pass ? " success" : "");
  status.textContent = outcome.pass
    ? "Passed"
    : outcome.unavailable
      ? "Unavailable"
      : "Failed";
  const evidence = document.createElement("span");
  evidence.textContent = outcome.summary;
  item.append(label, status, evidence);
  return item;
}
const hideResults = document.getElementById("hide-results");
runChecks.hidden = false;
runChecks.addEventListener("click", async () => {
  if (runChecks.getAttribute("aria-disabled") === "true") return;
  runChecks.setAttribute("aria-disabled", "true");
  runChecks.setAttribute("aria-expanded", "true");
  hideResults.hidden = true;
  results.hidden = false;
  summary.textContent = "Running three simulations…";
  const list = results.querySelector("ul");
  list.replaceChildren();
  const outcomes = await Promise.all(
    cases.map(async (test) => {
      try {
        await loadEngine(test);
        return PortfolioChecks[test.key](test.engine());
      } catch {
        return {
          pass: false,
          unavailable: true,
          summary:
            "This simulation could not finish. Open the demo or retry the checks.",
        };
      }
    }),
  );
  const passed = outcomes.filter((x) => x.pass).length;
  list.replaceChildren(...outcomes.map((o, i) => renderResult(cases[i], o)));
  summary.textContent = passed + " of " + cases.length + " checks passed";
  runChecks.querySelector("span").textContent = "Run again";
  hideResults.hidden = false;
  runChecks.removeAttribute("aria-disabled");
});
hideResults.addEventListener("click", () => {
  results.hidden = true;
  runChecks.setAttribute("aria-expanded", "false");
  runChecks.querySelector("span").textContent = "Run all three checks";
  runChecks.focus();
});
