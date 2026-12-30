"""Deterministic, checkpointed execution of small JSON workflows."""
from collections import deque
from copy import deepcopy
from datetime import datetime, timezone
from hashlib import sha256
from inspect import signature
import json
import re
from uuid import uuid4

from .tools import BUILTINS, OPERATORS, compare

NAME = re.compile(r"[a-zA-Z][a-zA-Z0-9_-]{0,63}")
MAX_JSON = 1024 * 1024
MAX_NODES = 100
MAX_STATE = 12 * MAX_JSON


class WorkflowError(ValueError):
    """Invalid workflow, data or state transition."""


class TransientError(Exception):
    """A tool explicitly allows an automatic retry of this failure."""


def encode(value, limit=MAX_JSON):
    """Reject non-JSON output, oversize data and unwieldy nesting."""
    try:
        data = json.dumps(value, allow_nan=False, sort_keys=True, separators=(",", ":"))
        if len(data) > limit:
            raise WorkflowError(f"JSON exceeds {limit} bytes")
        check_json(value, remaining=72 if limit > MAX_JSON else 60)
        return data
    except (RecursionError, OverflowError, TypeError, ValueError) as exc:
        raise WorkflowError(f"Invalid JSON: {exc}") from exc


def check_json(value, remaining):
    if remaining < 0:
        raise WorkflowError("JSON nesting exceeds maximum depth")
    if isinstance(value, list):
        for item in value:
            check_json(item, remaining - 1)
    elif isinstance(value, dict):
        for key, item in value.items():
            if not isinstance(key, str):
                raise WorkflowError("Object keys must be strings")
            check_json(item, remaining - 1)
    elif type(value) not in (str, int, float, bool, type(None)):
        raise WorkflowError("Use only JSON values")


def checksum(state):
    body = {k: v for k, v in state.items() if k != "checksum"}
    return sha256(encode(body, MAX_STATE).encode()).hexdigest()


def references(expr):
    if isinstance(expr, list):
        for item in expr:
            yield from references(item)
    if isinstance(expr, dict):
        if "$ref" in expr:
            if len(expr) != 1 or not isinstance(expr["$ref"], str):
                raise WorkflowError("A reference must contain only a string $ref")
            yield expr["$ref"]
        else:
            for item in expr.values():
                yield from references(item)


def resolve(expr, state, budget):
    if isinstance(expr, list):
        return [resolve(item, state, budget) for item in expr]
    if not isinstance(expr, dict):
        return expr
    if "$ref" not in expr:
        return {key: resolve(item, state, budget) for key, item in expr.items()}
    ref = expr["$ref"]
    root, *parts = ref.split(".")
    if root == "input":
        value = state["input"]
    else:
        name = parts.pop(0)
        if state["nodes"][name]["status"] == "skipped":
            return None
        value = state["outputs"][name]
    for key in parts:
        if isinstance(value, dict) and key in value:
            value = value[key]
        elif isinstance(value, list) and key.isdecimal() and int(key) < len(value):
            value = value[int(key)]
        else:
            raise WorkflowError(f"Cannot resolve {ref!r}")
    budget[0] -= len(encode(value))
    if budget[0] < 0:
        raise WorkflowError("Resolved references exceed the 1 MiB budget")
    return deepcopy(value)


