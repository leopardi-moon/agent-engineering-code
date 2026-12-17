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
