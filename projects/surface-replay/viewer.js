const $ = (id) => document.getElementById(id),
  canvas = $("mesh"),
  ctx = canvas.getContext("2d");
let a = -0.32,
  b = -0.05,
  scenario = 1,
  mode = 1,
  run = 0,
  elapsed = 0,
  drag = null,
  comparison;
const format = (x) => (x == null ? "—" : x.toFixed(2) + "%");
function color(d, light) {
  const t = Math.min(1, d / 10),
    u = t < 0.5 ? t * 2 : 2 * t - 1;
  const [l, h] =
    t < 0.5
      ? [
          [103, 180, 193],
          [255, 205, 129],
        ]
      : [
          [255, 205, 129],
          [255, 85, 60],
        ];
  return (
    "rgb(" +
    l.map((v, i) => Math.round((v * (1 - u) + h[i] * u) * light)).join(",") +
    ")"
  );
}
function paint() {
  const w = canvas.clientWidth,
    h = canvas.clientHeight,
    dpr = Math.min(window.devicePixelRatio || 1, 2);
  if (
    canvas.width !== Math.round(w * dpr) ||
    canvas.height !== Math.round(h * dpr)
  ) {
    canvas.width = Math.round(w * dpr);
    canvas.height = Math.round(h * dpr);
  }
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, w, h);
  const scale = Math.min((h - 144) / 18, w / 20);
  const points = comparison.points.map((p) => {
    const [x, y, z] = Replay.turn(mode === 0 ? p.raw : p.corrected, a, b);
    return [w / 2 + x * scale, h / 2 - 14 - (y + 0.56) * scale, z * scale];
  });
  const faces = reference.faces
    .map((f) => ({ f, z: points[f[0]][2] + points[f[1]][2] + points[f[2]][2] }))
    .sort((x, y) => x.z - y.z);
  ctx.lineJoin = "round";
  for (const { f } of faces) {
    const [p, q, r] = f.map((idx) => points[idx]),
      d = f.map((idx) => comparison.delta[idx]);
    const blank = d.includes(null);
    const [x, y, z] = p,
      [u, v, w] = q.map((n, i) => n - p[i]),
      [j, k, l] = r.map((n, i) => n - p[i]);
    const nx = v * l - w * k,
      ny = w * j - u * l,
      nz = u * k - v * j;
    const dot =
      ((nx * -0.48 + ny * -0.6 + nz * 0.6) * Math.sign(nz)) /
      (Math.hypot(nx, ny, nz) || 1);
    const lighting = 0.44 + 0.72 * Math.max(0, dot);
    ctx.beginPath();
    ctx.moveTo(x, y);
    ctx.lineTo(q[0], q[1]);
    ctx.lineTo(r[0], r[1]);
    ctx.closePath();
    if (mode !== 2 && !blank) {
      ctx.fillStyle = color((d[0] + d[1] + d[2]) / 3, lighting);
      ctx.fill();
      ctx.lineWidth = 0.68;
      ctx.strokeStyle = ctx.fillStyle;
      ctx.stroke();
    }
    ctx.lineWidth = mode === 2 ? 0.9 : 0.57;
    ctx.strokeStyle = blank
      ? "#d9efeb2e"
      : mode === 2
        ? color((d[0] + d[1] + d[2]) / 3, lighting)
        : "#06283855";
    ctx.stroke();
  }
}
function update() {
  const percent = Number($("time").value);
  comparison = Replay.compare(reference.vertices, scenario, percent / 100);
  const { count, ok, raw, adjusted, regions } = comparison;
  $("pct").textContent = percent + "%";
  $("raw").textContent = ok ? format(raw) : "—";
  $("corrected").textContent = format(adjusted);
  $("detail").textContent = Replay.scenarios[scenario][1];
  const names = ["Upper face", "Midface", "Lower face"];
  $("rows").replaceChildren(
    ...regions.map((n, i) => {
      const row = document.createElement("div");
      row.className = "row";
      row.innerHTML =
        "<span>" + names[i] + "</span><div></div><b>" + format(n) + "</b>";
      row.style.setProperty("--w", Math.min(n * 10, 100) + "%");
      return row;
    }),
  );
  if (!ok)
    $("rows").textContent =
      "A gap in the mesh can look like movement. Restore the missing side before comparing regions.";
  const status = ok
    ? count + " / 468 points matched · Comparison ready"
    : count + " / 468 matched · Below 90% coverage";
  if ($("state").textContent !== status) $("state").textContent = status;
  $("state").className = ok ? "" : "hold";
  paint();
}
function select(i) {
  scenario = i;
  const hud =
    i + 1 + " / 4 · " + Replay.scenarios[i][0] + (i === 3 ? " · Withheld" : "");
  if ($("hud").textContent !== hud) $("hud").textContent = hud;
  Array.from($("cases").children).forEach((button, j) =>
    button.setAttribute("aria-pressed", i === j),
  );
  update();
}
function stop(paused = false) {
  cancelAnimationFrame(run);
  run = 0;
  if (!paused) elapsed = 0;
  $("play").textContent = paused ? "▶  Resume" : "▶  Play all four";
}
Replay.scenarios.forEach(([name], i) => {
  const btn = document.createElement("button");
  btn.textContent = name;
  btn.onclick = () => {
    stop();
    $("time").value = 100;
    select(i);
  };
  $("cases").append(btn);
});
Array.from($("mode").children).forEach(
  (btn, i) =>
    (btn.onclick = () => {
      mode = i;
      Array.from($("mode").children).forEach((button, j) =>
        button.setAttribute("aria-pressed", i === j),
      );
      paint();
    }),
);
$("time").oninput = () => {
  stop();
  update();
};
$("play").onclick = () => {
  if (run) return stop(true);
  const start = performance.now(),
    offset = elapsed,
    reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
  $("play").textContent = "Ⅱ  Pause";
  const loop = (now) => {
    elapsed = offset + Math.max(0, now - start);
    const clock = elapsed / 2800;
    if (clock >= 4) {
      $("time").value = 100;
      select(3);
      stop();
      return;
    }
    const next = Math.floor(clock),
      pct = reduce ? 100 : Math.round(100 * Math.min(1, (clock - next) * 1.7));
    if (scenario !== next || Number($("time").value) !== pct) {
      $("time").value = pct;
      select(next);
    }
    run = requestAnimationFrame(loop);
  };
  run = requestAnimationFrame(loop);
};
function view(x, y) {
  a = Math.max(-1.4, Math.min(1.4, x));
  b = Math.max(-0.9, Math.min(0.9, y));
  paint();
}
canvas.onpointerdown = (e) => {
  canvas.setPointerCapture(e.pointerId);
  drag = [e.clientX, e.clientY, a, b];
};
canvas.onpointermove = (e) => {
  if (drag)
    view(
      drag[2] + (e.clientX - drag[0]) * 0.009,
      drag[3] + (e.clientY - drag[1]) * 0.009,
    );
};
canvas.onlostpointercapture = () => (drag = null);
canvas.onkeydown = (e) => {
  if (!["ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight"].includes(e.key))
    return;
  e.preventDefault();
  view(
    a + ((e.key === "ArrowRight") - (e.key === "ArrowLeft")) * 0.12,
    b + ((e.key === "ArrowDown") - (e.key === "ArrowUp")) * 0.12,
  );
};
$("reset").onclick = () => view(0, 0);
select(scenario);
new ResizeObserver(paint).observe(canvas);