class Engine:
    def __init__(self):
        self.tools = BUILTINS.copy()

    def register(self, name, fn):
        if not isinstance(name, str) or not NAME.fullmatch(name) or name in self.tools:
            raise WorkflowError("Tool names must be valid, unique identifiers")
        if not callable(fn):
            raise WorkflowError("Expected a callable")
        self.tools[name] = fn
        return self

    def validate(self, flow):
        """Return a stable topological order or raise WorkflowError."""
        encode(flow)
        if not isinstance(flow, dict) or set(flow) - {"name", "nodes"}:
            raise WorkflowError("Expected an object with nodes and optional name")
        if not isinstance(flow.get("name", ""), str):
            raise WorkflowError("Workflow name must be text")
        rows = flow.get("nodes")
        if not isinstance(rows, list) or not 1 <= len(rows) <= MAX_NODES:
            raise WorkflowError(f"Expected 1–{MAX_NODES} nodes")
        pending = {}
        for node in rows:
            if not isinstance(node, dict) or set(node) - {
                "id", "tool", "args", "needs", "when", "join", "retries"
            }:
                raise WorkflowError("Node contains unsupported fields or is not an object")
            name = node.get("id")
            if not isinstance(name, str) or not NAME.fullmatch(name) or name in pending:
                raise WorkflowError(f"Invalid or duplicate node ID: {name!r}")
            tool = node.get("tool")
            if not isinstance(tool, str) or tool not in self.tools:
                raise WorkflowError(f"{name}: unknown tool {tool!r}")
            args = node.get("args", {})
            if not isinstance(args, dict) or "$ref" in args:
                raise WorkflowError(f"{name}: args must be a map of named arguments")
            try:
                signature(self.tools[tool]).bind(**args)
            except (TypeError, ValueError) as exc:
                raise WorkflowError(f"{name}: {exc}") from exc
            needs = node.get("needs", [])
            if not isinstance(needs, list) or not all(isinstance(k, str) for k in needs):
                raise WorkflowError(f"{name}: needs must be an array of node IDs")
            if len(needs) != len(set(needs)) or name in needs:
                raise WorkflowError(f"{name}: duplicate or self dependency")
            if node.get("join", "all") not in ("all", "settled"):
                raise WorkflowError(f"{name}: join must be all or settled")
            tries = node.get("retries", 0)
            if type(tries) is not int or not 0 <= tries <= 5:
                raise WorkflowError(f"{name}: retries must be an integer from 0 to 5")
            if "when" in node:
                test = node["when"]
                if (not isinstance(test, dict) or set(test) != {"left", "op", "right"}
                        or test["op"] not in OPERATORS):
                    raise WorkflowError(f"{name}: when requires left, op and right")
            for ref in references([args, node.get("when")]):
                path = ref.split(".")
                valid = path[0] == "input" or (
                    path[0] == "nodes" and len(path) >= 2 and path[1] in needs
                )
                if not valid or not all(path):
                    raise WorkflowError(f"{name}: invalid path or missing dependency for {ref!r}")
            pending[name] = set(needs)
        downstream = {key: [] for key in pending}
        for name, deps in pending.items():
            for dep in deps:
                if dep not in pending:
                    raise WorkflowError(f"{name}: missing dependency {dep!r}")
                downstream[dep].append(name)
        ready = deque(k for k, v in pending.items() if not v)
        order = []
        while ready:
            name = ready.popleft()
            order.append(name)
            for target in downstream[name]:
                pending[target].remove(name)
                if not pending[target]:
                    ready.append(target)
        if len(order) != len(rows):
            raise WorkflowError("Cycle detected between dependent nodes")
        return order

    def run(self, flow, data, *, checkpoint=None):
        order = self.validate(flow)
        encode(data)
        state = {
            "version": 1, "id": uuid4().hex, "workflow": deepcopy(flow), "input": deepcopy(data),
            "nodes": {k: {"status": "pending", "attempts": 0} for k in order},
            "outputs": {}, "history": [], "status": "running", "current": None,
        }
        return self._advance(state, order, checkpoint)

    def resume(self, state, *, approve=None, reject=None, retry=False, checkpoint=None):
        """Continue one explicit transition, leaving the original snapshot intact."""
        if not isinstance(state, dict) or state.get("version") != 1 or state.get("checksum") != checksum(state):
            raise WorkflowError("Unsupported or modified checkpoint")
        state = deepcopy(state)
        order = self.validate(state["workflow"])
        name = state["current"]
        if not name or sum([approve is not None, reject is not None, bool(retry)]) != 1:
            raise WorkflowError("Select exactly one action for an active run")
        node = state["nodes"][name]
        if state["status"] == "waiting" and name in (approve, reject):
            if reject is not None:
                return self._mark(state, name, "rejected", checkpoint)
            state["outputs"][name] = {"approved": True}
            self._mark(state, name, "done", checkpoint, "Approved")
        elif retry and state["status"] in ("failed", "running"):
            if node["status"] not in ("done", "skipped"):
                node["status"] = "pending"
                node.pop("error", None)
        else:
            raise WorkflowError(f"Expected an action for {name} ({state['status']})")
        return self._advance(state, order, checkpoint)

    def _mark(self, state, name, status, checkpoint, detail=""):
        node = state["nodes"][name]
        node["status"] = status
        state["current"] = name
        state["status"] = "running" if status in ("done", "skipped") else status
        state["history"].append({
            "node": name, "status": status, "attempt": node["attempts"], "detail": detail,
            "at": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
        })
        state["checksum"] = checksum(state)
        if checkpoint:
            checkpoint(state)
        return state

    def _advance(self, state, order, checkpoint):
        by_name = {n["id"]: n for n in state["workflow"]["nodes"]}
        for name in order:
            spec, node = by_name[name], state["nodes"][name]
            if node["status"] in ("done", "skipped"):
                continue
            deps = spec.get("needs", [])
            if spec.get("join") != "settled" and any(
                state["nodes"][k]["status"] == "skipped" for k in deps
            ):
                self._mark(state, name, "skipped", checkpoint, "Dependency skipped")
                continue
            for attempt in range(spec.get("retries", 0) + 1):
                node["attempts"] += 1
                self._mark(state, name, "running", checkpoint)
                try:
                    condition = spec.get("when")
                    if condition and not compare(**resolve(condition, state, [MAX_JSON])):
                        status, detail = "skipped", "Condition was false"
                    else:
                        args = resolve(spec.get("args", {}), state, [MAX_JSON])
                        output = self.tools[spec["tool"]](**args)
                        size = len(encode(output))
                        if len(encode(state, MAX_STATE)) + size > MAX_STATE - MAX_JSON:
                            raise WorkflowError("Combined output exceeds checkpoint capacity")
                        if spec["tool"] == "approval":
                            node["request"] = output
                            status, detail = "waiting", ""
                        else:
                            state["outputs"][name] = deepcopy(output)
                            status, detail = "done", ""
                except Exception as exc:
                    message = f"{type(exc).__name__}: {exc}"[:500]
                    if isinstance(exc, TransientError) and attempt < spec.get("retries", 0):
                        self._mark(state, name, "running", checkpoint, f"Retrying: {message}")
                        continue
                    node["error"] = message
                    return self._mark(state, name, "failed", checkpoint, message)
                self._mark(state, name, status, checkpoint, detail)
                if status == "waiting":
                    return state
                break
        state.update(status="completed", current=None)
        state["checksum"] = checksum(state)
        if checkpoint:
            checkpoint(state)
        return state
