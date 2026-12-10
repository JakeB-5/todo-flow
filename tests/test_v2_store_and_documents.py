"""Tests for TODO Flow V2 store, compatibility guards, and rich track documents."""

import json
from pathlib import Path
import tempfile
import unittest

from todo_flow import documents
from todo_flow.release import CompatibilityError, project_compatibility
from todo_flow.store import Conflict, Store


def sample_doc(track_id="alpha-feature", **overrides):
    base = {
        "id": track_id,
        "title": f"Track {track_id}",
        "goal": "Deliver the requested observable behavior",
        "scope": "Only files directly needed for this track",
        "evidence": "Observed in tests",
        "priority": "HIGH",
        "group": "core",
        "area": ["cli"],
        "conditions": [
            {
                "id": "cond-1",
                "text": "Behavior works on concrete input",
                "method": "Run focused unittest",
            }
        ],
    }
    base.update(overrides)
    return base


class TestV2StoreAndDocuments(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.repo = self.root / "repo"
        self.repo.mkdir()
        self.state = self.root / "todo"

    def tearDown(self):
        self.tmp.cleanup()

    def test_init_and_v1_compatibility_refusal(self):
        v1_state = self.root / "v1-todo"
        v1_state.mkdir()
        (v1_state / ".catalog.json").write_text(json.dumps({"format": 1}), encoding="utf-8")

        compat = project_compatibility(v1_state)
        self.assertFalse(compat["compatible"])
        self.assertIn("v1 state", compat["issues"][0])
        with self.assertRaises(CompatibilityError):
            Store(v1_state).config()

        store = Store(self.state)
        cfg = store.init(
            self.repo,
            base="main",
            language="ko",
            provider="agy",
            launcher="auto",
            verify=[["python3", "-m", "unittest"]],
        )
        self.assertEqual(cfg["language"], "ko")
        self.assertEqual(cfg["provider"], "agy")
        self.assertTrue(project_compatibility(self.state)["compatible"])

    def test_register_html_document_with_assets_and_revisions(self):
        store = Store(self.state)
        store.init(self.repo)

        contract = sample_doc("rich-ui", language="ko")
        html_file = self.root / "track.html"
        html_file.write_text(
            "<!doctype html><html><head>"
            f'<script type="application/json" id="todo-flow-track">{json.dumps(contract)}</script>'
            '</head><body><h1>Visual Spec</h1><img src="assets/diagram.svg"></body></html>',
            encoding="utf-8",
        )
        assets_dir = self.root / "assets"
        assets_dir.mkdir()
        (assets_dir / "diagram.svg").write_text("<svg><circle r='5'/></svg>", encoding="utf-8")

        loaded = documents.load(html_file, assets=assets_dir)
        meta1 = store.register(loaded)
        self.assertEqual(meta1["revision"], 1)
        self.assertEqual(meta1["status"], "planned")

        # Duplicate register without --update fails cleanly
        with self.assertRaises(Conflict):
            store.register(loaded, update=False)

        # Asset bytes and HTML source are preserved per revision
        self.assertEqual(
            store.document_asset("rich-ui", 1, "diagram.svg"), b"<svg><circle r='5'/></svg>"
        )
        full_doc = store.document("rich-ui", 1, include_presentation=True)
        self.assertIn('<img src="assets/diagram.svg">', documents.render_html(full_doc))

        # Revision 2 updates metadata while keeping revision 1 intact
        contract2 = sample_doc("rich-ui", title="Revised Rich UI", language="ko")
        meta2 = store.register(contract2, update=True)
        self.assertEqual(meta2["revision"], 2)
        self.assertEqual(store.document("rich-ui", 1)["title"], "Track rich-ui")
        self.assertEqual(store.document("rich-ui", 2)["title"], "Revised Rich UI")

    def test_decisions_watches_controls_and_compact_status(self):
        store = Store(self.state)
        store.init(self.repo)
        store.register(sample_doc("t-1"))

        dec = store.open_decision("t-1", "Pick merge strategy?", options=["merge", "squash"])
        self.assertEqual(store.track("t-1")["status"], "waiting-decision")

        ans = store.answer_decision(dec["id"], "Use merge")
        self.assertEqual(ans["status"], "answered")
        self.assertEqual(store.track("t-1")["status"], "planned")

        w = store.add_watch(
            "Flaky check under load",
            "Not reproduced locally",
            "Fails twice in CI",
            "Open a focused track",
            track="t-1",
            area=["cli"],
        )
        self.assertEqual(len(store.watches(status="open")), 1)
        disposed = store.dispose_watch(w["id"], "resolved", "Fixed in commit abc123")
        self.assertEqual(disposed["status"], "resolved")
        self.assertEqual(len(store.watches(status="open")), 0)

        store.control("t-1", "pause")
        self.assertEqual(store.track("t-1")["control"], "paused")
        store.control("t-1", "resume")
        self.assertEqual(store.track("t-1")["control"], "active")
        store.control("t-1", "cancel")
        self.assertEqual(store.track("t-1")["control"], "cancelled")

        summary = store.status_summary()
        self.assertEqual(summary["counts"]["total"], 1)
        self.assertEqual(len(summary["tracks"]), 1)


if __name__ == "__main__":
    unittest.main()
