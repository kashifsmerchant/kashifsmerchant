"""Strict JSON parsing, atomic checkpoints and run locks."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import tempfile

from .engine import MAX_JSON, MAX_STATE, WorkflowError, encode


def _unique(items):
    result = {}
    for key, value in items:
        if key in result:
            raise WorkflowError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def loads(data, limit=MAX_JSON):
    if len(data) > limit:
        raise WorkflowError(f"JSON input exceeds {limit} bytes")
    try:
        value = json.loads(data, object_pairs_hook=_unique)
        encode(value, limit)
        return value
    except (RecursionError, ValueError) as exc:
        raise WorkflowError(str(exc)) from exc


def read(path, limit=MAX_JSON):
    with Path(path).open("rb") as source:
        return loads(source.read(limit + 1), limit)


def save(path, state):
    path = Path(path)
    data = encode(state, MAX_STATE + 1024)
    handle, temp = tempfile.mkstemp(dir=path.parent, prefix=".checkpoint-")
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as output:
            output.write(data)
            output.flush()
            os.fsync(output.fileno())
        os.replace(temp, path)
    finally:
        Path(temp).unlink(missing_ok=True)


@contextmanager
def locked(path, *, new=False):
    path = Path(path)
    lock = path.with_suffix(path.suffix + ".lock")
    try:
        with lock.open("x", encoding="utf-8") as output:
            output.write(str(os.getpid()))
    except FileExistsError as exc:
        raise WorkflowError(f"Run is locked: {lock}") from exc
    try:
        if path.is_symlink():
            raise WorkflowError("State files cannot be symbolic links")
        if new and path.exists():
            raise WorkflowError(f"{path} exists. Choose a new --state path.")
        yield
    finally:
        lock.unlink(missing_ok=True)
