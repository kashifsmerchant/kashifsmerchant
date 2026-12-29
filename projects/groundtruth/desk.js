"use strict";
(() => {
  const G = GroundTruth,
    $ = (id) => document.getElementById(id),
    session = G.session();
  let key = G.library[0].id,
    filter = "errors";
  G.library.forEach((c) => $("case").add(new Option(c.name, c.id)));
  G.reasons.forEach((r) => $("reason").add(new Option(r, r)));
  const format = (d) =>
    new Date(d + "T00:00:00Z").toLocaleDateString("en-GB", {
      day: "numeric",
      month: "short",
      year: "numeric",
      timeZone: "UTC",
    });
  const exclusion = (d) =>
    ({
      Expired: "Expired on " + (d.expires ? format(d.expires) : ""),
      Future: "Takes effect on " + format(d.effective),
      Stale: "Last checked " + d.daysOld + " days ago",
      Superseded: "Replaced by " + d.successor,
      "Other plan": "Applies only to the " + d.scope + " plan",
    })[d.reason] || d.reason;
  const duration = (d) => d + " days";
  const labels = {
    conflict: "Answer on hold",
    insufficient: "No reliable answer",
  };
  const icon =
    '<svg aria-hidden="true" width="20" height="22" viewBox="0 0 20 22" fill="none" stroke="currentColor" stroke-width="1.5"><path d="M3 1h9l5 5v15H3zM12 1v5h5M6 11h8M6 15h6"/></svg>';
  function source(d, decision) {
    const cited = decision.citations.includes(d.id);
    const status = cited ? "Cited" : decision.choice ? "Set aside" : "Eligible";
    return `<details class="source ${cited ? "cited" : ""}" id="src-${d.id}">
     <summary><span class="id">${icon} ${d.id}</span><span class="state">${status}</span>
       <strong>${d.title}</strong>
       <span class="number">${d.days} <small>days</small></span>
       <span class="checked">Checked ${format(d.checked)}</span>
       <span class="expand">View excerpt</span></summary>
     <div class="excerpt"><blockquote>“${d.quote}”</blockquote>
     <p>${d.owner} · ${d.scope} plan</p><p>Effective ${format(d.effective)}${d.replaces ? " · Replaces " + d.replaces : ""}</p></div></details>`;
  }
  function rejected(d) {
    return `<details class="reject"><summary><span class="id">${d.id}</span><span>${d.title}</span><span class="tag">${d.reason}</span></summary><div class="excerpt"><strong>${exclusion(d)}</strong><p>Checked ${format(d.checked)} · ${d.owner}</p><blockquote>“${d.quote}”</blockquote></div></details>`;
  }
  function diagram(choice, rule) {
    const eligible = rule.eligible,
      ok = choice || rule.verdict === "answer",
      none = !eligible.length;
    if (none)
      return `<svg class="paths" aria-hidden="true" viewBox="0 0 340 85">
    <path fill="none" class="quiet" stroke-width="2" d="M100 12H122L160 42H235 M100 42H160 M100 72H122L160 42"/>
    ${rule.facts.map((d, i) => `<g transform="translate(0 ${i * 30})"><rect width="100" height="25" rx="5"/><text x="12" y="17">${d.id}</text><text class="bold" x="60" y="17">${d.days} d</text></g>`).join("")}
    <g transform="translate(235 22)"><rect class="held" width="105" height="40" rx="8"/><text class="answer" x="52" y="25" text-anchor="middle">No source</text></g></svg>`;
    const docs = eligible;
    const line = (idx) =>
      choice && choice.id !== docs[idx].id ? "quiet" : ok ? "ok" : "hot";
    return `<svg class="paths" aria-hidden="true" viewBox="0 0 340 85">
    <g fill="none" stroke-width="2">
     <path class="${line(0)}" d="M111 20h24c26 0 23 22 49 22h55"/>
     <path class="${line(1)}" d="M111 65h24c26 0 23-23 49-23h55"/>
     <circle cx="184" cy="42" r="4" class="junction"/></g>
     ${docs.map((d, i) => `<g transform="translate(0 ${i * 45})"><rect width="111" height="38" rx="7"/><text x="10" y="24">${d.id}</text><text class="bold" x="61" y="24">${d.days} d</text></g>`).join("")}
     <g transform="translate(235 22)"><rect class="${ok ? "accepted" : "held"}" width="105" height="40" rx="8"/><text class="answer" x="52" y="25" text-anchor="middle">${ok ? duration(choice?.days ?? rule.days) : "Conflict"}</text></g></svg>`;
  }
  function draw() {
    const c = G.library.find((d) => d.id === key),
      state = session.read(key),
      { rule, choice } = state;
    const conflict = rule.verdict === "conflict",
      noSource = rule.verdict === "insufficient";
    $("question").textContent = c.question;
    $("coverage").textContent =
      rule.eligible.length + " of " + rule.facts.length + " eligible";
    $("candidates").innerHTML =
      rule.eligible.map((d) => source(d, state)).join("") ||
      '<div class="empty">No eligible evidence. Open each excluded record to see why.</div>';
    $("excluded").innerHTML = rule.facts
      .filter((d) => d.reason)
      .map(rejected)
      .join("");
    $("diagram").innerHTML = diagram(choice, rule);
    $("verdict").textContent = state.days
      ? duration(state.days)
      : labels[rule.verdict];
    $("explain").textContent = choice
      ? "A reviewer selected " +
        choice.title +
        ". The conflicting source still exists."
      : conflict
        ? "Two current policies disagree. The assistant needs a reviewer before it can cite a limit."
        : noSource
          ? "The assistant withholds the answer until a current, approved source becomes available."
          : "Both eligible sources agree. The previous edition and the other plan are excluded.";
    $("citations").innerHTML = state.citations
      .map(
        (s) => `<button class="cite" data-source="${s}">Inspect ${s}</button>`,
      )
      .join("");
    $("review").hidden = !conflict;
    $("review").textContent = choice ? "Undo decision" : "Resolve conflict";
    const records = [
      ["Check sources", rule.facts.length + " documents · Standard plan"],
      [
        conflict
          ? "Flag conflict"
          : noSource
            ? "Withhold answer"
            : "Return supported answer",
        noSource
          ? "No eligible documents"
          : rule.eligible
              .map((d) => d.id + " · " + d.days + " days")
              .join(" / "),
      ],
    ];
    state.events.forEach((e) =>
      records.push([
        e.action === "undo"
          ? "Undo " + e.source + " decision"
          : "Cite " + e.source,
        e.reason || "Conflict reopened",
      ]),
    );
    $("length").textContent = records.length + " steps";
    $("log").innerHTML = records
      .map(([a, b]) => `<li><strong>${a}</strong><p>${b}</p></li>`)
      .join("");
  }
  function updateReview() {
    const radio = $("options").querySelector(":checked");
    $("approve").disabled = !(radio && $("reason").value);
    $("approve").textContent = radio
      ? "Apply " + radio.dataset.days + "-day limit"
      : "Apply decision";
  }
  $("review").onclick = () => {
    const state = session.read(key);
    if (state.choice) {
      session.undo(key);
      draw();
      return;
    }
    $("options").innerHTML =
      "<legend>Source to cite</legend>" +
      state.rule.eligible
        .map(
          (d) =>
            `<label><input type="radio" name="source" value="${d.id}" data-days="${d.days}"><span>${d.title} <small>${d.id}</small></span><strong>${duration(d.days)}</strong></label>`,
        )
        .join("");
    $("reason").value = "";
    updateReview();
    $("modal").showModal();
  };
  $("options").onchange = $("reason").onchange = updateReview;
  $("cancel").onclick = () => $("modal").close();
  $("approve").onclick = () => {
    session.review(
      key,
      $("options").querySelector(":checked").value,
      $("reason").value,
    );
    $("modal").close();
    draw();
  };
  $("citations").onclick = (e) => {
    if (!e.target.dataset.source) return;
    const el = $("src-" + e.target.dataset.source);
    el.open = true;
    el.querySelector("summary").focus();
    el.scrollIntoView({ block: "nearest" });
  };
  $("case").onchange = () => {
    key = $("case").value;
    draw();
  };
  function score() {
    const r = Benchmark.run(Number($("window").value)),
      pct = (a) => Math.round(a * 100) + "%";
    const cards = [
      [
        "Precision",
        pct(r.precision),
        r.tp + " of " + (r.tp + r.fp) + " flags justified",
      ],
      [
        "Recall",
        pct(r.recall),
        r.tp + " of " + (r.tp + r.fn) + " reviews caught",
      ],
      ["Coverage", r.covered + " / 16", "Have eligible evidence"],
      [
        "Errors",
        r.fn + r.fp,
        r.fp +
          " false alarm" +
          (r.fp === 1 ? "" : "s") +
          " · " +
          r.fn +
          " miss" +
          (r.fn === 1 ? "" : "es"),
      ],
    ];
    $("scores").innerHTML = cards
      .map(
        ([title, value, txt]) =>
          `<div><h3>${title}</h3><b>${value}</b><span>${txt}</span></div>`,
      )
      .join("");
    $("diagnostic").textContent =
      "A miss lets a risky answer through. A false alarm delays an answer that the owner supports.";
    const verdict = {
      tp: "Correct hold",
      tn: "Correct pass",
      fp: "False alarm",
      fn: "Miss",
    };
    $("cases").innerHTML = r.rows
      .filter((c) => filter === "all" || ["fp", "fn"].includes(c.kind))
      .map(
        (c) => `<details class="test ${c.kind}">
     <summary><span class="id">${c.id}</span><strong>${c.name}</strong><span class="tag">${verdict[c.kind]}</span></summary>
     <div class="testbody"><div><h3>Owner label · ${c.expected ? "Review" : "Answer"}</h3><p>${c.note}</p></div>
     <div><h3>Rule · ${c.flag ? "Review" : "Answer " + duration(c.result.days)}</h3>
     ${c.result.facts.map((d) => `<p>${d.id} · ${d.days} days · Checked ${d.daysOld} days ago · ${d.reason || "Eligible"}</p>`).join("")}</div></div>
   </details>`,
      )
      .join("");
    for (const b of $("filter").children)
      b.setAttribute("aria-pressed", b.dataset.filter === filter);
  }
  $("filter").onclick = (e) => {
    if (e.target.dataset.filter) {
      filter = e.target.dataset.filter;
      score();
    }
  };
  $("window").onchange = score;
  function tab(bench) {
    $("bench").hidden = !bench;
    $("desk").hidden = bench;
    $("home").setAttribute("aria-pressed", !bench);
    $("benchmark").setAttribute("aria-pressed", bench);
    if (bench) score();
  }
  $("home").onclick = () => tab(false);
  $("benchmark").onclick = () => tab(true);
  $("reset").onclick = () => {
    session.reset();
    key = G.library[0].id;
    $("case").value = key;
    $("window").value = "90";
    filter = "errors";
    for (const el of document.querySelectorAll("details.method"))
      el.open = false;
    $("trail").open = true;
    draw();
    tab(false);
    $("home").focus();
    window.scrollTo(0, 0);
  };
  draw();
})();
