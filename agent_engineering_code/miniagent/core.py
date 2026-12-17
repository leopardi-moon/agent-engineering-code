"""The agent loop and its contracts: about 120 lines, standard library only.

Regions between `# [start:NAME]` and `# [end:NAME]` are printed in the book;
scripts/export_snippets.py copies them to ../snippets/NAME.py.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Callable, Protocol


# [start:contracts]
@dataclass
class ToolCall:
    id: str               # links call and result
    name: str             # which tool
    args: dict[str, Any]  # proposed arguments


@dataclass
class Reply:
    text: str = ""        # prose for the user
    calls: list[ToolCall] = field(
        default_factory=list)
    raw: Any = None       # provider-native content
    stop: str = "end_turn"   # why generation ended


class Model(Protocol):
    def next(self, system: str,
             tools: list["Tool"],
             messages: list[dict]) -> Reply: ...
# [end:contracts]


# [start:tool]
@dataclass
class Tool:
    name: str
    description: str        # written for the model
    params: dict[str, dict] # JSON-Schema properties
    fn: Callable[..., str]  # implementation
    effect: str = "read"    # read|write|execute|
                            # external

    @property
    def schema(self) -> dict:
        return {"type": "object",
                "properties": self.params,
                "required": list(self.params),
                "additionalProperties": False}
# [end:tool]


_JSON_TYPES = {"string": str, "integer": int, "number": (int, float),
               "boolean": bool, "array": list, "object": dict}


def validate(tool: Tool, args: dict) -> str | None:
    """Return an error message, or None if the arguments fit the schema."""
    if not isinstance(args, dict):
        return "arguments must be a JSON object"
    missing = set(tool.params) - set(args)
    extra = set(args) - set(tool.params)
    if missing or extra:
        return f"missing={sorted(missing)} unexpected={sorted(extra)}"
    for key, spec in tool.params.items():
        expected = _JSON_TYPES.get(spec.get("type", "string"), object)
        if not isinstance(args[key], expected) or (
                expected is int and isinstance(args[key], bool)):
            return f"argument {key!r} should be {spec.get('type')}"
    return None


@dataclass
class Observation:
    content: str
    is_error: bool = False


# [start:execute]
def execute(call: ToolCall, tools: dict,
            gate, max_chars=8000) -> Observation:
    tool = tools.get(call.name)
    if tool is None:
        return Observation(
            f"unknown tool {call.name!r}", True)
    problem = validate(tool, call.args)
    if problem:
        return Observation(
            f"invalid arguments: {problem}", True)
    verdict = gate(tool, call.args)  # "allow"
    if verdict != "allow":           # or a reason
        return Observation(
            f"not permitted: {verdict}", True)
    try:
        out = tool.fn(**call.args)
    except Exception as exc:  # errors are data
        return Observation(
            f"{type(exc).__name__}: {exc}", True)
    if len(out) > max_chars:  # protect context
        cut = len(out) - max_chars
        out = (out[:max_chars]
               + f"\n[truncated {cut} chars]")
    return Observation(out)
# [end:execute]


@dataclass
class Result:
    status: str               # "answered" | "budget_exhausted" | "stopped"
    answer: str | None
    messages: list[dict]
    steps: int


def allow_all(tool: Tool, args: dict) -> str:
    return "allow"


# [start:loop]
def run(task: str, model: Model,
        tools: list[Tool], *,
        system="You are a careful assistant.",
        gate=allow_all, view=lambda m: m,
        max_steps=30, log=lambda e: None):
    registry = {t.name: t for t in tools}
    messages = [{"role": "user", "content": task}]
    for step in range(1, max_steps + 1):
        # 1. policy: choose the next action
        reply = model.next(system, tools,
                           view(messages))
        messages.append({"role": "assistant",
                         "reply": reply})
        log({"step": step, "text": reply.text,
             "calls": [(c.name, c.args)
                       for c in reply.calls]})
        # 2. termination
        if reply.stop not in ("end_turn",
                              "tool_use"):
            return Result("stopped", reply.text,
                          messages, step)
        if not reply.calls:
            return Result("answered", reply.text,
                          messages, step)
        # 3. act and observe
        for call in reply.calls:
            obs = execute(call, registry, gate)
            messages.append({
                "role": "tool", "call_id": call.id,
                "content": obs.content,
                "is_error": obs.is_error})
            log({"step": step, "call": call.id,
                 "error": obs.is_error,
                 "observation": obs.content[:200]})
    return Result("budget_exhausted", None,
                  messages, max_steps)
# [end:loop]


def jsonl_logger(path: str) -> Callable[[dict], None]:
    """An append-only event log: one JSON object per line."""
    def log(event: dict) -> None:
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(event, default=str) + "\n")
    return log
