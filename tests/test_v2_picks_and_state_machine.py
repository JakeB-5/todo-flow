"""End-to-end tests for read-only picks, deterministic next_action(), landing, sync, and cleanup."""

from pathlib import Path
import subprocess
import tempfile
import unittest

from todo_flow import evidence, git_ops, picks, state_machine, triage, worktrees
from todo_flow.store import Conflict, Store


def init_git_repo(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", "-b", "main"], cwd=path, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.name", "Test User"], cwd=path, check=True)
    subprocess.run(["git", "config", "user.email", "test@example.invalid"], cwd=path, check=True)
    (path / ".gitignore").write_text("__pycache__/\n", encoding="utf-8")
    (path / "app.py").write_text("VALUE = 1\n", encoding="utf-8")
    subprocess.run(["git", "add", "."], cwd=path, check=True)
    subprocess.run(
        ["git", "commit", "-m", "Initial commit"], cwd=path, check=True, capture_output=True
    )


def make_doc(tid: str, **overrides):
    doc = {
        "id": tid,
        "title": f"Track {tid}",
        "goal": f"Deliver {tid}",
        "scope": "Focused change",
        "evidence": "Reproduced locally",
        "priority": "HIGH",
        "group": "core",
        "area": ["runtime"],
        "conditions": [
            {"id": "c1", "text": "VALUE updated", "method": "python3 check"},
        ],
    }
    doc.update(overrides)
    return doc


