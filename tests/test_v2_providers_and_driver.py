"""Tests for Claude/Codex/Gemini (agy) providers, Orca-first routing, and parallel driver."""

import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from todo_flow import driver, providers, state_machine, worktrees
from todo_flow.store import Store


def init_repo(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", "-b", "main"], cwd=path, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.name", "Test"], cwd=path, check=True)
    subprocess.run(["git", "config", "user.email", "t@example.invalid"], cwd=path, check=True)
    (path / "counter.txt").write_text("0\n", encoding="utf-8")
    subprocess.run(["git", "add", "."], cwd=path, check=True)
    subprocess.run(["git", "commit", "-m", "Init"], cwd=path, check=True, capture_output=True)


def make_doc(tid: str):
    return {
        "id": tid,
        "title": f"Track {tid}",
        "goal": f"Write {tid}.txt",
        "scope": "Single file",
        "evidence": "Test",
        "conditions": [{"id": "file-created", "text": "File exists", "method": "Check file"}],
        "workerPlan": {
            "version": 1,
            "roles": {
                "work": {"provider": "agy", "model": "gemini-pro", "effort": "high"},
                "review": {"provider": "claude", "model": "claude-opus-4-6", "effort": "high"},
            },
        },
    }


class TestV2ProvidersAndDriver(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.repo = self.root / "repo"
        init_repo(self.repo)
        self.store = Store(self.root / "todo")
        self.store.init(
            self.repo,
            provider="agy",
            launcher="git",
            verify=[["python3", "-c", "import pathlib; assert pathlib.Path('done.txt').exists()"]],
        )

    def tearDown(self):
        self.tmp.cleanup()

    def test_provider_argv_builders_for_claude_codex_and_gemini_agy(self):
        agy_i = providers.build_interactive_argv(
            "agy", "do work", model="gemini-pro", effort="xhigh", mode="accept-edits"
        )
        self.assertEqual(
            agy_i,
            [
                "agy",
                "--model",
                "gemini-pro",
                "--effort",
                "xhigh",
                "--mode",
                "accept-edits",
                "-i",
                "do work",
            ],
        )

        agy_p = providers.build_headless_argv(
            "agy", "do work", model="gemini-pro", effort="medium", add_dirs=[self.root]
        )
        self.assertEqual(
            agy_p,
            [
                "agy",
                "-p",
                "do work",
                "--output-format",
                "text",
                "--model",
                "gemini-pro",
                "--effort",
                "medium",
                "--mode",
                "auto",
                "--add-dir",
                str(self.root.resolve()),
            ],
        )

        claude_p = providers.build_headless_argv("claude", "fix bug", effort="medium")
        self.assertEqual(
            claude_p,
            ["claude", "-p", "fix bug", "--effort", "medium", "--permission-mode", "acceptEdits"],
        )

        agy_auto = providers.build_headless_argv("agy", "do work", auto_approve=True)
        self.assertIn("--dangerously-skip-permissions", agy_auto)
        agy_ro = providers.build_headless_argv("agy", "review", read_only=True, auto_approve=True)
        self.assertNotIn("--dangerously-skip-permissions", agy_ro)
        claude_ro = providers.build_headless_argv(
            "claude", "review", read_only=True, auto_approve=True
        )
        self.assertIn("--disallowedTools", claude_ro)
        self.assertIn("Bash(todo-flow *)", claude_ro)
        self.assertNotIn("--dangerously-skip-permissions", claude_ro)

        claude_i = providers.build_interactive_argv(
            "claude", "fix bug", model="opus", effort="high"
        )
        self.assertEqual(claude_i, ["claude", "--model", "opus", "--effort", "high", "fix bug"])

        codex_p = providers.build_headless_argv("codex", "fix bug", model="gpt-5", effort="high")
        self.assertEqual(
            codex_p,
            ["codex", "exec", "--model", "gpt-5", "-c", 'model_reasoning_effort="high"', "fix bug"],
        )

        self.assertEqual(providers.PROVIDERS["agy"].skill_dir, ".agents/skills")
        self.assertEqual(providers.PROVIDERS["claude"].skill_dir, ".claude/skills")
        self.assertEqual(providers.PROVIDERS["codex"].skill_dir, ".agents/skills")

    def test_orca_first_worktree_launch_and_verified_cleanup_with_agy(self):
        # Create a small isolated fake `orca` CLI script exercising real subprocess calls.
        orca_state = self.root / "orca-state.json"
        orca_state.write_text(json.dumps({"worktrees": {}, "terminals": []}), encoding="utf-8")
        fake_orca = self.root / "fake-orca"
        fake_orca.write_text(
            f"""#!{sys.executable}
import json, pathlib, subprocess, sys

state_file = pathlib.Path({str(orca_state)!r})
repo = pathlib.Path({str(self.repo)!r}).resolve()
data = json.loads(state_file.read_text())
args = sys.argv[1:]

def emit(result):
    print(json.dumps({{"ok": True, "result": result}}))

if args[:2] == ["worktree", "show"]:
    sel = args[args.index("--worktree") + 1]
    if sel == f"path:{{repo}}":
        emit({{"worktree": {{"id": f"repo-1::{{repo}}", "repoId": "repo-1", "path": str(repo)}}}})
    elif sel.startswith("id:") and sel[3:] in data["worktrees"]:
        emit({{"worktree": data["worktrees"][sel[3:]]}})
    else:
        sys.exit(1)
elif args[:2] == ["worktree", "create"]:
    name = args[args.index("--name") + 1]
    base = args[args.index("--base-branch") + 1]
    wt_path = (repo.parent / "orca-wts" / name).resolve()
    wt_path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "worktree", "add", "-b", f"orca/{{name}}", str(wt_path), base], cwd=repo, check=True, capture_output=True)
    wid = f"repo-1::{{wt_path}}"
    rec = {{"id": wid, "repoId": "repo-1", "path": str(wt_path), "branch": f"refs/heads/orca/{{name}}"}}
    data["worktrees"][wid] = rec
    state_file.write_text(json.dumps(data))
    emit({{"worktree": rec}})
elif args[:2] == ["terminal", "create"]:
    wid = args[args.index("--worktree") + 1].removeprefix("id:")
    cmd = args[args.index("--command") + 1]
    term = {{"handle": "term-agy-1", "worktreeId": wid, "command": cmd, "connected": False}}
    data["terminals"].append(term)
    state_file.write_text(json.dumps(data))
    emit({{"terminal": term}})
elif args[:2] == ["terminal", "list"]:
    wid = args[args.index("--worktree") + 1].removeprefix("id:")
    emit({{"terminals": [t for t in data["terminals"] if t["worktreeId"] == wid]}})
elif args[:2] == ["worktree", "rm"]:
    wid = args[args.index("--worktree") + 1].removeprefix("id:")
    rec = data["worktrees"].pop(wid)
    subprocess.run(["git", "worktree", "remove", rec["path"]], cwd=repo, check=True, capture_output=True)
    state_file.write_text(json.dumps(data))
    emit({{"removed": True}})
else:
    sys.exit(1)
""",
            encoding="utf-8",
        )
        fake_orca.chmod(fake_orca.stat().st_mode | stat.S_IXUSR)

        self.store.register(make_doc("agy-orca"))
        with (
            mock.patch.dict(os.environ, {"ORCA_CLI_COMMAND": str(fake_orca)}),
            mock.patch("todo_flow.providers.shutil.which", return_value="/usr/local/bin/agy"),
        ):
            res = driver.advance_track(self.store, "agy-orca", provider="agy", launcher="auto")
            self.assertEqual(res["interactiveSession"]["backend"], "orca")
            self.assertEqual(res["interactiveSession"]["provider"], "agy")
            self.assertEqual(res["interactiveSession"]["mode"], "interactive")
            self.assertIn("-i", res["interactiveSession"]["argv"])
            self.assertIn("--model", res["interactiveSession"]["argv"])

            # Verify cleanup checks both Git and Orca absence
            cleaned = worktrees.cleanup_worktree(self.store, "agy-orca")
            self.assertTrue(cleaned["cleaned"])
            self.assertEqual(cleaned["removedVia"], "orca")
            self.assertTrue(cleaned["verifiedGitAbsent"])
            self.assertTrue(cleaned["verifiedOrcaAbsent"])

    def test_parallel_driver_runs_direct_command_workers_to_review(self):
        # A tiny fake direct-execution coding agent that edits & commits in its own worktree.
        fake_worker = self.root / "fake_worker.py"
        fake_worker.write_text(
            """import pathlib, subprocess, sys
pathlib.Path("done.txt").write_text("implemented\\n", encoding="utf-8")
subprocess.run(["git", "add", "done.txt"], check=True)
subprocess.run(["git", "commit", "-m", "Implement track"], check=True, capture_output=True)
""",
            encoding="utf-8",
        )
        self.store.register(make_doc("par-1"))
        self.store.register(make_doc("par-2"))
        self.store.register(make_doc("par-3"))

        run = driver.run_tracks(
            self.store,
            ["par-1", "par-2", "par-3"],
            provider="command",
            launcher="git",
            endpoint="review",
            command_template=[sys.executable, str(fake_worker)],
        )
        self.assertEqual(run["tracks"], ["par-1", "par-2", "par-3"])
        self.assertIsNone(run["jobs"])
        self.assertEqual(run["maxWorkers"], 3)
        for tid in ("par-1", "par-2", "par-3"):
            nxt = state_machine.next_action(self.store, tid, endpoint="review")
            # Worker implemented + driver verified -> ready for fresh independent review!
            self.assertEqual(nxt["action"], "review")

        capped = driver.run_tracks(
            self.store,
            ["par-1", "par-2", "par-3"],
            provider="command",
            launcher="git",
            endpoint="review",
            jobs=1,
            dry_run=True,
        )
        self.assertEqual(capped["jobs"], 1)
        self.assertEqual(capped["maxWorkers"], 1)
        with self.assertRaises(ValueError):
            driver.run_tracks(self.store, ["par-1"], jobs=-1, dry_run=True)


if __name__ == "__main__":
    unittest.main()
