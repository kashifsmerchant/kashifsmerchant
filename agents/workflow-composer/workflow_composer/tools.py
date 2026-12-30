"""Side-effect-free tools available to all runners, including the local UI."""

from math import isfinite

OPERATORS = ("eq", "ne", "lt", "lte", "gt", "gte", "in")


def compare(left, op, right):
    if op not in OPERATORS:
        raise ValueError(f"Unsupported comparison: {op}")
    if op == "eq":
        return left == right
    if op == "ne":
        return left != right
    if op == "in":
        if not isinstance(right, list):
            raise ValueError("The right side of 'in' must be an array")
        return left in right
    if op == "lt":
        return left < right
    if op == "lte":
        return left <= right
    if op == "gt":
        return left > right
    return left >= right


def _values(rows, field):
    if not isinstance(rows, list) or not isinstance(field, str):
        raise ValueError("Expected an array of objects and a string field")
    for i, row in enumerate(rows):
        if not isinstance(row, dict) or field not in row:
            raise ValueError(f"Row {i} is missing field {field!r}")
        yield row[field]


def filter_rows(rows, field, op, value):
    if op not in OPERATORS:
        raise ValueError(f"Unsupported comparison: {op}")
    return [rows[i] for i, v in enumerate(_values(rows, field)) if compare(v, op, value)]


def project(rows, fields):
    if not isinstance(fields, list) or not fields or not all(isinstance(k, str) for k in fields):
        raise ValueError("Expected a nonempty list of fields")
    if len(set(fields)) != len(fields):
        raise ValueError("Field names must be unique")
    if not isinstance(rows, list):
        raise ValueError("Expected an array of objects")
    output = []
    for i, row in enumerate(rows):
        if not isinstance(row, dict) or not all(key in row for key in fields):
            raise ValueError(f"Missing required fields in row {i}")
        output.append({key: row[key] for key in fields})
    return output


def total(rows, field):
    result = 0
    for n in _values(rows, field):
        if type(n) not in (int, float) or not isfinite(n):
            raise ValueError(f"Field {field!r} must contain finite numbers")
        result += n
    return result


def group_count(rows, field):
    counts = {}
    for key in _values(rows, field):
        if not isinstance(key, str):
            raise ValueError("Group labels must be strings")
        counts[key] = counts.get(key, 0) + 1
    return counts


def record(**fields):
    return fields


def approval(message, preview=None):
    if not isinstance(message, str) or not message.strip():
        raise ValueError("Approval needs a nonempty message")
    return {"message": message, "preview": preview}


BUILTINS = {
    "filter": filter_rows, "project": project, "sum": total, "count_by": group_count,
    "record": record, "approval": approval,
}


def route_text(text, routes, fallback="review"):
    """Pick the route with the most distinct matching words, escalating ties."""
    import re
    if not isinstance(text, str) or not isinstance(routes, dict) or not routes:
        raise ValueError("Expected text and a nonempty map of routes to keywords")
    if not isinstance(fallback, str):
        raise ValueError("Fallback must be a string")
    tokens = set(re.findall(r"\w+", text.casefold()))
    evidence = {}
    for name, words in routes.items():
        if not isinstance(words, list) or not all(
            isinstance(word, str) and re.fullmatch(r"\w+", word) for word in words
        ):
            raise ValueError("Each route must contain an array of single words")
        evidence[name] = sorted(tokens.intersection(word.casefold() for word in words))
    score = max(map(len, evidence.values()))
    best = [name for name, hits in evidence.items() if len(hits) == score]
    matched = score > 0 and len(best) == 1
    return {"route": best[0] if matched else fallback, "matched": matched, "evidence": evidence}


BUILTINS["route_text"] = route_text
