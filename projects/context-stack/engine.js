const Stack = (() => {
  const sources = [
    "Account directory",
    "Seat ledger",
    "Support desk",
    "Meeting notes",
    "Metric catalog",
    "Forecast",
    "Team roster",
    "Email",
    "Project board",
    "Calendar",
  ];
  const names = [
    "Orion Retail",
    "Orion Logistics",
    "Lumen Media",
    ...Array.from(
      { length: 97 },
      (_, i) =>
        ["Cinder", "Delta", "Tilia", "Spring", "Opal"][i % 5] +
        " Works " +
        (i + 1),
    ),
  ];
  const people = [
    "Lina Park",
    "Jules West",
    "Mika Bell",
    "Sam Rowan",
    "Aya Simon",
    "Remy Cole",
  ];
  const issues = [
    "Two locations are waiting for their first data sync.",
    "An invoice mapping error blocks rollout.",
    "All launch checks passed.",
  ];
  const personas = [
    {
      name: "North · Account lead",
      tenant: 0,
      rights: [0, 1, 2, 3, 4, 5, 6, 7, 8, 9],
    },
    { name: "North · Contractor", tenant: 0, rights: [0, 2, 8, 9] },
    {
      name: "South · Account lead",
      tenant: 1,
      rights: [0, 1, 2, 3, 4, 5, 6, 7, 8, 9],
    },
  ];
  const key = (t, a) => ["N", "S"][t] + "-" + String(101 + a);
  const adoptionDefinition = "30-day active seats ÷ contracted seats";
  const seatReceipt = (active, seats) => active + " of " + seats + " seats active";
  function validReading(ledger, definition) {
    return (
      definition?.value === adoptionDefinition &&
      Number.isSafeInteger(ledger?.seats) &&
      ledger.seats > 0 &&
      Number.isSafeInteger(ledger.active) &&
      ledger.active >= 0 &&
      ledger.active <= ledger.seats &&
      ledger.value === seatReceipt(ledger.active, ledger.seats)
    );
  }
  function corpus() {
    const rows = [];
    for (let tenant = 0; tenant < 2; tenant++) {
      for (let account = 0; account < names.length; account++) {
        const id = key(tenant, account),
          ix = account + tenant * 17,
          issue = ix % 3;
        for (let day = 1; day <= 10; day++) {
          const owner = people[(ix + (day < 6 ? 1 : 0)) % people.length];
          const seats = 100 + (account % 4) * 50,
            active = Math.round(
              (seats * (72 + ((ix * 11) % 27) + day - 10)) / 100,
            );
          const text = [
            owner,
            seatReceipt(active, seats),
            issues[issue],
            [
              "Sponsor wants a recovery date before signing.",
              "Finance requested a corrected sample.",
              "Sponsor confirmed the rollout.",
            ][issue],
            adoptionDefinition,
            "Earlier forecast: " + (57 + ((ix * 7 + day) % 32)) + "% adoption",
            owner + " · Account team",
            "Review scheduled for June " + (day + 12) + ".",
            [
              "Verify the next sync",
              "Confirm the invoice mapping",
              "Prepare the renewal packet",
            ][issue],
            "Team review · June " + (day + 10),
          ];
          text.forEach((value, source) =>
            rows.push({
              tenant,
              id,
              day,
              source,
              ref: id + "-" + String(source + 1).padStart(2, "0") + "-D" + day,
              value,
              ...(source === 1 ? { active, seats } : {}),
            }),
          );
        }
      }
    }
    return rows;
  }
  function query(rows, { persona, account, revoke = false, revise = false }) {
    const role = personas[persona];
    if (
      !role ||
      !Number.isInteger(account) ||
      account < 0 ||
      account >= names.length
    )
      throw new RangeError("Unknown view");
    const id = key(role.tenant, account);
    const visible = rows.filter(
      (r) =>
        r.tenant === role.tenant &&
        role.rights.includes(r.source) &&
        (!revoke || r.source !== 1),
    );
    const matching = visible.filter((r) => r.id === id);
    const latest = new Map();
    for (const row of matching) {
      if (!latest.has(row.source) || latest.get(row.source).day < row.day)
        latest.set(row.source, row);
    }
    const old = latest.get(1),
      def = latest.get(4);
    // Withhold a reading if its source contradicts the approved calculation.
    const canMeasure = validReading(old, def);
    if (revise && canMeasure && old.active < old.seats) {
      const active = old.active + 1;
      latest.set(1, {
        ...old,
        active,
        value: seatReceipt(active, old.seats),
        ref: old.ref + "-R2",
      });
    }
    const evidence = Array.from(latest.values()).sort(
      (a, b) => a.source - b.source,
    );
    const facts = [
      ["Owner", 0],
      ["Delivery", 2],
      ["Sponsor", 3],
      ["Next step", 8],
    ].flatMap(([label, s]) =>
      latest.has(s)
        ? [{ label, text: latest.get(s).value, ref: latest.get(s).ref }]
        : [],
    );
    const usage = latest.get(1);
    const metric = canMeasure
      ? {
          value: Math.round((1000 * usage.active) / usage.seats) / 10,
          receipt: usage.value,
          refs: [usage.ref, def.ref],
        }
      : null;
    return {
      id,
      account: names[account],
      facts,
      metric,
      evidence,
      scopeCount: visible.length,
      matchCount: matching.length,
    };
  }
  return { sources, personas, names, corpus, query };
})();
if (typeof module !== "undefined") module.exports = Stack;
