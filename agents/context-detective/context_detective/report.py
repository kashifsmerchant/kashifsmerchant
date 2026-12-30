"""Offline, progressive HTML report. User data only appears as escaped text."""
from html import escape

STYLE = """
*{box-sizing:border-box}
body{font:16px/1.52 -apple-system,BlinkMacSystemFont,"Segoe UI",Arial,sans-serif;background:#f7f8f5;color:#10272e;margin:0}
main{width:min(1120px,93%);margin:auto;padding:36px 0}
header,.bar,summary,.labels,footer,.rail{display:flex;align-items:center;gap:14px;flex-wrap:wrap}
header,footer,.bar{justify-content:space-between}
.brand{font-weight:700;letter-spacing:-.5px;font-size:21px;display:flex;align-items:center;gap:10px}
.brand svg{background:#10272e;border-radius:10px;padding:6px}
small,.sub,footer{color:#506466;font-size:14px}
h1,h2,h3,p{margin:0}
h1{font-size:clamp(30px,4.8vw,52px);font-weight:680;letter-spacing:-.052em;line-height:1.12;margin:35px 0 12px}
h2{font-size:24px;line-height:1.2;letter-spacing:-.7px}
h3{font-size:17px;margin:16px 0 6px}
.intro{max-width:72ch;color:#4b6266}
.grid,.compare{display:grid;gap:14px;grid-template-columns:1fr 1fr 1.3fr;margin:24px 0}
.grid section,details{border:1px solid #dde3df;border-radius:17px;background:white;box-shadow:0 3px 6px #0b303309;min-width:0}
.grid section{padding:22px;display:flex;flex-direction:column;align-items:start}
.grid b{letter-spacing:-1.7px;font-size:38px;line-height:1.5}
.grid section:last-child{background:linear-gradient(120deg,#10272e,#14474b);border:none;color:white}
.grid section:last-child small{color:#c9e6e1}
.grid small{margin-top:auto}
.grid span{font-weight:600}
.bar{margin:30px 0 16px}.labels{gap:8px}
input,select,button{font:inherit;font-size:14px;color:#10272e;background:white;border:1px solid #c8d4d1;border-radius:9px;padding:10px 13px;max-width:100%;min-width:0}
button,select,summary{cursor:pointer}button{background:#096c60;color:white;border-color:#096c60}
label{max-width:100%}label span{font-size:13px;color:#41585a;display:block;margin-bottom:4px}
.labels{align-items:flex-end}
button:hover{background:#075046}
:focus-visible{outline:3px solid #ec804c;outline-offset:3px}
details{margin-bottom:13px}
summary{padding:18px 22px;list-style:none}
summary::-webkit-details-marker{display:none}
summary:before{content:'+';color:#096c60;font-size:24px}
details[open] summary:before{content:'−'}
summary strong{font-size:18px;letter-spacing:-.4px;overflow-wrap:anywhere;flex:1}
summary:hover{background:#096c6008;border-radius:17px}
.tag{font-size:13px;font-weight:600;display:inline-block;padding:4px 10px;border-radius:8px;background:#e2f2eb;color:#096055}
.error{background:#ffebe2;color:#922f10}
.warning{background:#fff1cd;color:#725318}
.body{padding:0 22px 20px;overflow-wrap:anywhere}
.issue{display:grid;grid-template-columns:1fr 1.6fr;gap:16px;padding:12px 0;font-size:15px;border-top:1px solid #e3eae8}
.issue small{display:block}
.compare{grid-template-columns:1fr 1fr;gap:12px;margin:12px 0}
.compare section{border-radius:12px;background:#f3f6f5;padding:15px;min-width:0}
.compare section+section{background:#eaf5f0}
ol{margin:8px 0 4px;padding-left:22px}
code{font-size:13px}
table{width:100%;table-layout:fixed;border-collapse:collapse;font-size:14px;text-align:left}
th,td{padding:9px 10px 9px 0;border-bottom:1px solid #dfe7e3;vertical-align:top}
th{color:#506466}table:last-child tr:last-child td{border-bottom:none}
.rail{margin-top:10px;gap:7px}
footer{margin:22px 0 0}
@media(max-width:730px){
main{padding-top:18px}
.grid,.compare,.issue{grid-template-columns:1fr;gap:8px}
.grid section{padding:12px 16px}
.grid b{font-size:31px}summary{padding:14px;gap:8px}
summary strong{flex:1 0 80%}.body{padding:0 14px 14px}
.labels{width:100%}label,input,select{width:100%}
}
@media print{.labels{display:none}body{background:white}.grid section:last-child,.grid section:last-child small{color:#10272e}}
"""

