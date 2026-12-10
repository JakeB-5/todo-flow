"""Explicitly labeled, local-only synthetic dashboard dataset for V2."""

import argparse
from pathlib import Path
import time

from todo_flow.language import select_language
from todo_flow.store import Store

SAMPLES = [
    (
        "font-selection",
        "Make font selection predictable",
        "Apply font changes consistently to selected text.",
        ["workspace"],
        "HIGH",
    ),
    (
        "export-guide",
        "Explain export failures",
        "Explain why an export failed and what to do next.",
        ["workspace"],
        "MEDIUM",
    ),
    (
        "draft-restore",
        "Restore drafts reliably",
        "Preserve editing state and selection after restoring a document.",
        ["storage"],
        "HIGH",
    ),
    (
        "paint-order",
        "Preserve paint order",
        "Keep the original stacking order in exported results.",
        ["rendering"],
        "HIGH",
    ),
    (
        "draft-policy",
        "Choose draft retention scope",
        "Choose between device-local storage and account sharing.",
        ["storage"],
        "MEDIUM",
    ),
    (
        "asset-search",
        "Clarify asset search results",
        "Show active search filters and the selected asset clearly.",
        ["assets"],
        "LOW",
    ),
]


def seed(store: Store, *, active: int = 12, completed: int = 40) -> None:
    now = time.time()
    for i in range(active + completed):
        slug, title, goal, area, priority = SAMPLES[i % len(SAMPLES)]
        done = i >= active
        tid = f"{slug}-{i:03d}"
        doc = {
            "id": tid,
            "title": title if i < len(SAMPLES) else f"{title} #{i + 1}",
            "goal": goal,
            "scope": "Synthetic local dashboard fixture. Does not represent real project work.",
            "evidence": "Synthetic demo dataset.",
            "priority": priority,
            "area": area,
            "group": "demo",
            "conditions": [
                {
                    "id": "behavior",
                    "text": "The requested behavior is observable.",
                    "method": "Verify scenario against actual output.",
                }
            ],
            "workerPlan": {
                "version": 1,
                "roles": {
                    "work": {"provider": "agy", "model": None, "effort": "medium"},
                    "review": {"provider": "claude", "model": None, "effort": "high"},
                },
            },
        }
        store.register(doc)
        if done:
            store.update_track(
                tid, status="done", control="finished", updated=now - (i - active) * 3600
            )
        elif i % 3 == 1:
            store.update_track(tid, status="in-progress", control="active")
        elif i % 3 == 2:
            store.open_decision(tid, "Approve default retention window (7 days vs 30 days)?")
    store.add_watch(
        observation="Export queue latency spikes on large fixtures",
        reason="Unconfirmed outside synthetic stress test",
        trigger="Latency exceeds 2s on a real export fixture",
        next_action="Profile serializer and register a focused track",
        area=["rendering"],
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state", required=True)
    parser.add_argument("--language", default="en")
    parser.add_argument("--active", type=int, default=12)
    parser.add_argument("--completed", type=int, default=40)
    args = parser.parse_args()
    root = Path(args.state).resolve()
    if root.exists():
        parser.error("Use a new directory; existing files are preserved")
    store = Store(root)
    store.init(
        root,
        language=select_language(args.language),
        display_name="Sample Workspace (Synthetic Data)",
        demo=True,
    )
    seed(store, active=args.active, completed=args.completed)
    print(f"Seeded synthetic V2 dashboard fixture at {root}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
