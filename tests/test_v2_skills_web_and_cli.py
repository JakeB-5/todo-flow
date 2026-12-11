"""Tests for V2 skill installation (claude/codex/agy), loopback dashboard HTTP, CLI, and upgrades."""

import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
import threading
import time
import unittest
from unittest import mock
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from todo_flow import cli, skills_mgr, upgrade, web
from todo_flow.store import Conflict, Store


def sample_doc(tid="web-1"):
    return {
        "id": tid,
        "title": f"Title {tid}",
        "goal": "Render in dashboard",
        "scope": "Test scope",
        "evidence": "Observed",
        "priority": "HIGH",
        "area": ["ui"],
        "conditions": [{"id": "c1", "text": "Visible", "method": "HTTP GET"}],
    }


class TestV2SkillsWebAndCli(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.repo = self.root / "repo"
        self.repo.mkdir()
        subprocess.run(
            ["git", "init", "-b", "main"], cwd=self.repo, check=True, capture_output=True
        )
        subprocess.run(["git", "config", "user.name", "T"], cwd=self.repo, check=True)
        subprocess.run(
            ["git", "config", "user.email", "t@example.invalid"], cwd=self.repo, check=True
        )
        subprocess.run(
            ["git", "commit", "--allow-empty", "-m", "Init"],
            cwd=self.repo,
            check=True,
            capture_output=True,
        )
        self.state = self.root / "todo"
        self.store = Store(self.state)
        self.store.init(self.repo, language="ko", provider="agy", launcher="git")

    def tearDown(self):
        self.tmp.cleanup()

    def test_install_skills_for_agy_claude_codex_alias_and_update_rollback(self):
        # agy and codex resolve to .agents/skills; claude resolves to .claude/skills
        self.assertEqual(
            skills_mgr.target_dirs_for_agent(self.repo, "agy", None),
            [(self.repo / ".agents/skills").resolve()],
        )
        self.assertEqual(
            skills_mgr.target_dirs_for_agent(self.repo, "claude", None),
            [(self.repo / ".claude/skills").resolve()],
        )

        # Pre-existing unmanaged skill refuses overwrite unless --alias is supplied
        target = self.repo / ".agents/skills"
        (target / "todo").mkdir(parents=True)
        (target / "todo/SKILL.md").write_text("custom local todo skill\n", encoding="utf-8")

        with self.assertRaises(Conflict):
            skills_mgr.install_skills(target=target, state=self.state, language="ko")

        installed = skills_mgr.install_skills(
            target=target, state=self.state, language="ko", aliases=["todo=tf-todo"]
        )
        self.assertTrue((target / "tf-todo/SKILL.md").is_file())
        self.assertIn("name: tf-todo", (target / "tf-todo/SKILL.md").read_text(encoding="utf-8"))
        self.assertEqual(
            (target / "todo/SKILL.md").read_text(encoding="utf-8"), "custom local todo skill\n"
        )
        self.assertTrue(any(row["name"] == "tf-todo" for row in installed["installed"]))

        # Local edit blocks update-skills before mutating any file
        proj_before = (target / "tf-todo/project.json").read_bytes()
        (target / "trackrun/SKILL.md").write_text("local tweak\n", encoding="utf-8")
        with self.assertRaises(Conflict):
            skills_mgr.update_skills(target=target)
        self.assertEqual((target / "tf-todo/project.json").read_bytes(), proj_before)

    def test_loopback_dashboard_endpoints_csrf_and_no_authoring(self):
        self.store.register(sample_doc("dash-1"))
        blocked_doc = {**sample_doc("dash-2"), "dependencies": ["dash-1"]}
        self.store.register(blocked_doc)
        dec = self.store.open_decision(
            "dash-1", "Approve layout?", options=["Use grid", "Keep list"]
        )
        self.store.add_watch("Obs", "Reason", "Trigger", "Next", area=["ui"])

        # Capture the chosen ephemeral port from web.serve stdout
        port_holder = {}
        orig_print = print

        def capture_print(*args, **kwargs):
            text = " ".join(map(str, args))
            if text.startswith("Dashboard: http://127.0.0.1:"):
                port_holder["port"] = int(text.rsplit(":", 1)[1])
            else:
                orig_print(*args, **kwargs)

        with (
            mock.patch.dict(os.environ, {"TODO_FLOW_HOME": str(self.root / "home")}),
            mock.patch("builtins.print", side_effect=capture_print),
        ):
            thread = threading.Thread(
                target=web.serve, args=(self.store,), kwargs={"port": 0}, daemon=True
            )
            thread.start()
            deadline = time.time() + 5
            while "port" not in port_holder and time.time() < deadline:
                time.sleep(0.05)
            port = port_holder["port"]
            base = f"http://127.0.0.1:{port}"

            overview = json.loads(urlopen(f"{base}/api/overview").read())
            self.assertEqual(overview["counts"]["active"], 2)
            self.assertEqual(overview["counts"]["blocked"], 1)
            self.assertEqual(overview["counts"]["decisions"], 1)
            self.assertEqual(overview["counts"]["watch"], 1)
            self.assertEqual(overview["project"]["provider"], "agy")
            self.assertEqual(overview["project"]["launcher"], "git")
            token = overview["token"]

            picks_resp = json.loads(urlopen(f"{base}/api/picks").read())
            self.assertEqual([b["id"] for b in picks_resp["blocked"]], ["dash-2"])

            tracks = json.loads(urlopen(f"{base}/api/tracks").read())
            by_id = {row["id"]: row for row in tracks["items"]}
            self.assertEqual(by_id["dash-1"]["delivery"]["phase"], "pending")
            self.assertEqual(by_id["dash-1"]["area"], "ui")
            self.assertFalse(by_id["dash-1"]["selectable"])  # open decision blocks selection
            self.assertTrue(by_id["dash-2"]["blocked"])
            self.assertEqual(by_id["dash-2"]["unmetDependencies"], ["dash-1"])
            self.assertFalse(by_id["dash-2"]["selectable"])

            blocked_only = json.loads(urlopen(f"{base}/api/tracks?control=blocked").read())
            self.assertEqual([r["id"] for r in blocked_only["items"]], ["dash-2"])

            detail = json.loads(urlopen(f"{base}/api/tracks/dash-1").read())
            self.assertEqual(detail["documentView"]["url"], "/documents/dash-1/1/index.html")
            doc_html = urlopen(f"{base}{detail['documentView']['url']}").read().decode("utf-8")
            self.assertIn("Title dash-1", doc_html)
            cleanup_ev = json.loads(urlopen(f"{base}/api/tracks/dash-1/evidence/cleanup").read())
            self.assertEqual(cleanup_ev["kind"], "cleanup")

            task_detail = json.loads(urlopen(f"{base}/api/tasks/next-dash-1").read())
            self.assertEqual(task_detail["task"]["track"], "dash-1")

            # POST without token is forbidden
            req_no_tok = Request(
                f"{base}/api/control",
                data=json.dumps({"track": "dash-1", "action": "pause"}).encode(),
                headers={"Content-Type": "application/json"},
            )
            with self.assertRaises(HTTPError) as ctx:
                urlopen(req_no_tok)
            self.assertEqual(ctx.exception.code, 403)

            # POST answer with token succeeds
            req_ans = Request(
                f"{base}/api/answer",
                data=json.dumps({"decision": dec["id"], "answer": "Approved"}).encode(),
                headers={"Content-Type": "application/json", "X-Todo-Flow": token},
            )
            ans_resp = json.loads(urlopen(req_ans).read())
            self.assertEqual(ans_resp["answered"], dec["id"])

            after_overview = json.loads(urlopen(f"{base}/api/overview").read())
            self.assertEqual(after_overview["counts"]["ready"], 1)
            self.assertEqual(after_overview["waves"][0]["tracks"], ["dash-1"])
            after_tracks = json.loads(urlopen(f"{base}/api/tracks").read())
            after_by_id = {row["id"]: row for row in after_tracks["items"]}
            self.assertTrue(after_by_id["dash-1"]["selectable"])
            self.assertEqual(after_by_id["dash-1"]["wave"], 1)

            # Authoring endpoints do not exist
            req_bad = Request(
                f"{base}/api/register",
                data=b"{}",
                headers={"Content-Type": "application/json", "X-Todo-Flow": token},
            )
            with self.assertRaises(HTTPError) as ctx2:
                urlopen(req_bad)
            self.assertEqual(ctx2.exception.code, 404)

    def test_cli_doctor_picks_and_upgrade_lease_guard(self):
        buf = io.StringIO()
        with mock.patch("sys.stdout", buf):
            rc = cli.main(["--state", str(self.state), "doctor"])
        self.assertEqual(rc, 0)
        doc_out = json.loads(buf.getvalue())
        self.assertIn("agy", doc_out["providers"])
        self.assertIn("claude", doc_out["providers"])
        self.assertIn("codex", doc_out["providers"])

        with mock.patch.dict(os.environ, {"TODO_FLOW_HOME": str(self.root / "lease-home")}):
            with upgrade.runtime_lease("serve"):
                with self.assertRaises(RuntimeError) as ctx:
                    upgrade.upgrade_engine(wheel=self.root / "missing.whl")
                self.assertIn("active runtime", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
