"""Bounded read-only projections matching the loopback dashboard UI contract."""

import hashlib
from pathlib import Path
import time

from . import evidence, picks, state_machine, triage
from .store import Store

PLANNING_TEXT_LIMIT = 300


def bounds(limit=25, offset=0) -> tuple[int, int]:
    limit, offset = int(limit), int(offset)
    if not 1 <= limit <= 100 or offset < 0:
        raise ValueError("limit must be 1..100; offset must be nonnegative")
    return limit, offset


def _planning_text(value) -> str | None:
    if not isinstance(value, str) or not value.strip():
        return None
    if len(value) <= PLANNING_TEXT_LIMIT:
        return value
    return value[: PLANNING_TEXT_LIMIT - 1] + "…"


def _planning_field(selection: dict, key: str) -> dict:
    if key not in selection:
        return {"status": "missing"}
    if selection[key] is None:
        return {"status": "default"}
    val = _planning_text(selection[key])
    return {"status": "authored", "value": val} if val else {"status": "missing"}


def _planning_summary(doc: dict) -> dict:
    effort = doc.get("effort")
    if isinstance(effort, str):
        effort_out = {"estimate": _planning_text(effort), "basis": None}
    elif isinstance(effort, dict):
        est = _planning_text(effort.get("estimate"))
        basis = _planning_text(effort.get("basis"))
        effort_out = {"estimate": est, "basis": basis} if (est or basis) else None
    else:
        effort_out = None

    plan = doc.get("workerPlan")
    if not isinstance(plan, dict):
        return {"effort": effort_out, "roles": None}
    roles_raw = plan.get("roles") if isinstance(plan.get("roles"), dict) else {}
    roles_out = {}
    for role in ("assess", "work", "review", "triage"):
        sel = roles_raw.get(role)
        if isinstance(sel, dict):
            roles_out[role] = {
                "provider": _planning_text(sel.get("provider")),
                "model": _planning_field(sel, "model"),
                "effort": _planning_field(sel, "effort"),
                "basis": _planning_text(sel.get("basis")),
            }
    return {"effort": effort_out, "roles": roles_out or None}


def _delivery_summary(store: Store, meta: dict) -> dict:
    tid = meta["id"]
    landing = store.read_track_artifact(tid, "landing.json")
    cleanup = store.read_track_artifact(tid, "cleanup.json")
    landed = bool(landing and landing.get("merged"))
    triaged = triage.is_triage_cleared(store, tid) if landed else False
    local_synced = bool((landing or {}).get("localSync", {}).get("synced"))
    cleaned = bool((cleanup or {}).get("cleaned"))
    blockers = (cleanup or {}).get("blockers") or []

    if meta["status"] == "done" and landed and triaged and cleaned:
        phase, reason, detail = "complete", None, None
    elif landed and not triaged:
        phase, reason, detail = "triage", "triage-pending", None
    elif landed and blockers:
        phase, reason, detail = "cleanup-deferred", "cleanup-deferred", "; ".join(blockers)
    elif landed and not local_synced:
        phase, reason, detail = "landed", "completion-pending", None
    elif landed and not cleaned:
        phase, reason, detail = "cleanup", "cleanup-pending", None
    elif landed:
        phase, reason, detail = "landed", "completion-pending", None
    elif meta["status"] == "done":
        phase, reason, detail = "pending", "landing-missing", None
    else:
        phase, reason, detail = "pending", None, None

    return {
        "phase": phase,
        "reason": reason,
        "detail": detail,
        "landed": landed,
        "triaged": triaged,
        "localSynced": local_synced,
        "cleaned": cleaned,
        "completed": meta["status"] == "done",
    }


def _area_label(area) -> str:
    if isinstance(area, list):
        parts = [str(x).strip() for x in area if str(x).strip()]
        return ", ".join(parts) if parts else "General"
    if isinstance(area, str) and area.strip():
        return area.strip()
    return "General"


