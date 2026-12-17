"""Context construction: what the model sees is a function of the history."""
from __future__ import annotations


def chars(messages: list[dict]) -> int:
    total = 0
    for m in messages:
        total += len(m.get("content", "") or "")
        if m["role"] == "assistant":
            total += len(m["reply"].text)
    return total


# [start:compact]
def elide_old_results(keep_last=4, min_chars=500):
    """Replace all but the last `keep_last` long
    tool results by a stub. The history itself is
    untouched; only the model's view shrinks."""
    def view(messages: list[dict]) -> list[dict]:
        idx = [i for i, m in enumerate(messages)
               if m["role"] == "tool"]
        old = set(idx[:-keep_last] if keep_last
                  else idx)
        out = []
        for i, m in enumerate(messages):
            n = len(m.get("content") or "")
            if i in old and n > min_chars:
                m = {**m, "content":
                     f"[elided {n} chars; call the "
                     "tool again if needed]"}
            out.append(m)
        return out
    return view
# [end:compact]
