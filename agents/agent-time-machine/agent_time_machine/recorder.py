"""Replay read observations in strict order and collect proposed writes."""

from .rules import canonical, need
import json
from datetime import datetime, timezone


def copy(x):
    return json.loads(canonical(x))


class Diverged(ValueError):
    """A new observation would require a live call or differs from the tape."""


class Session:
    def __init__(self, *, readers=None, tape=None):
        self._readers = readers or {}
        self._tape = copy(tape)
        self.events = []
        self._index = 0

    def read(self, name, **params):
        request = dict(name=name, params=copy(params))
        if self._tape is None:
            if name not in self._readers:
                raise ValueError("Unregistered reader: " + name)
            value = self._readers[name](**params)
        else:
            if self._index >= len(self._tape):
                raise Diverged("No more observations")
            item = self._tape[self._index]
            if canonical(item["request"]) != canonical(request):
                raise Diverged(f"Read differs at offset {self._index}")
            value = item["value"]
        self._index += 1
        self.events.append(dict(kind="read", request=request, value=copy(value)))
        return copy(value)

    def propose(self, action, **params):
        """Intents are recorded only. There is deliberately no write adapter."""
        self.events.append(dict(kind="intent", name=action, params=copy(params)))

    def finish(self):
        if self._tape is not None and self._index != len(self._tape):
            raise Diverged("Unused observations")


def record(id, facts, agent, *, readers=None, revision="local"):
    s = Session(readers=readers)
    output = agent(copy(facts), s)
    return dict(
        id=id,
        facts=copy(facts),
        revision=revision,
        at=datetime.now(timezone.utc).isoformat(),
        events=s.events,
        output=copy(output),
    )


def replay(trace, agent, *, overrides=None, observations=None):
    """Only replay trusted, cooperative Python functions. Inputs are isolated by copy."""
    facts = copy(trace["facts"])
    facts.update(copy(overrides or {}))
    tape = copy([e for e in trace["events"] if e["kind"] == "read"])
    for k, value in (observations or {}).items():
        need(type(k) is int and 0 <= k < len(tape), "Invalid observation offset")
        tape[k]["value"] = copy(value)
    s = Session(tape=tape)
    output = copy(agent(copy(facts), s))
    s.finish()
    before = [e for e in trace["events"] if e["kind"] == "intent"]
    after = [e for e in s.events if e["kind"] == "intent"]
    return dict(
        id=trace["id"],
        facts=facts,
        events=s.events,
        output=output,
        output_changed=canonical(output) != canonical(trace["output"]),
        intents_changed=canonical(before) != canonical(after),
        previous=copy(trace["output"]),
        previous_intents=copy(before),
    )
