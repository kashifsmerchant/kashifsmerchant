const Replay = (() => {
  const scenarios = [
    ["Camera turn", "The camera moves. The surface stays still."],
    ["Smile", "Mouth corners lift and cheeks move forward."],
    ["Brow raise", "The upper face moves. The jaw stays still."],
    [
      "Partial view",
      "One side is missing. The comparison needs more coverage.",
    ],
  ];
  function turn([x, y, z], a, b = 0) {
    const u = x * Math.cos(a) + z * Math.sin(a),
      v = z * Math.cos(a) - x * Math.sin(a);
    return [
      u,
      y * Math.cos(b) - v * Math.sin(b),
      v * Math.cos(b) + y * Math.sin(b),
    ];
  }
  const dist = (a, b) => Math.hypot(...a.map((x, i) => x - b[i]));
  function compare(vertices, scenario, t) {
    const span = dist(vertices[33], vertices[263]);
    const yaw = 0.34 * t;
    const raw = [],
      aligned = [],
      points = [],
      delta = [],
      regions = [[], [], []];
    for (const p of vertices) {
      const [x, y, z] = p;
      const peak = (cx, cy, width, height) =>
        Math.exp(
          -(((Math.abs(x) - cx) / width) ** 2 + ((y - cy) / height) ** 2),
        );
      const smile = scenario === 1 ? t * peak(2.65, -3.95, 1.8, 1.46) : 0;
      const brow = scenario === 2 ? t * peak(3, 3.85, 2.55, 1.3) : 0;
      const observed = turn(
        [
          x + Math.sign(x) * 0.42 * smile,
          y + 0.92 * smile + 0.94 * brow,
          z + 0.32 * smile + 0.18 * brow,
        ],
        yaw,
      );
      const q = turn(observed, -yaw);
      const missing = scenario === 3 && x > 2;
      points.push({ raw: observed, corrected: q, missing });
      if (missing) {
        delta.push(null);
        continue;
      }
      const d = (100 * dist(p, q)) / span;
      raw.push((100 * dist(p, observed)) / span);
      aligned.push(d);
      delta.push(d);
      regions[y > 1.9 ? 0 : y > -2 ? 1 : 2].push(d);
    }
    const rms = (a) => Math.sqrt(a.reduce((s, d) => s + d * d, 0) / a.length);
    const ok = aligned.length / vertices.length >= 0.9;
    return {
      points,
      delta,
      ok,
      raw: rms(raw),
      adjusted: ok ? rms(aligned) : null,
      regions: ok ? regions.map(rms) : [],
      count: aligned.length,
    };
  }
  return { turn, compare, scenarios };
})();
if (typeof module !== "undefined") module.exports = Replay;
