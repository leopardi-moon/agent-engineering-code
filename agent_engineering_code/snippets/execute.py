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
