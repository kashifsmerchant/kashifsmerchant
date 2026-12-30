"""Self-contained local report. Treat exported reports as private data."""

import json, html
from pathlib import Path


def report(path, title, metrics, rows, columns):
    payload = json.dumps([rows, columns], ensure_ascii=True, allow_nan=False).replace(
        "<", "\\u003c"
    )
    header = (
        Path(__file__)
        .with_name("report.html")
        .read_text(encoding="utf8")
        .replace("NAME_HERE", html.escape(title))
    )
    boxes = "".join(
        "<div><strong>" + html.escape(str(v)) + "</strong>" + html.escape(k) + "</div>"
        for k, v in metrics.items()
    )
    Path(path).write_text(
        header.replace("BOXES_HERE", boxes).replace("PAYLOAD_HERE", payload),
        encoding="utf8",
    )
