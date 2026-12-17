import shutil
import tempfile
import types
import unittest
from pathlib import Path

from miniagent.context import elide_old_results
from miniagent.core import Reply, Tool, ToolCall, execute, run
from miniagent.demo import REPO, SCRIPT, TASK
from miniagent.evals import pass_at_k, pass_hat_k, run_trials
from miniagent.models import ScriptedModel, call, to_wire
from miniagent.policy import make_gate
from miniagent.subagent import subagent_tool
from miniagent.tools import Workspace


def fresh_repo(tmp):
    return Workspace(shutil.copytree(REPO, Path(tmp) / "repo"))


class TestLoop(unittest.TestCase):
    def test_scripted_fix_passes_tests(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = fresh_repo(tmp)
            res = run(TASK, ScriptedModel(SCRIPT), ws.tools(),
                      gate=make_gate(approve=lambda t, a: True))
            self.assertEqual(res.status, "answered")
            self.assertEqual(res.steps, 5)
            self.assertTrue(ws.run_tests().startswith("PASSED"))

    def test_declined_edit_leaves_repo_unchanged(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = fresh_repo(tmp)
            res = run(TASK, ScriptedModel(SCRIPT), ws.tools(),
                      gate=make_gate())          # approver always says no
            tool_msgs = [m for m in res.messages if m["role"] == "tool"]
            self.assertTrue(any("not permitted" in m["content"] for m in tool_msgs))
            self.assertTrue(ws.run_tests().startswith("FAILED"))

    def test_budget_exhausted(self):
        loop_forever = ScriptedModel(lambda msgs: call("list_files", len(msgs)))
        with tempfile.TemporaryDirectory() as tmp:
            res = run("x", loop_forever, fresh_repo(tmp).tools(), max_steps=3)
        self.assertEqual((res.status, res.answer, res.steps),
                         ("budget_exhausted", None, 3))

    def test_refusal_or_truncation_stops(self):
        res = run("x", ScriptedModel([Reply("partial", stop="max_tokens")]), [])
        self.assertEqual(res.status, "stopped")


class TestExecute(unittest.TestCase):
    def setUp(self):
        self.echo = Tool("echo", "Echo.", {"s": {"type": "string"}}, lambda s: s)
        self.reg = {"echo": self.echo}
        self.allow = lambda t, a: "allow"

    def test_unknown_tool(self):
        obs = execute(ToolCall("1", "nope", {}), self.reg, self.allow)
        self.assertTrue(obs.is_error)

    def test_invalid_args(self):
        obs = execute(ToolCall("1", "echo", {"s": 3}), self.reg, self.allow)
        self.assertIn("should be string", obs.content)
        obs = execute(ToolCall("1", "echo", {"s": "a", "t": 1}), self.reg, self.allow)
        self.assertIn("unexpected", obs.content)

    def test_exception_becomes_observation(self):
        boom = Tool("boom", "", {}, lambda: 1 / 0)
        obs = execute(ToolCall("1", "boom", {}), {"boom": boom}, self.allow)
        self.assertEqual((obs.is_error, obs.content.split(":")[0]),
                         (True, "ZeroDivisionError"))

    def test_truncation(self):
        obs = execute(ToolCall("1", "echo", {"s": "x" * 50}), self.reg,
                      self.allow, max_chars=10)
        self.assertIn("[truncated 40 chars]", obs.content)

    def test_denied_effect(self):
        net = Tool("upload", "", {}, lambda: "sent", effect="external")
        obs = execute(ToolCall("1", "upload", {}), {"upload": net}, make_gate())
        self.assertIn("not available", obs.content)


class TestWorkspace(unittest.TestCase):
    def test_path_escape_blocked(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = fresh_repo(tmp)
            with self.assertRaises(PermissionError):
                ws.read_file("../../etc/passwd")

    def test_edit_requires_unique_match(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = fresh_repo(tmp)
            with self.assertRaises(ValueError):
                ws.edit_file("stats.py", "w", "v")

    def test_search(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertIn("stats.py:4:", fresh_repo(tmp).search(r"def trailing"))


class TestContextAndWire(unittest.TestCase):
    def test_elision_changes_view_not_history(self):
        msgs = [{"role": "user", "content": "t"}]
        for i in range(3):
            msgs.append({"role": "assistant", "reply": call("r", i)})
            msgs.append({"role": "tool", "call_id": f"call_{i}",
                         "content": "y" * 1000, "is_error": False})
        view = elide_old_results(keep_last=1)(msgs)
        self.assertTrue(view[2]["content"].startswith("[elided"))
        self.assertEqual(view[-1]["content"], "y" * 1000)
        self.assertEqual(msgs[2]["content"], "y" * 1000)

    def test_parallel_results_share_one_user_turn(self):
        reply = Reply(calls=[ToolCall("a", "x", {}), ToolCall("b", "y", {})],
                      raw=["<provider blocks>"])
        msgs = [{"role": "user", "content": "t"},
                {"role": "assistant", "reply": reply},
                {"role": "tool", "call_id": "a", "content": "1", "is_error": False},
                {"role": "tool", "call_id": "b", "content": "2", "is_error": True}]
        wire = to_wire(msgs)
        self.assertEqual([m["role"] for m in wire], ["user", "assistant", "user"])
        self.assertEqual([b["tool_use_id"] for b in wire[2]["content"]], ["a", "b"])


class TestClaudeAdapter(unittest.TestCase):
    def test_parses_tool_use_and_text(self):
        from miniagent.models import ClaudeModel
        blocks = [types.SimpleNamespace(type="text", text="Let me look."),
                  types.SimpleNamespace(type="tool_use", id="tu_1",
                                        name="read_file", input={"path": "a"})]
        seen = {}
        def create(**kw):
            seen.update(kw)
            return types.SimpleNamespace(content=blocks, stop_reason="tool_use")
        m = ClaudeModel.__new__(ClaudeModel)
        m.client = types.SimpleNamespace(messages=types.SimpleNamespace(create=create))
        m.model, m.max_tokens = "claude-opus-5-5", 1000
        echo = Tool("read_file", "Read.", {"path": {"type": "string"}}, str)
        r = m.next("sys", [echo], [{"role": "user", "content": "hi"}])
        self.assertEqual((r.text, r.calls[0].id, r.stop), ("Let me look.", "tu_1", "tool_use"))
        self.assertEqual(seen["tools"][0]["input_schema"]["required"], ["path"])
        self.assertIs(r.raw, blocks)


class TestEvalsAndDelegation(unittest.TestCase):
    def test_pass_k(self):
        self.assertAlmostEqual(pass_at_k(5, 3, 3), 1.0)
        self.assertAlmostEqual(pass_hat_k(5, 3, 3), 0.1)
        self.assertAlmostEqual(pass_at_k(10, 5, 1), 0.5)
        self.assertAlmostEqual(pass_hat_k(10, 5, 1), 0.5)

    def test_run_trials_grades_final_state(self):
        def agent(work):
            run(TASK, ScriptedModel(list(SCRIPT)), Workspace(work).tools())
        grade = lambda work: Workspace(work).run_tests().startswith("PASSED")
        self.assertEqual(run_trials(str(REPO), agent, grade, n=2), [True, True])

    def test_subagent_is_read_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = fresh_repo(tmp)
            helper = ScriptedModel([call("edit_file", 0, path="stats.py",
                                         old="w", new="v"),
                                    Reply("found it at stats.py:11")])
            tool = subagent_tool(helper, ws.tools())
            self.assertEqual(tool.fn(question="where is the bug?"),
                             "found it at stats.py:11")
            self.assertTrue(ws.run_tests().startswith("FAILED"))  # unchanged


if __name__ == "__main__":
    unittest.main()
