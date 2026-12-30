"""Strict, deterministic ingestion for the two record types."""
import json
import math
from datetime import date
from pathlib import Path
from typing import Any


class InputError(ValueError):
    """A record is malformed or an input is ambiguous."""


def _object(pairs):
    item = {}
    for key, value in pairs:
        if key in item:
            raise InputError("duplicate JSON object key")
        item[key] = value
    return item


def _invalid_number(value):
    raise InputError("numbers must be finite")


def _decode(text, location):
    try:
        return json.loads(text, object_pairs_hook=_object, parse_constant=_invalid_number)
    except json.JSONDecodeError as exc:
        raise InputError(f"{location}: invalid JSON at {exc.lineno}:{exc.colno}") from exc
    except InputError as exc:
        raise InputError(f"{location}: {exc}") from exc


def _read(path):
    path = Path(path)
    with path.open(encoding="utf-8-sig") as stream:
        if path.suffix.lower() in {".jsonl", ".ndjson"}:
            return [
                _decode(line, f"{path.name} line {i}")
                for i, line in enumerate(stream, 1)
                if line.strip()
            ]
        return _decode(stream.read(), path.name)


def _name(value, field):
    if not isinstance(value, str) or not value.strip():
        raise InputError(f"{field} must be a nonempty string")
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        raise InputError(f"{field} contains an invalid Unicode character") from None


def _identifier(value, field):
    _name(value, field)
    if value != value.strip() or not value.isprintable():
        raise InputError(f"{field} must be printable, without surrounding whitespace")


def _names(obj, field):
    values = obj.get(field, [])
    if not isinstance(values, list):
        raise InputError(f"{field} must be a list")
    for value in values:
        _identifier(value, field)
    if len(values) != len(set(values)):
        raise InputError(f"{field} contains duplicate identifiers")


def _facts(obj):
    facts = obj.get("facts", {})
    if not isinstance(facts, dict):
        raise InputError("facts must be an object")
    for key, value in facts.items():
        _identifier(key, "fact key")
        if isinstance(value, str):
            _name(value, "fact value")
        elif isinstance(value, float):
            if not math.isfinite(value):
                raise InputError("numeric facts must be finite")
        elif not isinstance(value, (bool, int)):
            raise InputError("fact values must be strings, numbers or booleans")


def _day(value, field):
    try:
        parsed = date.fromisoformat(value)
        if parsed.isoformat() != value:
            raise ValueError
    except (TypeError, ValueError):
        raise InputError(f"{field} must be a date in YYYY-MM-DD format") from None


def _shape(obj, required, optional):
    if not isinstance(obj, dict):
        raise InputError("expected an object")
    missing = set(required) - set(obj)
    if missing:
        raise InputError("missing field " + sorted(missing)[0])
    if set(obj) - set(required) - set(optional):
        raise InputError("unknown field; check the schema in README.md")


def _document(doc):
    _shape(doc, ["id", "text", "source"], ["tenant", "permissions", "facts", "valid_from", "expires_at"])
    _name(doc["text"], "text")
    _identifier(doc["source"], "source")
    _facts(doc)
    for key in ("valid_from", "expires_at"):
        if key in doc:
            _day(doc[key], key)
    if "valid_from" in doc and "expires_at" in doc and doc["valid_from"] >= doc["expires_at"]:
        raise InputError("expires_at must be later than valid_from")


def _trace(trace):
    _shape(trace, ["id", "query", "as_of", "retrieved", "claims"], ["tenant", "permissions", "required_sources"])
    _name(trace["query"], "query")
    _day(trace["as_of"], "as_of")
    _names(trace, "retrieved")
    _names(trace, "required_sources")
    if not isinstance(trace["claims"], list):
        raise InputError("claims must be a list")
    for n, claim in enumerate(trace["claims"], 1):
        try:
            _shape(claim, ["text", "citations"], ["facts"])
            _name(claim["text"], "text")
            _names(claim, "citations")
            _facts(claim)
        except InputError as exc:
            raise InputError(f"claim {n}: {exc}") from exc


def validate(records: list[dict[str, Any]], kind: str) -> None:
    """Validate Python records too, so loaders are optional."""
    if not isinstance(records, list):
        raise InputError(f"{kind} must be a JSON array or JSONL records")
    if not records:
        raise InputError(f"{kind} must contain at least one record")
    seen = set()
    for i, record in enumerate(records, 1):
        try:
            (_document if kind == "corpus" else _trace)(record)
            _identifier(record["id"], "id")
            if record["id"] in seen:
                raise InputError("duplicate id")
            seen.add(record["id"])
            _names(record, "permissions")
            if "tenant" in record:
                _identifier(record["tenant"], "tenant")
        except InputError as exc:
            raise InputError(f"{kind} record {i}: {exc}") from exc


def load_traces(path: str | Path) -> list[dict]:
    records = _read(path)
    validate(records, "traces")
    return records


def load_corpus(path: str | Path) -> list[dict]:
    records = _read(path)
    validate(records, "corpus")
    return records
