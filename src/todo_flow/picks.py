"""Read-only track readiness classification and disjoint parallel wave planning."""

from .store import Store

PRIORITY_RANK = {"HIGH": 0, "MEDIUM": 1, "LOW": 2, "Unspecified": 3}


def evaluate_picks(store: Store, *, group: str | None = None) -> dict:
    """Classify non-done tracks into ready, needsDecision, blocked, inProgress, and waves."""
    tracks = store.all_tracks()
    status_by_id = {t["id"]: t["status"] for t in tracks}
    open_decisions_by_track: dict[str, list[dict]] = {}
    for dec in store.decisions(status="open"):
        open_decisions_by_track.setdefault(dec["track"], []).append(dec)

    ready: list[dict] = []
    needs_decision: list[dict] = []
    blocked: list[dict] = []
    in_progress: list[dict] = []

    for meta in tracks:
        if meta["status"] == "done" or meta["control"] == "cancelled":
            continue
        if group and meta.get("group") != group:
            continue

        tid = meta["id"]
        doc = store.document(tid)
        entry = {
            "id": tid,
            "title": meta["title"],
            "status": meta["status"],
            "control": meta["control"],
            "priority": meta.get("priority", "Unspecified"),
            "group": meta.get("group"),
            "area": list(meta.get("area") or []),
            "worktreeGroup": meta.get("worktreeGroup"),
            "effort": doc.get("effort"),
            "trigger": doc.get("trigger"),
            "dependencies": list(meta.get("dependencies") or []),
            "branch": meta.get("branch"),
            "pr": meta.get("pr"),
        }

        if meta["control"] == "active" or (
            meta["status"] in ("in-progress", "in-review") and meta["control"] != "paused"
        ):
            in_progress.append(entry)
            continue

        unmet_deps = [dep for dep in entry["dependencies"] if status_by_id.get(dep) != "done"]
        open_decs = open_decisions_by_track.get(tid, [])

        if unmet_deps:
            blocked.append(
                {
                    **entry,
                    "reason": f"Unmet dependencies: {', '.join(unmet_deps)}",
                    "unmetDependencies": unmet_deps,
                }
            )
        elif open_decs:
            needs_decision.append(
                {
                    **entry,
                    "decisions": [
                        {"id": d["id"], "question": d["question"], "options": d.get("options", [])}
                        for d in open_decs
                    ],
                }
            )
        else:
            ready.append(entry)

    ready.sort(key=lambda item: (PRIORITY_RANK.get(item["priority"], 3), item["id"]))
    needs_decision.sort(key=lambda item: (PRIORITY_RANK.get(item["priority"], 3), item["id"]))
    blocked.sort(key=lambda item: (PRIORITY_RANK.get(item["priority"], 3), item["id"]))
    in_progress.sort(key=lambda item: item["id"])

    # Greedy parallel wave planning: hard exclusion only on shared named worktreeGroup;
    # overlapping area tags are kept parallel with explicit merge-order warnings.
    remaining = list(ready)
    waves: list[dict] = []
    while remaining:
        wave_items: list[dict] = []
        used_groups: set[str] = set()
        next_remaining: list[dict] = []
        for item in remaining:
            wg = item.get("worktreeGroup")
            if wg and wg in used_groups:
                next_remaining.append(item)
                continue
            if wg:
                used_groups.add(wg)
            wave_items.append(item)
        # Detect soft area overlaps inside the wave
        overlaps: list[dict] = []
        for i, first in enumerate(wave_items):
            a1 = set(first.get("area") or [])
            if not a1:
                continue
            for second in wave_items[i + 1 :]:
                shared = sorted(a1 & set(second.get("area") or []))
                if shared:
                    overlaps.append({"tracks": [first["id"], second["id"]], "sharedArea": shared})
        waves.append(
            {
                "wave": len(waves) + 1,
                "tracks": [item["id"] for item in wave_items],
                "areaOverlaps": overlaps,
            }
        )
        remaining = next_remaining

    suggested = f"trackrun {' '.join(waves[0]['tracks'])}" if waves and waves[0]["tracks"] else None
    return {
        "ready": ready,
        "needsDecision": needs_decision,
        "blocked": blocked,
        "inProgress": in_progress,
        "waves": waves,
        "suggestedCommand": suggested,
    }