SCRIPT = """
const byId=id=>document.getElementById(id);
const records=Array.from(document.querySelectorAll('details'));
const q=byId('q'), rule=byId('rule'), all=byId('all');
const shown=()=>records.filter(r=>!r.hidden);
function caption(){
  const matches=shown();
  byId('total').textContent=matches.length+' of '+records.length+' traces';
  all.disabled=matches.length===0;
  all.textContent=matches.length && matches.every(r=>r.open)?'Collapse all':'Expand all';
}
function filter(){
  for(const record of records){
    const found=record.querySelector('strong').textContent.toLowerCase().includes(q.value.trim().toLowerCase());
    record.hidden=!found || (rule.value!=='' && !record.dataset.codes.split(' ').includes(rule.value));
  }
  byId('empty').hidden=shown().length>0;
  caption();
}
q.addEventListener('input',filter);
rule.addEventListener('change',filter);
all.addEventListener('click',()=>{
  const value=!shown().every(r=>r.open);
  for(const record of shown()) record.open=value;
  caption();
});
for(const record of records)record.addEventListener('toggle',caption);
byId('filters').hidden=false;
filter();
"""


def _refs(values):
    return ", ".join(escape(value) for value in values) or "None"


def _trace(trace, rules, opened):
    issues, replay = trace["issues"], trace["replay"]
    errors = sum(issue["severity"] == "error" for issue in issues)
    state = "error" if errors else "warning" if issues else ""
    text = "Review" if issues else "Clear"
    if errors:
        text = "1 error" if errors == 1 else f"{errors} errors"
    codes = " ".join(sorted({issue["code"] for issue in issues}))
    supported = sum(c["supported"] for c in trace["claims"])
    lines = [
        f'<details data-codes="{escape(codes)}"{" open" if opened else ""}>',
        f'<summary><strong>{escape(trace["id"])}</strong><small>{escape(trace["as_of"])}</small>',
        f'<small>{supported} of {len(trace["claims"])} supported</small>',
        f'<span class="tag {state}">{text}</span></summary><div class="body">',
    ]
    for issue in issues:
        rule = rules[issue["code"]]
        where = []
        if issue["claim"]:
            where.append(f'Claim {issue["claim"]}')
        if issue["fact"]:
            where.append(escape(issue["fact"]))
        if issue["documents"]:
            where.append(_refs(issue["documents"]))
        lines.append(
            f'<div class="issue"><div><b>{escape(rule["title"])}</b>'
            f'<small>{" · ".join(where)}</small></div><p>{escape(rule["action"])}</p></div>'
        )
    current = "".join(f"<li>{escape(ref)}</li>" for ref in trace["retrieved"])
    after = "".join(
        f'<li>{escape(row["id"])} <small>· {row["score"]}</small></li>'
        for row in replay["candidates"]
    )
    lines.extend([
        '<h3>Retrieval replay</h3><div class="compare">',
        f'<section><b>Observed</b><ol>{current or "<li>None</li>"}</ol>',
        f'<small>Required but missing · {_refs(replay["required_missing_before"])}</small></section>',
        f'<section><b>Eligible ranking</b><ol>{after or "<li>No matches</li>"}</ol>',
        f'<small>Required but missing · {_refs(replay["required_missing_after"])}</small></section></div>',
    ])
    for claim in trace["claims"]:
        before, later = claim["available_before"], claim["available_after"]
        label = "Gained" if later and not before else "Lost" if before and not later else "Available" if later else "Unavailable"
        lines.append(
            f'<h3>Claim {claim["number"]} · {"Supported" if claim["supported"] else "Review"}</h3>'
            f'<p class="sub">Citations · {_refs(claim["citations"])} &nbsp; | &nbsp; Replay evidence · {label}</p>'
        )
        for fact in claim["facts"]:
            lines.append(
                f'<div class="issue"><div><code>{escape(fact["key"])}</code>'
                f'<small>{escape(fact["status"])}</small></div>'
                f'<div>Matches · {_refs(fact["matching_sources"])}<br>'
                f'Disagrees · {_refs(fact["disagreeing_sources"])}</div></div>'
            )
    if trace["evidence"]:
        lines.append('<h3>Source provenance</h3><table><thead><tr><th>Document</th><th>Policy</th><th>Source</th></tr></thead><tbody>')
        for row in trace["evidence"]:
            lines.append(
                f'<tr><td>{escape(row["id"])}</td><td>{escape(row["policy"])}</td>'
                f'<td>{escape(row.get("source", "—"))}</td></tr>'
            )
        lines.append("</tbody></table>")
    return "".join(lines) + "</div></details>"


