"""Permission gates: decide, outside the model, whether a proposed call may run."""
from __future__ import annotations

from typing import Callable

from .core import Tool


# [start:policy]
def make_gate(allow=("read",),
              ask=("write", "execute"),
              approve=lambda tool, args: False):
    """allow: run; ask: run if approved;
    any other effect: deny."""
    def gate(tool: Tool, args: dict) -> str:
        if tool.effect in allow:
            return "allow"
        if tool.effect in ask:
            ok = approve(tool, args)
            return "allow" if ok else "declined"
        return (f"effect {tool.effect!r} is not "
                "available in this session")
    return gate
# [end:policy]


def console_approver(tool: Tool, args: dict) -> bool:
    print(f"\nThe agent wants to call {tool.name} with {args}")
    return input("Allow? [y/N] ").strip().lower() == "y"
