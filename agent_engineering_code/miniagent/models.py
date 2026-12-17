"""Model adapters: a scripted stand-in for tests and a Claude adapter."""
from __future__ import annotations

from typing import Callable

from .core import Reply, Tool, ToolCall


class ScriptedModel:
    """Replays a fixed list of replies, or calls a function of the messages.

    It lets us test the harness (loop, tools, gates, logging) offline and
    deterministically. It says nothing about how well a real model chooses.
    """
    def __init__(self, script: list[Reply] | Callable[[list[dict]], Reply]):
        self.script, self.i = script, 0

    def next(self, system: str, tools: list[Tool], messages: list[dict]) -> Reply:
        if callable(self.script):
            return self.script(messages)
        reply = self.script[min(self.i, len(self.script) - 1)]
        self.i += 1
        return reply


def call(name: str, i: int, **args) -> Reply:
    return Reply(calls=[ToolCall(f"call_{i}", name, args)], stop="tool_use")


# [start:adapter]
class ClaudeModel:
    """Anthropic Messages API adapter."""
    def __init__(self, model="claude-opus-5-5",
                 max_tokens=16000):
        import anthropic  # pip install anthropic
        self.client = anthropic.Anthropic()
        self.model = model
        self.max_tokens = max_tokens

    def next(self, system, tools, messages):
        resp = self.client.messages.create(
            model=self.model,
            max_tokens=self.max_tokens,
            system=system,
            tools=[{"name": t.name,
                    "description": t.description,
                    "input_schema": t.schema}
                   for t in tools],
            messages=to_wire(messages))
        calls = [ToolCall(b.id, b.name, b.input)
                 for b in resp.content
                 if b.type == "tool_use"]
        text = "".join(b.text for b in resp.content
                       if b.type == "text")
        return Reply(text, calls, raw=resp.content,
                     stop=resp.stop_reason)


def to_wire(messages: list[dict]) -> list[dict]:
    out: list[dict] = []
    for m in messages:
        role = m["role"]
        if role == "user":
            out.append({"role": "user",
                        "content": m["content"]})
        elif role == "assistant":  # verbatim
            out.append({"role": "assistant",
                        "content": m["reply"].raw})
        else:  # tool results go in a user turn
            block = {"type": "tool_result",
                     "tool_use_id": m["call_id"],
                     "content": m["content"],
                     "is_error": m["is_error"]}
            last = out[-1] if out else None
            if (last and last["role"] == "user"
                    and isinstance(last["content"],
                                   list)):
                last["content"].append(block)
            else:
                out.append({"role": "user",
                            "content": [block]})
    return out
# [end:adapter]
