"""Audit an observed run and replay search with the original query."""
from collections import Counter
from copy import deepcopy
from math import isfinite

from .data import InputError, validate
from .ranking import Ranker, bm25

# Severity, explanation and one specific next step. No free-form inputs in messages.
RULES = {
    "denied": ("error", "Source outside access policy", "Check tenant isolation and require all grants before retrieval."),
    "unknown": ("error", "Document absent from corpus", "Resolve the ID against the original versioned corpus."),
    "expired": ("error", "Expired evidence", "Apply the exclusive end date before ranking."),
    "future": ("error", "Evidence from the future", "Replay with documents valid on the trace date."),
    "required_missing": ("error", "Required source unavailable in context", "Check access, dates and retrieval coverage. Keep access restrictions in place."),
    "outside_context": ("error", "Citation outside retrieved context", "Require citations to point to documents actually seen by the agent."),
    "uncited": ("warning", "Claim has no citations", "Attach an eligible citation or flag the answer for review."),
    "unverified": ("warning", "Claim lacks structured facts", "Annotate the assertion or send it to a reviewer."),
    "unsupported": ("error", "Claim lacks matching cited evidence", "Verify each expected fact against the cited document version."),
    "conflict": ("error", "Eligible sources disagree", "Compare the versions and scope of these sources before answering."),
    "contradicted": ("error", "Evidence contradicts a claim", "Correct the assertion or resolve its scope with the source owner."),
    "empty": ("warning", "No eligible context retrieved", "Check whether any permitted document matches the request."),
    "no_claims": ("warning", "No claims recorded", "Review the abstention or check the claim extraction stage."),
}


def _policy(doc, trace):
    if doc is None:
        return "unknown"
    if (doc.get("tenant") is not None and doc["tenant"] != trace.get("tenant")
            or not set(doc.get("permissions", [])).issubset(trace.get("permissions", []))):
        return "denied"
    if doc.get("valid_from", "") > trace["as_of"]:
        return "future"
    if "expires_at" in doc and doc["expires_at"] <= trace["as_of"]:
        return "expired"
    return "eligible"


def _same(a, b):
    # Python otherwise equates True and 1.
    return isinstance(a, bool) == isinstance(b, bool) and a == b


def _replay(trace, eligible, ranker, k):
    # Never pass privileged, expired or future records, or give the ranker
    # the original citations, assertions or list of expected answers.
    scores = ranker(trace["query"], deepcopy(list(eligible.values())))
    if not isinstance(scores, dict):
        raise InputError("ranker must return a dict of scores")
    for key, value in scores.items():
        if key not in eligible:
            raise InputError("ranker returned a document outside its candidate set")
        if type(value) not in (int, float) or abs(value) > 1.7976931348623157e308 or not isfinite(value):
            raise InputError("ranker must return finite numeric scores")
    return [
        {"id": key, "source": eligible[key]["source"], "score": round(scores[key], 5)}
        for key in sorted(scores, key=lambda ref: (-scores[ref], ref))[:k]
    ]


def _assess(claim, eligible, allowed, context):
    """Compare all annotated facts; scope conflicts to referenced fact keys."""
    facts = []
    for key, value in claim.get("facts", {}).items():
        matching, disagreeing = [], []
        for ref, doc in eligible.items():
            source = doc.get("facts", {})
            if key in source:
                (matching if _same(source[key], value) else disagreeing).append(ref)
        cited = [ref for ref in matching if ref in allowed]
        visible = [ref for ref in matching if ref in context]
        first = next(iter(disagreeing), None)
        split = first is not None and any(
            not _same(eligible[first]["facts"][key], eligible[ref]["facts"][key])
            for ref in disagreeing[1:]
        )
        if (matching and disagreeing) or split:
            status = "conflict"
        elif disagreeing:
            status = "contradicted"
        elif not cited:
            status = "unsupported"
        else:
            status = "supported"
        facts.append({
            "key": key, "status": status, "matching_citations": cited,
            "matching_context": visible, "matching_sources": matching,
            "disagreeing_sources": disagreeing,
        })
    return facts