def render_html(report: dict) -> str:
    """Return an offline report for a result from diagnose()."""
    s = report["summary"]
    options = "".join(
        f'<option value="{escape(code)}">{escape(report["rules"][code]["title"])} ({count})</option>'
        for code, count in s["issue_counts"].items()
    )
    sections = "".join(
        _trace(trace, report["rules"], n == 0) for n, trace in enumerate(report["traces"])
    )
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>Context Detective · Retrieval audit</title>
<style>{STYLE} [hidden]{{display:none}}</style></head>
<body><main>
<header><div class="brand"><svg width="38" height="38" viewBox="0 0 28 28" aria-hidden="true">
<circle cx="11" cy="11" r="8" fill="none" stroke="#9fe3ce" stroke-width="2.5"/>
<path d="M16 17l8 8M8 11h6" stroke="#ff936c" stroke-width="3" stroke-linecap="round"/></svg>Context Detective</div>
<small>Local audit &nbsp; / &nbsp; {escape(report["ranker"].upper())} · Top {report["top_k"]}</small></header>
<h1>What did the agent miss?</h1>
<p class="intro">Compare the original retrieval with a search limited to documents the agent could use at the time. Replay measures evidence availability. It does not change answers or citations.</p>
<div class="grid">
<section><span>Traces with errors</span><b>{s["traces_with_errors"]} / {s["traces"]}</b>
<small>Required sources missing · {s["missing_before"]} of {s["required_total"]}</small></section>
<section><span>Supported claims</span><b>{s["supported"]} / {s["claims"]}</b>
<small>With valid citations and matching facts</small></section>
<section><span>Claims with available evidence</span><b>{s["available_before"]} → {s["available_after"]}</b>
<small>{s["gained"]} gained · {s["lost"]} lost · Missing now · {s["missing_after"]}</small></section></div>
<div class="bar"><div><h2>Trace review</h2><small id="total" role="status"></small></div>
<div class="labels" id="filters" hidden>
<label><span>Trace ID</span><input id="q" type="search" placeholder="Find a trace"></label>
<label><span>Finding</span><select id="rule"><option value="">All findings</option>{options}</select></label>
<button id="all">Expand all</button></div></div>
<p id="empty" hidden>No matching traces. Clear the search or change the finding.</p>
{sections}
<footer>Text, queries and fact values are omitted. Review identifiers and source labels before sharing.</footer>
</main><script>{SCRIPT}</script></body></html>"""
