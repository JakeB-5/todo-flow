"""Atomic post-landing triage: findings and watches cannot silently escape scope."""

import time

from .evidence import latest_review
from .store import Conflict, Store, uid, validate_document

VALID_ACTIONS = {"repair", "existing", "new-track", "watch", "resolved", "dismissed"}
VALID_SCOPES = {"in-scope", "out-of-scope", "uncertain"}


def pending_sources(store: Store, track_id: str) -> list[dict]:
    """Return findings from the latest review plus open watches overlapping this track."""
    meta = store.track(track_id)
    track_areas = set(meta.get("area") or [])
    sources: list[dict] = []

    review = latest_review(store, track_id)
    if review:
        for finding in review.get("findings", []):
            sources.append(
                {
                    "source": finding["id"],
                    "kind": "finding",
                    "observation": finding["observation"],
                    "evidence": finding["evidence"],
                    "severity": finding.get("severity", "p2"),
                    "scope": finding.get("scope", "uncertain"),
                }
            )

    for watch in store.watches(status="open"):
        watch_areas = set(watch.get("area") or [])
        if watch.get("track") == track_id or (track_areas and (track_areas & watch_areas)):
            sources.append(
                {
                    "source": watch["id"],
                    "kind": "watch",
                    "observation": watch["observation"],
                    "evidence": watch["reason"],
                    "trigger": watch["trigger"],
                    "scope": "uncertain",
                }
            )
    return sources


