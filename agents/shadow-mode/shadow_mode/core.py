"""Evaluate paired and delayed decisions without dispatching a candidate action."""

from .rules import need, canonical, DECISIONS
from concurrent.futures import ThreadPoolExecutor
from collections import Counter, defaultdict
from time import monotonic
import threading, json, math, sqlite3


def valid_id(value):
    need(isinstance(value, str) and value.strip(), "Nonempty string required")


def observation(row):
    need(
        type(row) is dict
        and not set(row)
        - {"id", "reference", "candidate", "group", "latency_ms", "error", "weight"},
        "Unexpected observation fields",
    )
    valid_id(row.get("id"))
    valid_id(row.get("group", "all"))
    for k in ("reference", "candidate"):
        if row.get(k) is not None:
            need(
                isinstance(row[k], str) and row[k] in DECISIONS,
                "Expected allow, review or deny",
            )
    need(
        row.get("reference") or row.get("candidate") or row.get("error"),
        "Missing decisions",
    )
    if "error" in row:
        valid_id(row["error"])
        need(row.get("candidate") is None, "Candidate and error conflict")
    for key in ("weight", "latency_ms"):
        if key in row:
            v = row[key]
            need(
                type(v) in (int, float)
                and math.isfinite(v)
                and v >= 0
                and (key != "weight" or v > 0),
                "Invalid weight or latency",
            )
    return {k: v for k, v in row.items() if v is not None}


class Store:
    """Join incoming candidate and reference events in either order."""

    def __init__(self, path):
        self.db = sqlite3.connect(path, timeout=10, check_same_thread=False)
        self.lock = threading.RLock()
        self.db.execute(
            "create table if not exists observations (run text, id text, data text, primary key(run,id))"
        )

    def put(self, run, *rows):
        valid_id(run)
        with self.lock, self.db:
            self.db.execute("begin immediate")
            for event in rows:
                row = observation(event)
                prev = self.db.execute(
                    "select data from observations where run=? and id=?",
                    (run, row["id"]),
                ).fetchone()
                merged = json.loads(prev[0]) if prev else {}
                need(
                    all(k not in merged or merged[k] == v for k, v in row.items()),
                    "Conflicting observation for " + row["id"],
                )
                merged.update(row)
                self.db.execute(
                    "insert or replace into observations values (?,?,?)",
                    (run, row["id"], canonical(observation(merged))),
                )

    def rows(self, run):
        with self.lock:
            return [
                json.loads(r[0])
                for r in self.db.execute(
                    "select data from observations where run=? order by id", (run,)
                )
            ]


def predict(candidate, facts):
    started = monotonic()
    try:
        result = candidate(json.loads(canonical(facts)))
        decision = result.get("decision") if isinstance(result, dict) else result
        need(isinstance(decision, str) and decision in DECISIONS, "Invalid output")
        data = {"candidate": decision}
    except Exception as e:
        data = {"error": type(e).__name__}
    return dict(data, latency_ms=round((monotonic() - started) * 1000, 3))


class Mirror:
    """Bounded background evaluation. Return a future for durability and error checks."""

    def __init__(self, store, run, candidate, workers=2, capacity=64):
        need(type(capacity) is int and capacity > 0, "Positive capacity required")
        self.store, self.run, self.candidate = store, run, candidate
        self.pool = ThreadPoolExecutor(max_workers=workers)
        self.slots = threading.BoundedSemaphore(capacity)

    def submit(self, id, facts, group="all"):
        valid_id(id)
        valid_id(group)
        snapshot = json.loads(canonical(facts))
        if not self.slots.acquire(False):
            self.store.put(self.run, {"id": id, "group": group, "error": "overload"})
            return None

        def work():
            r = {"id": id, "group": group, **predict(self.candidate, snapshot)}
            self.store.put(self.run, r)
            return r

        def release(f):
            self.slots.release()
            if f.cancelled():
                self.store.put(
                    self.run, {"id": id, "group": group, "error": "cancelled"}
                )

        try:
            future = self.pool.submit(work)
            future.add_done_callback(release)
            return future
        except Exception:
            self.slots.release()
            raise

    def close(self):
        self.pool.shutdown(wait=True)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()


def lower_bound(k, n):
    if n == 0:
        return 0
    p = k / n
    z = 1.96
    return max(
        0,
        (p + z * z / (2 * n) - z * math.sqrt((p * (1 - p) + z * z / (4 * n)) / n))
        / (1 + z * z / n),
    )


def stats(rows):
    pairs = [r for r in rows if r.get("reference") and r.get("candidate")]
    n = len(pairs)
    matched = sum(r["status"] == "match" for r in pairs)
    latency = sorted(r["latency_ms"] for r in rows if "latency_ms" in r)
    total = sum(r.get("weight", 1) for r in pairs)
    return dict(
        total=len(rows),
        paired=n,
        missing=len(rows) - n,
        errors=sum("error" in r for r in rows),
        agreement=matched / n if n else None,
        lower95=lower_bound(matched, n),
        weighted_agreement=sum(
            r.get("weight", 1) for r in pairs if r["status"] == "match"
        )
        / total
        if n
        else None,
        new_allows=sum(r["status"] == "new allow" for r in pairs),
        missing_latency=len(rows) - len(latency),
        p95_ms=latency[math.ceil(0.95 * len(latency)) - 1] if latency else None,
        transitions=dict(
            Counter(r["reference"] + " -> " + r["candidate"] for r in pairs)
        ),
    )


def assess(
    rows,
    *,
    min_pairs=30,
    min_lower=0.85,
    max_new_allows=0,
    max_p95=None,
    min_group=1,
    required_groups=(),
):
    for count in (min_pairs, max_new_allows, min_group):
        need(type(count) is int and count >= 0, "Invalid count threshold")
    need(
        min_pairs > 0 and min_group > 0 and 0 <= min_lower <= 1,
        "Invalid release threshold",
    )
    need(
        max_p95 is None or math.isfinite(max_p95) and max_p95 >= 0,
        "Invalid latency limit",
    )
    seen = set()
    groups = defaultdict(list)
    records = []
    for raw in rows:
        r = observation(raw)
        need(r["id"] not in seen, "Duplicate id")
        seen.add(r["id"])
        a, b = r.get("reference"), r.get("candidate")
        r["status"] = (
            "error"
            if "error" in r
            else "pending"
            if not a or not b
            else "match"
            if a == b
            else "new allow"
            if b == "allow"
            else "mismatch"
        )
        r.setdefault("group", "all")
        records.append(r)
        groups[r["group"]].append(r)
    for name in required_groups:
        valid_id(name)
        groups[name]
    summary = stats(records)
    slices = {k: stats(v) for k, v in groups.items()}
    reasons = []
    for name, m, count in [("overall", summary, min_pairs)] + [
        ("group " + k, v, min_group) for k, v in slices.items()
    ]:
        if m["paired"] < count:
            reasons.append(name + ": insufficient paired cases")
        if m["missing"]:
            reasons.append(name + ": missing or failed predictions")
        if m["lower95"] < min_lower:
            reasons.append(name + ": agreement lower bound below target")
        if m["new_allows"] > max_new_allows:
            reasons.append(name + ": new allow limit exceeded")
        if max_p95 is not None and (
            m["missing_latency"] or m["p95_ms"] is None or m["p95_ms"] > max_p95
        ):
            reasons.append(name + ": missing or excessive latency")
    return {
        "gate": "hold" if reasons else "pass",
        "reasons": reasons,
        "summary": summary,
        "groups": slices,
        "rows": records,
    }