def _paginate(items: list, limit: int, offset: int) -> dict:
    total = len(items)
    if total and offset >= total:
        offset = max(0, ((total - 1) // limit) * limit)
    sliced = items[offset : offset + limit]
    return {
        "items": sliced,
        "total": total,
        "limit": limit,
        "offset": offset,
        "hasMore": offset + len(sliced) < total,
    }


def _latest_worker_event(store: Store, track_id: str) -> dict | None:
    evs = store.events(track=track_id, limit=25)["items"]
    for ev in evs:
        if ev.get("type") in ("worker.finished", "worker.launched"):
            return ev
    return None


def _worker_display_from_event(ev: dict | None) -> dict:
    body = (ev or {}).get("body") or {}
    prov = body.get("provider")
    model = body.get("model")
    effort = body.get("effort")
    return {
        "provider": {"status": "selected", "value": prov} if prov else {"status": "missing"},
        "model": {
            "selected": {"status": "selected", "value": model}
            if model
            else {"status": "delegated" if prov else "missing"},
            "confirmed": {"status": "unconfirmed"},
        },
        "effort": {
            "selected": {"status": "selected", "value": effort}
            if effort
            else {"status": "delegated" if prov else "missing"},
            "confirmed": {"status": "unconfirmed"},
        },
    }


def _format_event_summary(ev_type: str, body: dict) -> str:
    if ev_type in ("worker.launched", "worker.finished"):
        parts = []
        if body.get("provider"):
            parts.append(str(body["provider"]))
        if body.get("backend"):
            parts.append(str(body["backend"]))
        if body.get("mode") and body.get("mode") != body.get("backend"):
            parts.append(str(body["mode"]))
        if "exitCode" in body and body["exitCode"] is not None:
            parts.append(f"exit {body['exitCode']}")
        if body.get("durationSeconds") is not None:
            parts.append(f"{body['durationSeconds']}s")
        return " · ".join(parts)
    if ev_type == "verification.finished":
        outcome = body.get("outcome") or ("passed" if body.get("ok") else "failed")
        head = str(body.get("head") or "")[:8]
        return f"{outcome} @ {head}" if head else str(outcome)
    if ev_type == "verification.omitted":
        return str(body.get("reason") or "omitted")
    if ev_type == "review.recorded":
        verdict = body.get("verdict", "")
        rnd = body.get("round")
        counts = body.get("counts") or {}
        parts = [str(verdict)]
        if rnd is not None:
            parts.append(f"r{rnd}")
        if counts:
            parts.append(f"P0:{counts.get('p0', 0)} P1:{counts.get('p1', 0)}")
        return " · ".join(p for p in parts if p)
    if ev_type == "track.landed":
        merged = str(body.get("merged") or "")[:8]
        return f"merged {merged}" if merged else "landed"
    if ev_type == "track.local_sync":
        if body.get("synced"):
            return "fast-forward synced"
        return str(body.get("blocker") or "sync pending")
    if ev_type == "worktree.prepared":
        parts = [str(body.get("backend") or ""), str(body.get("branch") or "")]
        return " · ".join(p for p in parts if p)
    if ev_type in ("worktree.cleaned", "worktree.cleanup_incomplete"):
        blockers = body.get("blockers") or []
        if blockers:
            return "; ".join(str(b) for b in blockers)
        return str(body.get("removedVia") or body.get("reason") or "cleaned")
    if ev_type == "decision.opened":
        return str(body.get("question") or "")
    if ev_type == "decision.answered":
        return str(body.get("answer") or body.get("text") or "")
    if ev_type in ("watch.created", "watch.disposed"):
        return str(body.get("observation") or body.get("evidence") or body.get("status") or "")
    if ev_type == "track.control":
        return f"{body.get('action', '')} → {body.get('control', '')}".strip(" →")
    if ev_type == "track.completed":
        merged = str(body.get("merged") or "")[:8]
        return f"done ({merged})" if merged else "done"
    if ev_type == "project.initialized":
        return f"base {body.get('base', '')}".strip()
    return str(
        body.get("summary") or body.get("reason") or body.get("action") or body.get("title") or ""
    )


def _safe_next_action(store: Store, meta: dict, *, demo: bool) -> dict | None:
    if demo or meta["status"] == "done":
        return None
    has_live_wt = bool(meta.get("worktree")) and Path(meta["worktree"]).is_dir()
    has_landing = bool(store.read_track_artifact(meta["id"], "landing.json"))
    if not has_live_wt and not has_landing and meta["control"] == "idle":
        return None
    try:
        nxt = state_machine.next_action(store, meta["id"])
        return {
            "action": nxt["action"],
            "reason": nxt["reason"],
            "reviewRound": nxt["reviewRound"],
            "maxReviewRounds": nxt["maxReviewRounds"],
            "commandHint": nxt.get("commandHint"),
        }
    except Exception:
        return None


class Dashboard:
    """Bounded query projection over V2 filesystem store; never mutates execution."""

    def __init__(self, store: Store):
        self.store = store

    def overview(self) -> dict:
        cfg = self.store.config()
        tracks = self.store.all_tracks()
        pick_data = picks.evaluate_picks(self.store)
        active_tracks = [t for t in tracks if t["status"] != "done"]
        completed = len(tracks) - len(active_tracks)
        paused = sum(1 for t in active_tracks if t["control"] == "paused")
        running = len(pick_data["inProgress"])
        ready = len(pick_data["ready"])
        blocked = len(pick_data["blocked"])
        open_decs = [
            d
            for d in self.store.decisions(status="open")
            if self.store.track_exists(d["track"])
            and self.store.track(d["track"])["control"] not in ("cancelled", "finished")
        ]
        open_watches = self.store.watches(status="open")
        return {
            "counts": {
                "total": len(tracks),
                "completed": completed,
                "active": len(active_tracks),
                "ready": ready,
                "blocked": blocked,
                "paused": paused,
                "running": running,
                "decisions": len(open_decs),
                "watch": len(open_watches),
            },
            "waves": pick_data["waves"],
            "suggestedCommand": pick_data["suggestedCommand"],
            "revision": self.store.event_revision(),
            "observedAt": time.time(),
            "project": {
                "github": cfg.get("github"),
                "base": cfg.get("base"),
                "endpoint": cfg.get("endpoint", "done"),
                "provider": cfg.get("provider", "auto"),
                "launcher": cfg.get("launcher", "auto"),
                "max_review_rounds": cfg.get("max_review_rounds", 3),
                "display_name": cfg.get("display_name"),
                "demo": cfg.get("demo", False),
                "language": cfg.get("language", "en"),
                "key": hashlib.sha256(str(self.store.path).encode("utf-8")).hexdigest()[:24],
            },
        }

    def tracks(
        self,
        view: str = "active",
        q: str = "",
        control: str = "all",
        sort: str = "updated",
        limit: int = 25,
        offset: int = 0,
        as_of: str | float | None = None,
    ) -> dict:
        limit, offset = bounds(limit, offset)
        if view not in ("active", "completed"):
            raise ValueError("view must be active or completed")
        if sort not in ("updated", "title", "oldest"):
            raise ValueError("Unknown sort")
        if q and len(q) > 200:
            raise ValueError("Search too long")

        anchor = float(as_of) if as_of else time.time()
        if not 0 < anchor < 1e12:
            raise ValueError("Invalid snapshot timestamp")

        cfg = self.store.config()
        demo = bool(cfg.get("demo", False))
        pick_data = picks.evaluate_picks(self.store)
        ready_ids = {item["id"] for item in pick_data["ready"]}
        blocked_by_id = {item["id"]: item for item in pick_data["blocked"]}
        in_progress_ids = {item["id"] for item in pick_data["inProgress"]}
        wave_by_id: dict[str, int] = {}
        for wave in pick_data["waves"]:
            for tid in wave["tracks"]:
                wave_by_id[tid] = wave["wave"]
        open_dec_tracks = {d["track"] for d in self.store.decisions(status="open")}

        rows = []
        needle = q.lower().strip()

        for meta in self.store.all_tracks():
            tid = meta["id"]
            if view == "completed" and meta["status"] != "done":
                continue
            if view == "active" and meta["status"] == "done":
                continue
            if view == "completed" and meta.get("updated", 0) > anchor:
                continue

            is_blocked = tid in blocked_by_id
            is_ready = tid in ready_ids
            is_running = tid in in_progress_ids

            if control == "ready" and not is_ready:
                continue
            elif control == "blocked" and not is_blocked:
                continue
            elif control == "running" and not is_running:
                continue
            elif control == "waiting" and tid not in open_dec_tracks:
                continue
            elif control not in ("all", "ready", "blocked", "running", "waiting"):
                if control not in ("active", "idle", "paused", "cancelled", "finished"):
                    raise ValueError("Unknown control filter")
                if meta["control"] != control:
                    continue

            doc = self.store.document(tid)
            area_str = _area_label(doc.get("area"))
            if needle:
                hay = " ".join([tid, doc.get("title", ""), doc.get("goal", ""), area_str]).lower()
                if needle not in hay:
                    continue

            blk = blocked_by_id.get(tid)
            selectable = (
                meta["status"] != "done"
                and meta["control"] not in ("active", "paused", "cancelled")
                and not is_blocked
                and tid not in open_dec_tracks
            )

            rows.append(
                {
                    "id": tid,
                    "revision": meta["revision"],
                    "status": meta["status"],
                    "control": meta["control"],
                    "issue": meta.get("issue"),
                    "pr": meta.get("pr"),
                    "branch": meta.get("branch"),
                    "updated": meta.get("updated", 0),
                    "title": doc.get("title"),
                    "goal": doc.get("goal"),
                    "trigger": doc.get("trigger"),
                    "track_group": doc.get("group"),
                    "priority": doc.get("priority", "Unspecified"),
                    "area": area_str,
                    "planning": _planning_summary(doc),
                    "delivery": _delivery_summary(self.store, meta),
                    "blocked": is_blocked,
                    "unmetDependencies": blk["unmetDependencies"] if blk else [],
                    "hasOpenDecision": tid in open_dec_tracks,
                    "wave": wave_by_id.get(tid),
                    "nextAction": _safe_next_action(self.store, meta, demo=demo),
                    "selectable": selectable,
                    "activity": [],
                }
            )

        if sort == "updated":
            rows.sort(key=lambda r: (-r["updated"], r["id"]))
        elif sort == "oldest":
            rows.sort(key=lambda r: (r["updated"], r["id"]))
        elif sort == "title":
            rows.sort(key=lambda r: ((r["title"] or "").lower(), r["id"]))

        result = _paginate(rows, limit, offset)
        result["asOf"] = anchor
        result["view"] = view
        return result

    def detail(self, track_id: str) -> dict:
        meta = self.store.track(track_id)
        doc = self.store.document(track_id)
        pres = self.store.read_track_artifact(
            track_id, f"revisions/{meta['revision']}/presentation.json"
        ) or {"format": "markdown", "assets": []}
        verification = self.store.read_track_artifact(track_id, "verification.json")
        latest_rev = evidence.latest_review(self.store, track_id)
        landing = self.store.read_track_artifact(track_id, "landing.json")
        cleanup = self.store.read_track_artifact(track_id, "cleanup.json")
        triage_raw = self.store.read_track_artifact(track_id, "triage.json")
        triage_view = None
        if triage_raw:
            items = [
                {
                    "observation": d.get("source", ""),
                    "action": d.get("action"),
                    "reason": d.get("reason", ""),
                    "evidence": d.get("evidence", ""),
                    "target": d.get("target"),
                }
                for d in triage_raw.get("dispositions", [])
            ]
            triage_view = {**triage_raw, "items": items}

        next_info = state_machine.next_action(self.store, track_id)
        doc_view = {**doc, "area": _area_label(doc.get("area"))}

        return {
            **meta,
            "workspace": meta.get("worktree"),
            "request": meta.get("lastRun"),
            "document": doc_view,
            "documentView": {
                "url": f"/documents/{track_id}/{meta['revision']}/index.html",
                "format": pres.get("format", "markdown"),
                "assets": len(pres.get("assets", [])),
            },
            "delivery": _delivery_summary(self.store, meta),
            "nextAction": next_info,
            "triage": triage_view,
            "verification": (
                {
                    k: verification[k]
                    for k in ("ok", "outcome", "head", "at", "omitted", "skipReason", "reused")
                    if k in verification
                }
                if verification
                else None
            ),
            "review": (
                {
                    k: latest_rev[k]
                    for k in (
                        "verdict",
                        "head",
                        "at",
                        "conditions",
                        "counts",
                        "round",
                        "reviewer",
                    )
                    if k in latest_rev
                }
                if latest_rev
                else None
            ),
            "landing": (
                {k: landing[k] for k in ("head", "merged", "at", "localSync") if k in landing}
                if landing
                else None
            ),
            "cleanup": (
                {
                    k: cleanup[k]
                    for k in (
                        "cleaned",
                        "removedVia",
                        "verifiedGitAbsent",
                        "verifiedOrcaAbsent",
                        "blockers",
                        "at",
                    )
                    if k in cleanup
                }
                if cleanup
                else None
            ),
        }

    def evidence(self, track_id: str, kind: str) -> dict:
        if kind not in ("verification", "review", "landing", "cleanup"):
            raise ValueError("Unknown evidence kind")
        self.store.track(track_id)
        if kind == "verification":
            value = self.store.read_track_artifact(track_id, "verification.json")
        elif kind == "review":
            value = evidence.latest_review(self.store, track_id)
        elif kind == "landing":
            value = self.store.read_track_artifact(track_id, "landing.json")
        else:
            value = self.store.read_track_artifact(track_id, "cleanup.json")
        return {"track": track_id, "kind": kind, "value": value}

    def activity(self, limit: int = 25, offset: int = 0) -> dict:
        limit, offset = bounds(limit, offset)
        now = time.time()
        open_decs: dict[str, int] = {}
        for dec in self.store.decisions(status="open"):
            open_decs[dec["track"]] = open_decs.get(dec["track"], 0) + 1

        rows = []
        for meta in self.store.all_tracks():
            if meta["status"] == "done" or meta["control"] in ("cancelled", "finished"):
                continue
            tid = meta["id"]
            decs = open_decs.get(tid, 0)
            in_flight = meta["control"] == "active" or meta["status"] in (
                "in-progress",
                "in-review",
                "tail",
            )
            if not in_flight and decs == 0:
                continue
            nxt = state_machine.next_action(self.store, tid)
            ver = self.store.read_track_artifact(tid, "verification.json") or {}
            ev = _latest_worker_event(self.store, tid)
            rows.append(
                {
                    "id": tid,
                    "title": meta["title"],
                    "control": meta["control"],
                    "taskCount": 1,
                    "running": 1 if in_flight and decs == 0 and meta["control"] != "paused" else 0,
                    "queued": 0,
                    "waiting": 1 if decs > 0 else 0,
                    "uncertain": 0,
                    "decisions": decs,
                    "verificationOk": ver.get("ok"),
                    "verificationOutcome": ver.get("outcome"),
                    "verificationAt": ver.get("at"),
                    "status": "waiting" if decs > 0 else "running",
                    "delivery": _delivery_summary(self.store, meta),
                    "current": {
                        "id": f"next-{tid}",
                        "track": tid,
                        "kind": "work"
                        if nxt["action"] in ("implement", "fix-loop")
                        else nxt["action"],
                        "action": nxt["action"],
                        "status": "waiting" if decs > 0 else "running",
                        "purpose": nxt["reason"],
                        "updated": meta.get("updated", now),
                        "lease": now + 60,
                        "worker": _worker_display_from_event(ev),
                    },
                }
            )
        result = _paginate(rows, limit, offset)
        result["taskTotal"] = len(rows)
        result["observedAt"] = now
        return result

    def activity_tasks(self, track: str, limit: int = 10, offset: int = 0) -> dict:
        limit, offset = bounds(limit, offset)
        now = time.time()
        nxt = state_machine.next_action(self.store, track)
        items = [
            {
                "id": f"next-{track}",
                "track": track,
                "kind": "work" if nxt["action"] in ("implement", "fix-loop") else nxt["action"],
                "action": nxt["action"],
                "status": "waiting" if nxt["action"] == "awaiting-decision" else "running",
                "purpose": nxt["reason"],
                "updated": now,
                "lease": now + 60,
            }
        ]
        return _paginate(items, limit, offset)

    def task(self, task_id: str) -> dict:
        if not task_id.startswith("next-"):
            raise ValueError("Unknown task")
        track_id = task_id.removeprefix("next-")
        meta = self.store.track(track_id)
        nxt = state_machine.next_action(self.store, track_id)
        ev = _latest_worker_event(self.store, track_id)
        body = (ev or {}).get("body") or {}
        now = time.time()
        launch = {"evidence": "missing"}
        if body.get("backend"):
            launch = {
                "evidence": "available",
                "summaries": {
                    "en": {
                        "requested": self.store.config().get("launcher", "auto"),
                        "backend": body.get("backend"),
                        "reason": body.get("fallbackReason") or "Direct worktree execution",
                        "status": body.get("mode", "ok"),
                    }
                },
            }
        return {
            "task": {
                "id": task_id,
                "track": track_id,
                "kind": "work" if nxt["action"] in ("implement", "fix-loop") else nxt["action"],
                "purpose": nxt["reason"],
                "status": "waiting" if nxt["action"] == "awaiting-decision" else "running",
                "owner": body.get("provider"),
                "generation": meta["revision"],
                "updated": meta.get("updated", now),
                "lease": now + 60,
            },
            "attempt": {"id": meta.get("lastRun") or "v2-direct"},
            "worker": _worker_display_from_event(ev),
            "result": {"summary": nxt["reason"]},
            "launch": launch,
        }

    def decisions(self, limit: int = 25, offset: int = 0, track: str | None = None) -> dict:
        limit, offset = bounds(limit, offset)
        items = []
        for dec in self.store.decisions(status="open", track=track):
            if not self.store.track_exists(dec["track"]):
                continue
            meta = self.store.track(dec["track"])
            if meta["control"] in ("cancelled", "finished"):
                continue
            items.append({**dec, "title": meta["title"]})
        return _paginate(items, limit, offset)

    def events(
        self, track: str | None = None, before: str | int | None = None, limit: int = 25
    ) -> dict:
        limit, _ = bounds(limit)
        before_seq = int(before) if before else None
        raw = self.store.events(track=track, before=before_seq, limit=limit)
        formatted = []
        for ev in raw["items"]:
            body = ev.get("body") or {}
            summary = _format_event_summary(ev["type"], body)
            formatted.append(
                {
                    "seq": ev["seq"],
                    "type": ev["type"],
                    "track": ev.get("track"),
                    "at": ev["at"],
                    "summary": summary[:350],
                }
            )
        return {"items": formatted, "next": raw["next"]}

    def watches(self, status: str = "open", limit: int = 25, offset: int = 0) -> dict:
        limit, offset = bounds(limit, offset)
        items = self.store.watches(status=status)
        wrapped = [
            {
                "id": w["id"],
                "track": w.get("track") or "",
                "status": w["status"],
                "created": w["created"],
                "body": w,
            }
            for w in items
        ]
        return _paginate(wrapped, limit, offset)
