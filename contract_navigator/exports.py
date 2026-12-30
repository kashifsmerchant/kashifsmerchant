"""Private, self-contained reports, review registers and iCalendar dates."""
import csv
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import tempfile
import secrets



def safe_cell(value):
    s = str(value)
    if s.lstrip().startswith(("=", "+", "-", "@", "＝", "＋", "－", "＠")) or s.startswith(("\t", "\r", "\n")):
        return "'" + s
    return s


def _csv(path, rows):
    with path.open("w", encoding="utf-8-sig", newline="") as out:
        csv.writer(out).writerows([safe_cell(x) for x in row] for row in rows)


def _ics(reviewed):
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Contract Navigator//Review//EN",
             "CALSCALE:GREGORIAN"]
    seen = set()
    for d in reviewed["dates"]:
        if d["kind"] == "other":
            continue
        unique = reviewed["source"]["sha256"] + d["date"] + d["label"]
        uid = sha256(unique.encode()).hexdigest()[:32]
        if uid in seen:
            continue
        seen.add(uid)
        summary = d["label"] if d["kind"] == "derived" else "Check " + d["label"].lower()
        lines.extend(["BEGIN:VEVENT", "UID:" + uid + "@contract-navigator.local",
                      "DTSTAMP:" + stamp, "DTSTART;VALUE=DATE:" + d["date"].replace("-", ""),
                      "SUMMARY:" + summary, "CLASS:PRIVATE", "TRANSP:TRANSPARENT", "END:VEVENT"])
    lines.append("END:VCALENDAR")
    return ("\r\n".join(lines) + "\r\n").encode()


def _registers(folder, review):
    evidence = {b["id"]: b for b in review["evidence"]}
    def cites(keys):
        return " | ".join(f"{key} · {evidence[key]['location']}" for key in keys)
    rows = [["severity", "topic", "owner", "reason", "finding", "evidence"]]
    for i in review["issues"]:
        rows.append([i["severity"], i["title"], i["owner"], i["reason"], i["message"], cites(i["evidence"])])
    _csv(folder / "risks.csv", rows)
    rows = [["topic", "owner", "reference", "quote", "metric", "observations"]]
    for c in review["clauses"]:
        for m in c["matches"]:
            ref = m["evidence"]
            rows.append([c["title"], c["owner"], cites([ref]), evidence[ref]["text"],
                         c["metric"] or "", " | ".join(v["phrase"] for v in m["measurements"])])
    _csv(folder / "clauses.csv", rows)
    rows = [["date", "event", "type", "evidence", "basis"]]
    rows += [[d["date"], d["label"], d["kind"], cites(d["evidence"]), d["basis"]] for d in review["dates"]]
    _csv(folder / "dates.csv", rows)
    (folder / "calendar.ics").write_bytes(_ics(review))


def export(reviewed, out, baseline=None):
    from .engine import compare

    dest = Path(out).absolute()
    if dest.exists() or dest.is_symlink():
        raise ValueError("Choose a new output folder. Existing files and directories are never replaced.")
    dest.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    bundle = {"review": reviewed}
    if baseline is not None:
        bundle["comparison"] = compare(baseline, reviewed)
        bundle["baseline"] = baseline
    raw = json.dumps(bundle, ensure_ascii=False, indent=2)
    template = Path(__file__).with_name("report.html").read_text(encoding="utf-8")
    template = template.replace("SCRIPT_NONCE", secrets.token_hex(16))
    safe_json = raw.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    with tempfile.TemporaryDirectory(prefix=".navigator-", dir=dest.parent) as tmp:
        folder = Path(tmp)
        (folder / "review.json").write_text(raw + "\n", encoding="utf-8")
        (folder / "report.html").write_text(template.replace("BUNDLE_JSON", safe_json), encoding="utf-8")
        _registers(folder, reviewed)
        if baseline is not None:
            rows = [["topic", "change", "before", "after", "prior findings", "current findings"]]
            for c in bundle["comparison"]["topics"]:
                rows.append([c["title"], c["kind"], " | ".join(c["before"]["passages"]),
                             " | ".join(c["after"]["passages"]), " | ".join(c["before"]["issues"]),
                             " | ".join(c["after"]["issues"])])
            _csv(folder / "changes.csv", rows)
        folder.rename(dest)
    return dest
