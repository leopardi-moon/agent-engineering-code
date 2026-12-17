"""Tests for the standalone labs and their independent checks."""

import contextlib
import io
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from miniagent.core import Reply, jsonl_logger
from miniagent.demo import REPO, grade_fix, main
from miniagent.models import ScriptedModel
from miniagent.recovery_demo import KEY, REPORT, LocalPublisher, reconcile, send_with_lost_ack
from miniagent.retrieval_demo import (
    EXPECTED, QUESTION, agentic_retrieval, grade_answer, load_passages,
    read_claims, retrieved, score_retrieval, search,
)
from miniagent.tools import Workspace


class TestCodingStudy(unittest.TestCase):
    def test_offline_demo_transitions_and_grades(self):
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()) as out:
            trace = Path(tmp) / "run.jsonl"
            main(["--trace", str(trace)])
            events = [json.loads(line) for line in trace.read_text().splitlines()]
        test_outputs = [event["observation"] for event in events
                        if event.get("call") in {"call_0", "call_3"}]
        self.assertEqual([output.splitlines()[0] for output in test_outputs],
                         ["FAILED", "PASSED"])
        self.assertIn("Final state grade: PASSED", out.getvalue())
        self.assertIn("window = xs[i:i + w]", (REPO / "stats.py").read_text())

    def test_declined_edit_does_not_count_as_success(self):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            main(["--deny-edits"])
        self.assertIn("not permitted: declined", out.getvalue())
        self.assertIn("Final state grade: FAILED", out.getvalue())

    def test_grade_rejects_changes_to_tests(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(shutil.copytree(REPO, Path(tmp) / "repo"))
            (work / "test_stats.py").write_text("")
            self.assertFalse(grade_fix(work))

    def test_additional_tests_detect_a_fix_that_only_passes_public_tests(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(shutil.copytree(REPO, Path(tmp) / "repo"))
            (work / "stats.py").write_text(
                "def trailing_mean(xs, w):\n"
                "    return [10, 15, 25, 35] if w == 2 else xs\n"
            )
            self.assertTrue(Workspace(work).run_tests().startswith("PASSED"))
            self.assertFalse(grade_fix(work))

    def test_live_mode_preserves_the_approval_boundary_after_answering(self):
        with (
            patch("miniagent.models.ClaudeModel", return_value=ScriptedModel([Reply("Done.")])),
            patch.object(Workspace, "run_tests") as tests,
            contextlib.redirect_stdout(io.StringIO()),
        ):
            main(["--live"])
            tests.assert_not_called()

    def test_workspace_search_keeps_results_inside_the_workspace(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            work = root / "repo"
            work.mkdir()
            (work / "inside.py").write_text("marker = 'inside'\n")
            outside = root / "outside.py"
            outside.write_text("marker = 'outside'\n")
            (work / "linked.py").symlink_to(outside)
            self.assertEqual(Workspace(work).search("marker"),
                             "inside.py:1: marker = 'inside'")


class TestRetrievalStudy(unittest.TestCase):
    def setUp(self):
        self.passages = load_passages()

    def test_fixed_retrieval_can_rank_first_and_still_miss_evidence(self):
        evidence = search(self.passages, QUESTION)
        self.assertEqual([p.id for p in evidence], ["v2-overview"])
        self.assertEqual(score_retrieval(evidence), (1 / 3, 1.0))
        self.assertFalse(grade_answer(read_claims(evidence), evidence))

    def test_bounded_agentic_retrieval_grounds_all_claims(self):
        result = agentic_retrieval(self.passages)
        evidence = retrieved(result.messages)
        self.assertEqual((result.status, result.steps), ("answered", 4))
        self.assertEqual(score_retrieval(evidence), (1.0, 1.0))
        self.assertTrue(grade_answer(json.loads(result.answer), evidence))

    def test_access_and_version_filter_before_ranking(self):
        query = "pilot batch operations maximum"
        public = search(self.passages, query, top_k=10)
        staff = search(self.passages, query, audience="staff", top_k=10)
        v1 = search(self.passages, query, version="v1", top_k=10)
        self.assertNotIn("v2-internal", [p.id for p in public])
        self.assertEqual(staff[0].id, "v2-internal")
        self.assertEqual([p.id for p in v1], ["v1-count"])

    def test_correct_numbers_without_retrieved_evidence_are_rejected(self):
        self.assertFalse(grade_answer(EXPECTED, search(self.passages, QUESTION)))


class TestRecoveryStudy(unittest.TestCase):
    def test_recovers_a_lost_acknowledgement_without_resending(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            log_path = root / "events.jsonl"
            service = LocalPublisher(root / "published")
            send_with_lost_ack(log_path, service, KEY, REPORT)
            reopened = LocalPublisher(service.directory)
            with patch.object(reopened, "publish") as send:
                self.assertIn("without sending", reconcile(log_path, reopened))
                self.assertEqual(reconcile(log_path, reopened), "already confirmed")
                send.assert_not_called()
            events = [json.loads(line) for line in log_path.read_text().splitlines()]
            self.assertEqual([e["status"] for e in events], ["pending", "unknown", "confirmed"])
            self.assertEqual(reopened.lookup(KEY), REPORT)
            self.assertEqual(len(list(service.directory.iterdir())), 1)

    def test_resends_when_the_service_confirms_absence(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            log_path = root / "events.jsonl"
            publisher = LocalPublisher(root / "published")
            jsonl_logger(str(log_path))({"status": "pending", "key": KEY, "report": REPORT})
            self.assertIn("confirmed absence", reconcile(log_path, publisher))
            self.assertEqual(publisher.lookup(KEY), REPORT)

    def test_reusing_key_with_changed_content_is_a_conflict(self):
        with tempfile.TemporaryDirectory() as tmp:
            publisher = LocalPublisher(Path(tmp))
            publisher.publish(KEY, REPORT)
            with self.assertRaises(ValueError):
                publisher.publish(KEY, REPORT + "extra")
            self.assertEqual(publisher.lookup(KEY), REPORT)


if __name__ == "__main__":
    unittest.main()