def _one(trace, corpus, ranker, k):
    eligible = {ref: doc for ref, doc in corpus.items() if _policy(doc, trace) == "eligible"}
    retrieved = trace["retrieved"]
    context = [ref for ref in retrieved if ref in eligible]
    required = trace.get("required_sources", [])
    issues = []
    evidence = {}

    def flag(code, refs=(), claim=None, fact=None):
        issues.append({"code": code, "severity": RULES[code][0],
                       "documents": list(refs), "claim": claim, "fact": fact})

    def inspect(ref):
        if ref in evidence:
            return
        doc = corpus.get(ref)
        status = _policy(doc, trace)
        record = {"id": ref, "policy": status, "retrieved": ref in retrieved}
        if status == "eligible":
            record["source"] = doc["source"]
        else:
            flag(status, [ref])
        evidence[ref] = record

    for ref in dict.fromkeys(retrieved + required):
        inspect(ref)
    missing = [ref for ref in required if ref not in context]
    if missing:
        flag("required_missing", missing)
    if not context:
        flag("empty")
    if not trace["claims"]:
        flag("no_claims")

    ranked = _replay(trace, eligible, ranker, k)
    proposed = [row["id"] for row in ranked]
    claims = []
    for i, claim in enumerate(trace["claims"], 1):
        citations = claim["citations"]
        for ref in citations:
            inspect(ref)
        outside = [ref for ref in citations if ref not in retrieved]
        if outside:
            flag("outside_context", outside, i)
        if not citations:
            flag("uncited", claim=i)
        allowed = [ref for ref in citations if ref in context]
        facts = _assess(claim, eligible, allowed, context)
        if not facts:
            flag("unverified", claim=i)
        for fact in facts:
            refs = fact["matching_sources"] + fact["disagreeing_sources"]
            for ref in refs:
                inspect(ref)
            if fact["status"] != "supported":
                flag(fact["status"], refs, i, fact["key"])

        def complete(pool):
            return bool(facts) and all(
                not fact["disagreeing_sources"] and set(pool).intersection(fact["matching_sources"])
                for fact in facts
            )

        claims.append({
            "number": i, "citations": citations, "facts": facts,
            "supported": complete(allowed) and len(allowed) == len(citations),
            "available_before": complete(context), "available_after": complete(proposed),
        })
    return {
        "id": trace["id"], "as_of": trace["as_of"], "issues": issues,
        "evidence": list(evidence.values()), "claims": claims, "retrieved": retrieved,
        "eligible_retrieved": context, "required_sources": required, "replay": {
            "candidates": ranked,
            "added": [ref for ref in proposed if ref not in retrieved],
            "removed": [ref for ref in retrieved if ref not in proposed],
            "required_missing_before": missing,
            "required_missing_after": [ref for ref in required if ref not in proposed],
        }
    }


def diagnose(traces: list[dict], corpus: list[dict], *, top_k: int = 3,
             ranker: Ranker = bm25) -> dict:
    """Evaluate validated records, returning JSON-compatible report data."""
    if type(top_k) is not int or top_k < 1:
        raise InputError("top_k must be a positive integer")
    validate(traces, "traces")
    validate(corpus, "corpus")
    documents = {doc["id"]: doc for doc in corpus}
    reports = [_one(trace, documents, ranker, top_k) for trace in traces]
    claims = [claim for report in reports for claim in report["claims"]]
    codes = Counter(issue["code"] for report in reports for issue in report["issues"])
    summary = {
        "traces": len(reports), "claims": len(claims),
        "supported": sum(c["supported"] for c in claims),
        "available_before": sum(c["available_before"] for c in claims),
        "available_after": sum(c["available_after"] for c in claims),
        "gained": sum(not c["available_before"] and c["available_after"] for c in claims),
        "lost": sum(c["available_before"] and not c["available_after"] for c in claims),
        "traces_with_errors": sum(any(i["severity"] == "error" for i in r["issues"]) for r in reports),
        "required_total": sum(len(r["required_sources"]) for r in reports),
        "missing_before": sum(len(r["replay"]["required_missing_before"]) for r in reports),
        "missing_after": sum(len(r["replay"]["required_missing_after"]) for r in reports),
        "issue_counts": dict(sorted(codes.items())),
    }
    return {
        "version": 1, "top_k": top_k, "ranker": "bm25" if ranker is bm25 else "custom",
        "summary": summary, "rules": {
            code: {"title": title, "action": action, "severity": severity}
            for code, (severity, title, action) in RULES.items() if code in codes
        },
        "traces": reports,
    }
