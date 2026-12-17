"""Delegation: a subagent is a tool whose implementation is another agent loop."""
from __future__ import annotations

from .core import Model, Tool, run


# [start:subagent]
def subagent_tool(model, tools, max_steps=15):
    readonly = [t for t in tools
                if t.effect == "read"]

    def investigate(question: str) -> str:
        res = run(question, model, readonly,
                  max_steps=max_steps,
                  system="Investigate; report "
                  "findings with file:line. "
                  "Do not modify anything.")
        return (res.answer or
                f"(helper stopped: {res.status})")

    return Tool(
        "investigate",
        "Delegate a self-contained question to a "
        "read-only helper with a fresh context. "
        "Returns a short report.",
        {"question": {"type": "string"}},
        investigate)
# [end:subagent]