class TestV2PicksAndStateMachine(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.repo = self.root / "repo"
        init_git_repo(self.repo)
        self.store = Store(self.root / "todo")
        self.store.init(
            self.repo,
            base="main",
            launcher="git",
            verify=[["python3", "-c", "import app; assert app.VALUE == 2"]],
            max_review_rounds=2,
        )

    def tearDown(self):
        self.tmp.cleanup()

    def test_picks_classifies_ready_decisions_blocked_and_waves(self):
        self.store.register(make_doc("t-a", priority="HIGH", area=["cli"], worktreeGroup="g1"))
        self.store.register(make_doc("t-b", priority="MEDIUM", area=["cli"], worktreeGroup="g1"))
        self.store.register(make_doc("t-c", priority="HIGH", area=["cli"], worktreeGroup=None))
        self.store.register(make_doc("t-dep", dependencies=["t-a"]))
        self.store.register(make_doc("t-dec"))
        self.store.open_decision("t-dec", "Approve API shape?")

        result = picks.evaluate_picks(self.store)
        self.assertEqual([r["id"] for r in result["ready"]], ["t-a", "t-c", "t-b"])
        self.assertEqual([d["id"] for d in result["needsDecision"]], ["t-dec"])
        self.assertEqual([b["id"] for b in result["blocked"]], ["t-dep"])

        # Wave 1 puts t-a and t-c in parallel (soft area overlap noted), pushing shared-group t-b to wave 2
        self.assertEqual(result["waves"][0]["tracks"], ["t-a", "t-c"])
        self.assertEqual(result["waves"][0]["areaOverlaps"][0]["sharedArea"], ["cli"])
        self.assertEqual(result["waves"][1]["tracks"], ["t-b"])
        self.assertEqual(result["suggestedCommand"], "trackrun t-a t-c")

    def test_full_deterministic_lifecycle_to_done(self):
        self.store.register(make_doc("feat-1"))

        # 1. prepare-worktree
        self.assertEqual(
            state_machine.next_action(self.store, "feat-1")["action"], "prepare-worktree"
        )
        prep = worktrees.prepare_worktree(self.store, "feat-1", launcher="git")
        wt = Path(prep["path"])
        self.assertTrue(wt.is_dir())
        self.assertEqual(state_machine.next_action(self.store, "feat-1")["action"], "implement")

        # 2. Direct worker edits & commits inside track worktree
        (wt / "app.py").write_text("VALUE = 2\n", encoding="utf-8")
        self.assertEqual(state_machine.next_action(self.store, "feat-1")["action"], "implement")
        git_ops.git(["add", "app.py"], wt)
        git_ops.git(["commit", "-m", "Update VALUE to 2"], wt)
        head1 = git_ops.head_sha(wt)

        # 3. verify
        self.assertEqual(state_machine.next_action(self.store, "feat-1")["action"], "verify")
        v = evidence.run_verification(self.store, "feat-1")
        self.assertTrue(v["ok"])
        self.assertEqual(state_machine.next_action(self.store, "feat-1")["action"], "review")

        # 4. Review round 1 fails -> fix-loop
        evidence.record_review(
            self.store,
            "feat-1",
            {
                "head": head1,
                "verdict": "unmet",
                "summary": "Add docstring",
                "counts": {"p0": 0, "p1": 1, "p2": 0, "p3": 0},
                "conditions": [{"id": "c1", "verdict": "unmet", "evidence": "Missing doc"}],
            },
        )
        self.assertEqual(state_machine.next_action(self.store, "feat-1")["action"], "fix-loop")

        # 5. Worker fixes directly, commits, re-verifies, review round 2 passes -> land
        (wt / "app.py").write_text('"""Module."""\nVALUE = 2\n', encoding="utf-8")
        git_ops.git(["add", "app.py"], wt)
        git_ops.git(["commit", "-m", "Add module docstring"], wt)
        head2 = git_ops.head_sha(wt)
        self.assertEqual(state_machine.next_action(self.store, "feat-1")["action"], "verify")
        self.assertTrue(evidence.run_verification(self.store, "feat-1")["ok"])

        evidence.record_review(
            self.store,
            "feat-1",
            {
                "head": head2,
                "verdict": "met",
                "summary": "All conditions met",
                "counts": {"p0": 0, "p1": 0, "p2": 0, "p3": 0},
                "conditions": [{"id": "c1", "verdict": "met", "evidence": "Verified VALUE == 2"}],
            },
        )
        self.assertEqual(
            state_machine.next_action(self.store, "feat-1", endpoint="review")["action"], "done"
        )
        self.assertEqual(state_machine.next_action(self.store, "feat-1")["action"], "land")

        # 6. Single-writer land -> triage -> cleanup -> complete -> done
        landed = state_machine.land_track(self.store, "feat-1")
        self.assertTrue(git_ops.is_ancestor(self.repo, head2, landed["merged"]))
        self.assertEqual(state_machine.next_action(self.store, "feat-1")["action"], "triage")

        # Cannot complete before triage or cleanup
        with self.assertRaises(Conflict):
            state_machine.complete_track(self.store, "feat-1")

        triage.apply_triage(self.store, "feat-1", {"summary": "No findings", "dispositions": []})
        self.assertEqual(state_machine.next_action(self.store, "feat-1")["action"], "cleanup")

        cleaned = worktrees.cleanup_worktree(self.store, "feat-1")
        self.assertTrue(cleaned["cleaned"])
        self.assertTrue(cleaned["verifiedGitAbsent"])
        self.assertFalse(wt.exists())

        self.assertEqual(state_machine.next_action(self.store, "feat-1")["action"], "complete")
        state_machine.complete_track(self.store, "feat-1")
        self.assertEqual(state_machine.next_action(self.store, "feat-1")["action"], "done")
        self.assertEqual(self.store.track("feat-1")["status"], "done")

    def test_review_round_cap_escalates_to_awaiting_decision(self):
        self.store.register(make_doc("cap-test"))
        prep = worktrees.prepare_worktree(self.store, "cap-test", launcher="git")
        wt = Path(prep["path"])
        for idx in (1, 2):
            (wt / "app.py").write_text(f"# round {idx}\nVALUE = 2\n", encoding="utf-8")
            git_ops.git(["add", "app.py"], wt)
            git_ops.git(["commit", "-m", f"Round {idx}"], wt)
            head = git_ops.head_sha(wt)
            evidence.run_verification(self.store, "cap-test")
            evidence.record_review(
                self.store,
                "cap-test",
                {
                    "head": head,
                    "verdict": "unmet",
                    "summary": f"Still unmet round {idx}",
                    "counts": {"p0": 0, "p1": 1, "p2": 0, "p3": 0},
                    "conditions": [{"id": "c1", "verdict": "unmet", "evidence": "Gap remains"}],
                },
            )
        nxt = state_machine.next_action(self.store, "cap-test")
        self.assertEqual(nxt["action"], "awaiting-decision")
        self.assertIn("cap", nxt["reason"].lower())

    def test_pull_ff_only_preserves_dirty_checkout_and_other_branch(self):
        (self.repo / "dirty.txt").write_text("user work\n", encoding="utf-8")
        res = git_ops.pull_ff_only(self.repo, "main")
        self.assertFalse(res["synced"])
        self.assertIn("uncommitted changes", res["blocker"])
        self.assertTrue((self.repo / "dirty.txt").exists())

        (self.repo / "dirty.txt").unlink()
        git_ops.git(["checkout", "-b", "other-branch"], self.repo)
        res2 = git_ops.pull_ff_only(self.repo, "main")
        self.assertFalse(res2["synced"])
        self.assertIn("other-branch", res2["blocker"])
        self.assertEqual(git_ops.current_branch(self.repo), "other-branch")


if __name__ == "__main__":
    unittest.main()
