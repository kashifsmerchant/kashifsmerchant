"""Retrieve local passages and validate an optional selector's exact quotations."""
from importlib import import_module
from math import log
import re

STOP = set("a an the and or in of is do this that under what how why does when who which to with for can may tell me are our will must by be it as".split())


def _terms(text):
    return set(re.findall(r"\w+", text.casefold())) - STOP


def ask(reviewed, question, selector=None):
    """Return extractive evidence only. A selector is an explicitly trusted callable."""
    if not question.strip() or len(question) > 1000:
        raise ValueError("Provide a question of 1–1000 characters")
    terms = _terms(question)
    blocks = reviewed["evidence"]
    tokens = [_terms(b["text"]) for b in blocks]
    weights = {term: log(1 + len(blocks) / (1 + sum(term in t for t in tokens))) for term in terms}
    ranks = [sum(weights[w] for w in terms & t) for t in tokens]
    candidates = [blocks[i].copy() for i in sorted(range(len(blocks)), key=lambda i: -ranks[i])
                  if ranks[i] > 0][:8]
    allowed = {b["id"]: b for b in candidates}
    if selector and candidates:
        chosen = selector(question, [dict(b) for b in candidates])
    else:
        chosen = [{"id": b["id"], "quote": b["text"]} for b in candidates[:3]]
    if not isinstance(chosen, list) or len(chosen) > 8:
        raise ValueError("Selector must return a list of up to eight quotations")
    matches = []
    for item in chosen:
        if not isinstance(item, dict) or set(item) != {"id", "quote"}:
            raise ValueError("Each selection must contain id and quote")
        key, quote = item["id"], item["quote"]
        if (not isinstance(key, str) or key not in allowed or not isinstance(quote, str)
                or not quote.strip() or quote not in allowed[key]["text"]):
            raise ValueError("Unsupported quotation. Check the selector's evidence IDs and text.")
        matches.append({**item, "location": allowed[key]["location"]})
    return {"question": question, "matches": matches,
            "status": "evidence_only" if matches else "no_matching_evidence"}


def resolve_selector(spec):
    try:
        module, name = spec.split(":", 1)
        func = getattr(import_module(module), name)
    except (ValueError, ImportError, AttributeError) as exc:
        raise ValueError("Expected a trusted importable module:function") from exc
    if not callable(func):
        raise ValueError("Selector must be callable")
    return func
