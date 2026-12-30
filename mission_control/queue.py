"""Single-host durable scheduler. Each transition and its audit entry are atomic."""

from contextlib import contextmanager
import sqlite3, json, time, uuid, threading, math
from dataclasses import dataclass


def encode(x):
    return json.dumps(x, sort_keys=True, separators=(",", ":"), allow_nan=False)


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def text(value):
    check(
        type(value) is str and 0 < len(value.strip()) <= 160,
        "Expected nonempty string (max 160)",
    )
    return value


@dataclass(frozen=True)
class Step:
    kind: str
    value: object
    state: dict | None = None

    @classmethod
    def done(cls, result):
        return cls("done", result)

    @classmethod
    def advance(cls, state, note):
        return cls("queued", note, state)

    @classmethod
    def approval(cls, state, proposal):
        return cls("waiting", proposal, state)


class Queue:
    def __init__(self, path, clock=time.time):
        self.clock = clock
        self.lock = threading.RLock()
        self.db = sqlite3.connect(path, timeout=10, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""
  PRAGMA journal_mode=WAL;
  CREATE TABLE IF NOT EXISTS jobs(
    id TEXT PRIMARY KEY,agent TEXT NOT NULL,payload TEXT NOT NULL,
    status TEXT NOT NULL, state TEXT NOT NULL DEFAULT '{}', result TEXT,
    proposal TEXT, approval TEXT, created REAL,updated REAL, available REAL,
    version INTEGER DEFAULT 1,steps INTEGER DEFAULT 0,max_steps INTEGER,
    attempts INTEGER DEFAULT 0,max_attempts INTEGER,
    previous TEXT,lease TEXT,expires REAL,worker TEXT,error TEXT);
  CREATE INDEX IF NOT EXISTS ready ON jobs(status,available);
  CREATE TABLE IF NOT EXISTS events(seq INTEGER PRIMARY KEY,job TEXT,at REAL,actor TEXT,event TEXT,detail TEXT);
  CREATE INDEX IF NOT EXISTS by_job ON events(job,seq);
  """)

    @contextmanager
    def transaction(self):
        with self.lock, self.db:
            self.db.execute("begin immediate")
            yield self.clock()

    def _event(self, id, t, actor, event, detail=None):
        self.db.execute(
            "insert into events(job,at,actor,event,detail) values (?,?,?,?,?)",
            (id, t, text(actor), event, encode(detail)),
        )

    def _row(self, id):
        r = self.db.execute("select * from jobs where id=?", (id,)).fetchone()
        check(r, "Unknown job")
        return dict(r)

    def _update(self, row, t, actor, status, detail=None, **values):
        values.update(status=status, updated=t, version=row["version"] + 1)
        if status != "running":
            values.update(lease=None, worker=None, expires=None)
        sql = ",".join(k + "=?" for k in values)
        self.db.execute(
            "update jobs set " + sql + " where id=?", (*values.values(), row["id"])
        )
        self._event(row["id"], t, actor, status, detail)

    @staticmethod
    def decode(row):
        for k in ("payload", "state", "proposal", "approval", "result"):
            if row[k] is not None:
                row[k] = json.loads(row[k])
        return row

    def submit(
        self, agent, payload, *, id=None, actor="client", max_attempts=3, max_steps=100
    ):
        text(agent)
        check(type(payload) is dict, "Expected object payload")
        check(
            type(max_attempts) is int
            and 1 <= max_attempts <= 25
            and type(max_steps) is int
            and 1 <= max_steps <= 10000,
            "Invalid execution budget",
        )
        id = uuid.uuid4().hex if id is None else text(id)
        raw = encode(payload)
        with self.transaction() as t:
            old = self.db.execute("select * from jobs where id=?", (id,)).fetchone()
            if old:
                check(
                    (
                        old["agent"],
                        old["payload"],
                        old["max_attempts"],
                        old["max_steps"],
                    )
                    == (agent, raw, max_attempts, max_steps),
                    "Idempotency key already bound to a different request",
                )
                return id
            self.db.execute(
                "insert into jobs(id,agent,payload,status,created,updated,available,max_attempts,max_steps) values (?,?,?,'queued',?,?,?,?,?)",
                (id, agent, raw, t, t, t, max_attempts, max_steps),
            )
            self._event(id, t, actor, "queued")
            return id

    def get(self, id):
        with self.lock:
            row = self._row(id)
            row.pop("lease")
            row["events"] = [
                dict(r, detail=json.loads(r["detail"]))
                for r in self.db.execute(
                    "select * from events where job=? order by seq", (id,)
                )
            ]
            return self.decode(row)

    def list(self, status=None, limit=100, offset=0):
        check(
            type(limit) is int
            and 1 <= limit <= 1000
            and type(offset) is int
            and offset >= 0,
            "Invalid page",
        )
        with self.lock:
            return [
                dict(r)
                for r in self.db.execute(
                    "select id,agent,status,created,updated,version,steps,attempts,worker,expires,error from jobs where (? is null or status=?) order by created desc,rowid desc limit ? offset ?",
                    (status, status, limit, offset),
                )
            ]

    def control(self, id, action, actor, version):
        """Operator decisions always apply to a specific snapshot."""
        with self.transaction() as t:
            r = self._row(id)
            s = r["status"]
            check(
                type(version) is int and r["version"] == version,
                "Stale revision. Refresh the job.",
            )
            if action == "cancel" and s in ("queued", "running", "paused", "waiting"):
                self._update(r, t, actor, "cancelled")
            elif action == "pause" and s in ("running", "queued", "waiting"):
                self._update(
                    r,
                    t,
                    actor,
                    "paused",
                    previous="queued" if s == "running" else s,
                    attempts=r["attempts"] - int(s == "running"),
                )
            elif action == "resume" and s == "paused":
                self._update(r, t, actor, r["previous"], previous=None)
            elif action == "retry" and s == "failed" and r["steps"] < r["max_steps"]:
                self._update(
                    r,
                    t,
                    actor,
                    "queued",
                    "operator retry",
                    attempts=0,
                    error=None,
                    available=t,
                )
            elif action in ("approve", "reject") and s == "waiting":
                approval = dict(
                    actor=actor,
                    action=action,
                    proposal=json.loads(r["proposal"]),
                    version=version,
                )
                self._update(
                    r,
                    t,
                    actor,
                    "queued" if action == "approve" else "rejected",
                    approval,
                    approval=encode(approval),
                    available=t,
                )
            else:
                raise ValueError(f"Cannot {action} a {s} job")
        return self.get(id)

    def _failure(self, r, t, error):
        failed = r["attempts"] >= r["max_attempts"]
        self._update(
            r,
            t,
            r["worker"],
            "failed" if failed else "queued",
            error,
            error=error,
            available=t + min(300, 2 ** (r["attempts"] - 1)),
        )

    def claim(self, worker, agents, seconds=60):
        text(worker)
        agents = list(agents)
        check(
            agents and math.isfinite(seconds) and seconds > 0, "Invalid agents or lease"
        )
        with self.transaction() as t:
            for expired in self.db.execute(
                "select * from jobs where status='running' and expires<=?", (t,)
            ).fetchall():
                self._failure(expired, t, "Lease expired")
            names = ",".join("?" for _ in agents)
            row = self.db.execute(
                f"select * from jobs where status='queued' and available<=? and agent in ({names}) order by available,rowid limit 1",
                (t, *agents),
            ).fetchone()
            if not row:
                return None
            self._update(
                row,
                t,
                worker,
                "running",
                lease=uuid.uuid4().hex,
                worker=worker,
                expires=t + seconds,
                attempts=row["attempts"] + 1,
            )
            return self.decode(self._row(row["id"]))

    def _active(self, id, lease, t):
        r = self._row(id)
        check(
            r["status"] == "running" and r["lease"] == lease and r["expires"] > t,
            "Lost worker lease",
        )
        return r

    def renew(self, id, lease, seconds=60):
        check(math.isfinite(seconds) and seconds > 0, "Invalid duration")
        with self.transaction() as t:
            self._active(id, lease, t)
            self.db.execute("update jobs set expires=? where id=?", (t + seconds, id))

    def finish(self, id, lease, step):
        check(
            isinstance(step, Step) and step.kind in ("done", "waiting", "queued"),
            "Invalid step",
        )
        with self.transaction() as t:
            r = self._active(id, lease, t)
            k = step.kind
            n = r["steps"] + 1
            if k != "done" and n >= r["max_steps"]:
                self._update(
                    r,
                    t,
                    r["worker"],
                    "failed",
                    "Step budget exhausted",
                    steps=n,
                    error="Step budget exhausted",
                )
                return
            if k != "done":
                check(type(step.state) is dict, "Expected state object")
            if k == "waiting":
                check(
                    type(step.value) is dict and step.value,
                    "A concrete proposal is required",
                )
            self._update(
                r,
                t,
                r["worker"],
                k,
                step.value if k != "done" else None,
                steps=n,
                attempts=0,
                error=None,
                state=encode(step.state) if step.state is not None else r["state"],
                result=encode(step.value) if k == "done" else None,
                proposal=encode(step.value) if k == "waiting" else None,
                approval=None,
                available=t,
            )

    def fail(self, id, lease, error):
        with self.transaction() as t:
            self._failure(self._active(id, lease, t), t, str(error)[:500])


class Worker:
    """Only execute explicitly registered handlers. Handlers receive a snapshot and a renewal callback."""

    def __init__(self, queue, handlers, *, name="worker", lease_seconds=60):
        self.q = queue
        self.handlers = dict(handlers)
        self.name = name
        self.seconds = lease_seconds

    def once(self):
        job = self.q.claim(self.name, self.handlers, self.seconds)
        if not job:
            return None
        id = job["id"]
        lease = job.pop("lease")

        def heartbeat():
            self.q.renew(id, lease, self.seconds)

        try:
            step = self.handlers[job["agent"]](job, heartbeat)
            self.q.finish(id, lease, step)
        except Exception as exc:
            try:
                self.q.fail(id, lease, type(exc).__name__)
            except ValueError:
                pass
        return self.q.get(id)

    def run(self, interval=1):
        while True:
            if not self.once():
                time.sleep(interval)