def apply_triage(store: Store, track_id: str, payload: dict) -> dict:
    """Validate and atomically commit post-landing triage dispositions."""
    if not isinstance(payload, dict):
        raise ValueError("Triage payload must be a JSON object")
    landing = store.read_track_artifact(track_id, "landing.json")
    if not landing or not landing.get("merged"):
        raise Conflict(f"Track '{track_id}' has no confirmed landing receipt yet")

    summary = payload.get("summary")
    if not isinstance(summary, str) or not summary.strip():
        raise ValueError("Triage requires nonempty summary")

    dispositions = payload.get("dispositions", [])
    if not isinstance(dispositions, list):
        raise ValueError("dispositions must be a list")

    expected = {row["source"]: row for row in pending_sources(store, track_id)}
    seen: set[str] = set()
    validated: list[dict] = []
    new_tracks_to_register: list[dict] = []
    watches_to_add: list[dict] = []
    watch_updates: list[tuple[str, str, str, str | None]] = []
    has_repair = False

    # Phase 1: Validate the entire batch BEFORE writing any mutation (atomic guarantee).
    for item in dispositions:
        if not isinstance(item, dict):
            raise ValueError("Each disposition must be an object")
        source_id = item.get("source")
        if not isinstance(source_id, str) or not source_id.strip():
            raise ValueError("Each disposition requires a nonempty 'source'")
        if source_id in seen:
            raise ValueError(f"Duplicate disposition for source: {source_id}")
        seen.add(source_id)

        action = item.get("action")
        scope = item.get("scope")
        reason = item.get("reason")
        evidence = item.get("evidence")
        if action not in VALID_ACTIONS:
            raise ValueError(f"Invalid triage action for {source_id}: {action!r}")
        if scope not in VALID_SCOPES:
            raise ValueError(f"Invalid triage scope for {source_id}: {scope!r}")
        if not isinstance(reason, str) or not reason.strip():
            raise ValueError(f"Disposition for {source_id} requires nonempty reason")
        if not isinstance(evidence, str) or not evidence.strip():
            raise ValueError(f"Disposition for {source_id} requires nonempty evidence")

        # Core invariant: in-scope obligations CANNOT escape to follow-up tracks or watches.
        if scope == "in-scope" and action in ("new-track", "watch"):
            raise Conflict(
                f"In-scope obligation '{source_id}' cannot escape via '{action}'; "
                "use 'repair' or 'resolved' with concrete evidence."
            )

        target = item.get("target")
        if action == "repair":
            has_repair = True
        elif action == "existing":
            if not isinstance(target, str) or not store.track_exists(target):
                raise Conflict(
                    f"Disposition 'existing' requires existing target track ID: {target!r}"
                )
        elif action == "new-track":
            reg = item.get("registration")
            if not isinstance(reg, dict):
                raise ValueError(
                    f"Disposition 'new-track' for {source_id} requires 'registration' doc"
                )
            validate_document(reg)
            if store.track_exists(reg["id"]):
                raise Conflict(
                    f"Follow-up track '{reg['id']}' already exists; use action='existing'"
                )
            new_tracks_to_register.append(reg)
            target = reg["id"]
        elif action == "watch":
            trigger = item.get("trigger")
            next_act = item.get("next_action")
            obs = item.get("observation") or expected.get(source_id, {}).get("observation", "")
            if not all(isinstance(v, str) and v.strip() for v in (obs, trigger, next_act)):
                raise ValueError(
                    f"Disposition 'watch' for {source_id} requires observation, trigger, and next_action"
                )
            watches_to_add.append(
                {
                    "observation": obs.strip(),
                    "reason": reason.strip(),
                    "trigger": trigger.strip(),
                    "next_action": next_act.strip(),
                    "area": store.track(track_id).get("area", []),
                }
            )

        # If source was an existing open watch, plan its update too.
        if source_id in expected and expected[source_id]["kind"] == "watch":
            if action in ("resolved", "dismissed"):
                watch_updates.append((source_id, action, evidence.strip(), None))
            elif action in ("existing", "new-track", "repair"):
                watch_updates.append((source_id, "promoted", evidence.strip(), target or track_id))

        validated.append(
            {
                "source": source_id,
                "action": action,
                "scope": scope,
                "reason": reason.strip(),
                "evidence": evidence.strip(),
                "target": target,
            }
        )

    missing = sorted(set(expected) - seen)
    if missing:
        raise Conflict(
            f"Triage batch is incomplete; missing dispositions for: {', '.join(missing)}"
        )

    # Phase 2: Commit validated batch atomically under store lock.
    created_tracks = []
    created_watches = []
    with store.lock("store"):
        for reg in new_tracks_to_register:
            meta = store.register(reg)
            created_tracks.append(meta["id"])
        for watch_spec in watches_to_add:
            row = store.add_watch(track=track_id, **watch_spec)
            created_watches.append(row["id"])
        for watch_id, status, ev, tgt in watch_updates:
            store.dispose_watch(watch_id, status, ev, target=tgt)

        review = latest_review(store, track_id)
        receipt = {
            "id": uid("triage"),
            "track": track_id,
            "landingMerged": landing["merged"],
            "reviewRound": review["round"] if review else 0,
            "cleared": not has_repair,
            "needsRepair": has_repair,
            "summary": summary.strip(),
            "dispositions": validated,
            "createdTracks": created_tracks,
            "createdWatches": created_watches,
            "at": time.time(),
        }
        store.write_track_artifact(track_id, "triage.json", receipt)
        if has_repair:
            store.update_track(track_id, status="in-progress")
        store.record_event(
            "triage.recorded",
            track_id,
            {
                "id": receipt["id"],
                "cleared": receipt["cleared"],
                "createdTracks": created_tracks,
                "createdWatches": created_watches,
                "summary": receipt["summary"][:200],
            },
        )
    return receipt


def is_triage_cleared(store: Store, track_id: str) -> bool:
    landing = store.read_track_artifact(track_id, "landing.json")
    if not landing or not landing.get("merged"):
        return False
    receipt = store.read_track_artifact(track_id, "triage.json")
    if not receipt or receipt.get("cleared") is not True:
        return False
    if receipt.get("landingMerged") != landing["merged"]:
        return False
    review = latest_review(store, track_id)
    if review and receipt.get("reviewRound") != review["round"]:
        return False
    # If any new findings appeared that aren't in the triage receipt, clearance is invalid.
    disposed = {d["source"] for d in receipt.get("dispositions", [])}
    current_findings = {
        s["source"] for s in pending_sources(store, track_id) if s["kind"] == "finding"
    }
    return current_findings.issubset(disposed)
