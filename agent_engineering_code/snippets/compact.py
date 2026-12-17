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
