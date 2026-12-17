"""Offline demo: a scripted model fixes the bug in examples/buggy_repo.

    python -m miniagent.demo            # scripted, offline
    python -m miniagent.demo --live     # Claude (needs anthropic + API key)
"""
from __future__ import annotations

import argparse
import shutil
import tempfile
from pathlib import Path

from .core import Reply, jsonl_logger, run
from .evals import pass_at_k, pass_hat_k, run_trials
from .models import ScriptedModel, call
from .policy import console_approver, make_gate
from .tools import Workspace

REPO = Path(__file__).resolve().parent.parent / "examples" / "buggy_repo"
ADDITIONAL_TESTS = REPO.with_name("buggy_repo_grader") / "test_additional.py"
TASK = "The tests in this repository fail. Find the bug and fix it."

# [start:script]
SCRIPT = [
    call("run_tests", 0),
    call("read_file", 1, path="stats.py"),
    call("edit_file", 2, path="stats.py",
         old="window = xs[i:i + w]",
         new="window = xs[max(0, i-w+1):i+1]"),
    call("run_tests", 3),
    Reply("Fixed: the window looked forward "
          "(xs[i:i+w]); it now ends at i. "
          "Both tests pass."),
]
# [end:script]



SYSTEM = (
    "You fix bugs in Python repositories. Run the tests before and after editing. "
    "Fix the implementation without modifying the tests."
)


def grade_fix(work: Path) -> bool:
    """Grade the changed implementation with the fixture's original tests."""
    implementation = work / "stats.py"
    public_tests = work / "test_stats.py"
    if any(path.is_symlink() or not path.is_file() for path in (implementation, public_tests)):
        return False
    if public_tests.read_bytes() != (REPO / "test_stats.py").read_bytes():
        return False
    with tempfile.TemporaryDirectory() as tmp:
        verifier = Path(tmp)
        shutil.copyfile(REPO / "test_stats.py", verifier / "test_stats.py")
        shutil.copyfile(ADDITIONAL_TESTS, verifier / ADDITIONAL_TESTS.name)
        shutil.copyfile(implementation, verifier / "stats.py")
        return Workspace(verifier).run_tests().startswith("PASSED")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--live", action="store_true", help="use the optional Claude adapter")
    mode.add_argument("--deny-edits", action="store_true", help="decline the scripted edit")
    mode.add_argument("--trials", type=int, metavar="N", help="grade N fresh offline runs")
    parser.add_argument("--trace", type=Path, help="save events to a new JSONL file")
    args = parser.parse_args(argv)
    if args.trials is not None:
        if args.trials < 1 or args.trace:
            parser.error("--trials needs a positive count and runs without --trace")

        def agent(work: Path):
            run(TASK, ScriptedModel(SCRIPT), Workspace(work).tools(), system=SYSTEM,
                gate=make_gate(approve=lambda tool, _: True))

        outcomes = run_trials(REPO, agent, grade_fix, n=args.trials)
        successes = sum(outcomes)
        print(f"Verified fixes: {successes}/{args.trials}")
        print(f"pass@1: {pass_at_k(args.trials, successes, 1):.3f}")
        print(f"pass^{args.trials}: {pass_hat_k(args.trials, successes, args.trials):.3f}")
        return

    if args.trace:
        try:
            args.trace.touch(exist_ok=False)
        except OSError as exc:
            parser.error(f"cannot create trace file: {exc}")
    write_event = jsonl_logger(str(args.trace)) if args.trace else None

    def log(event):
        print(event)
        if write_event:
            write_event(event)

    with tempfile.TemporaryDirectory() as tmp:
        work = Path(shutil.copytree(REPO, Path(tmp) / "repo"))
        ws = Workspace(work)
        if args.live:
            from .models import ClaudeModel
            model, approve = ClaudeModel(), console_approver
        else:
            script = SCRIPT
            if args.deny_edits:
                script = SCRIPT[:3] + [Reply("The edit was declined; the bug remains.")]
            model = ScriptedModel(script)

            def approve(tool, _args):
                return not (args.deny_edits and tool.effect == "write")

        result = run(TASK, model, ws.tools(), system=SYSTEM, gate=make_gate(approve=approve),
                     max_steps=20, log=log)
        print("\nstatus:", result.status, "| steps:", result.steps)
        print("answer:", result.answer)
        if not args.live:
            print("Final state grade:", "PASSED" if grade_fix(work) else "FAILED")
        # Live tool executions take place only through the approval gate.


if __name__ == "__main__":
    main()
