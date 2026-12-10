"""Tests for exact-HEAD verification reuse/omission, review contradiction guard, and atomic triage."""

from pathlib import Path
import subprocess
import tempfile
import unittest

from todo_flow import evidence, git_ops, state_machine, triage, worktrees
from todo_flow.store import Conflict, Store


def init_repo(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", "-b", "main"], cwd=path, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.name", "Test"], cwd=path, check=True)
    subprocess.run(["git", "config", "user.email", "t@example.invalid"], cwd=path, check=True)
    (path / "readme.txt").write_text("v1\n", encoding="utf-8")
    subprocess.run(["git", "add", "."], cwd=path, check=True)
    subprocess.run(["git", "commit", "-m", "Init"], cwd=path, check=True, capture_output=True)


def doc(tid="t-ev", **extra):
    out = {
        "id": tid,
        "title": f"Track {tid}",
        "goal": "Goal",
        "scope": "Scope",
        "evidence": "Evidence",
        "area": ["docs"],
        "conditions": [
            {"id": "c1", "text": "Condition 1", "method": "Check 1"},
            {"id": "c2", "text": "Condition 2", "method": "Check 2"},
        ],
    }
    out.update(extra)
    return out


class TestV2EvidenceAndTriage(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.repo = self.root / "repo"
        init_repo(self.repo)
        self.store = Store(self.root / "todo")
        self.store.init(self.repo, launcher="git", verify=[["python3", "-c", "print('ok')"]])
        self.store.register(doc())
        prep = worktrees.prepare_worktree(self.store, "t-ev", launcher="git")
        self.wt = Path(prep["path"])
        (self.wt / "readme.txt").write_text("v2\n", encoding="utf-8")
        git_ops.git(["add", "readme.txt"], self.wt)
        git_ops.git(["commit", "-m", "Update readme"], self.wt)
        self.head = git_ops.head_sha(self.wt)

    def tearDown(self):
        self.tmp.cleanup()

    def test_verification_reuses_unchanged_receipt_and_records_honest_omission(self):
        first = evidence.run_verification(self.store, "t-ev")
        self.assertTrue(first["ok"])
        self.assertFalse(first["reused"])

        second = evidence.run_verification(self.store, "t-ev")
        self.assertTrue(second["ok"])
        self.assertTrue(second["reused"])
        self.assertEqual(second["id"], first["id"])

        omitted = evidence.run_verification(
            self.store, "t-ev", skip_reason="Copy-only wording edit inspected directly"
        )
        self.assertEqual(omitted["outcome"], "omitted")
        self.assertIsNone(omitted["ok"])
        self.assertTrue(evidence.is_verified_for_head(self.store, "t-ev", self.head))

    def test_review_rejects_head_mismatch_and_contradictory_approval(self):
        with self.assertRaises(Conflict):
            evidence.record_review(
                self.store,
                "t-ev",
                {
                    "head": "0" * 40,
                    "verdict": "met",
                    "summary": "Wrong head",
                    "conditions": [
                        {"id": "c1", "verdict": "met", "evidence": "ok"},
                        {"id": "c2", "verdict": "met", "evidence": "ok"},
                    ],
                },
            )

        # Self-contradictory: claims verdict='met' while p0=1 -> forced cannot-assess
        forced = evidence.record_review(
            self.store,
            "t-ev",
            {
                "head": self.head,
                "verdict": "met",
                "summary": "Looks good except one blocker",
                "counts": {"p0": 1, "p1": 0, "p2": 0, "p3": 0},
                "conditions": [
                    {"id": "c1", "verdict": "met", "evidence": "ok"},
                    {"id": "c2", "verdict": "met", "evidence": "ok"},
                ],
            },
        )
        self.assertEqual(forced["verdict"], "cannot-assess")
        self.assertIn("Contradictory", forced["forcedReason"])
        self.assertFalse(evidence.is_review_met_for_head(self.store, "t-ev", self.head))

    def test_atomic_triage_blocks_in_scope_escape_and_commits_follow_ups(self):
        evidence.run_verification(self.store, "t-ev")
        rev = evidence.record_review(
            self.store,
            "t-ev",
            {
                "head": self.head,
                "verdict": "met",
                "summary": "Met with one optional finding",
                "counts": {"p0": 0, "p1": 0, "p2": 1, "p3": 0},
                "conditions": [
                    {"id": "c1", "verdict": "met", "evidence": "verified"},
                    {"id": "c2", "verdict": "met", "evidence": "verified"},
                ],
                "findings": [
                    {
                        "id": "f-1",
                        "observation": "Follow-up polish opportunity",
                        "evidence": "readme.txt:1",
                        "severity": "p2",
                        "scope": "out-of-scope",
                    }
                ],
            },
        )
        self.assertEqual(rev["verdict"], "met")
        watch = self.store.add_watch(
            "Old docs watch", "Check after update", "Docs edited", "Verify", area=["docs"]
        )
        state_machine.land_track(self.store, "t-ev")

        # Attempt to escape an in-scope obligation to new-track -> rejected atomically (0 tracks created)
        with self.assertRaises(Conflict):
            triage.apply_triage(
                self.store,
                "t-ev",
                {
                    "summary": "Bad escape",
                    "dispositions": [
                        {
                            "source": "f-1",
                            "action": "new-track",
                            "scope": "in-scope",
                            "reason": "Deferring original obligation",
                            "evidence": "readme.txt:1",
                            "registration": doc("escaped-track"),
                        },
                        {
                            "source": watch["id"],
                            "action": "resolved",
                            "scope": "out-of-scope",
                            "reason": "Fixed",
                            "evidence": "Verified in merged commit",
                        },
                    ],
                },
            )
        self.assertFalse(self.store.track_exists("escaped-track"))
        self.assertEqual(self.store.watches(status="open")[0]["id"], watch["id"])

        # Valid atomic batch registers out-of-scope follow-up as planned and resolves watch
        receipt = triage.apply_triage(
            self.store,
            "t-ev",
            {
                "summary": "Disposed all sources cleanly",
                "dispositions": [
                    {
                        "source": "f-1",
                        "action": "new-track",
                        "scope": "out-of-scope",
                        "reason": "Separate optional enhancement",
                        "evidence": "readme.txt:1",
                        "registration": doc("follow-up-polish"),
                    },
                    {
                        "source": watch["id"],
                        "action": "resolved",
                        "scope": "out-of-scope",
                        "reason": "Addressed by landed change",
                        "evidence": "Verified in merged readme.txt",
                    },
                ],
            },
        )
        self.assertTrue(receipt["cleared"])
        self.assertTrue(triage.is_triage_cleared(self.store, "t-ev"))
        self.assertEqual(self.store.track("follow-up-polish")["status"], "planned")
        self.assertEqual(len(self.store.watches(status="open")), 0)


if __name__ == "__main__":
    unittest.main()
