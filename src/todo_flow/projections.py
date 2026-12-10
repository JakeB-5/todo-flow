"""Bounded read-only projections for the loopback dashboard UI."""

import hashlib
import json
import time

from . import evidence, state_machine, triage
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
                "provider": {"status": "authored", "value": _planning_text(sel.get("provider"))}
                if sel.get("provider")
                else {"status": "default"},
                "model": {"status": "authored", "value": _planning_text(sel.get("model"))}
                if sel.get("model")
                else {"status": "default"},
                "effort": {"status": "authored", "value": _planning_text(sel.get("effort"))}
                if sel.get("effort")
                else {"status": "default"},
            }
    return {"effort": effort_out, "roles": roles_out or None}


def _delivery_summary(store: Store, meta: dict) -> dict:
    tid = meta["id"]
    landing = store.read_track_artifact(tid, "landing.json")
    cleanup = store.read_track_artifact(tid, "cleanup.json")
    triaged = triage.is_triage_cleared(store, tid) if landing else False
    local_synced = bool((landing or {}).get("localSync", {}).get("synced"))
    cleaned = bool((cleanup or {}).get("cleaned"))
    return {
        "landed": bool(landing and landing.get("merged")),
        "triaged": triaged,
        "localSynced": local_synced,
        "cleaned": cleaned,
        "completed": meta["status"] == "done",
    }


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


class Dashboard:
    """Bounded query projection over V2 filesystem store; never mutates execution."""

    def __init__(self, store: Store):
        self.store = store

    def overview(self) -> dict:
        cfg = self.store.config()
        tracks = self.store.all_tracks()
        active_tracks = [t for t in tracks if t["status"] != "done"]
        completed = len(tracks) - len(active_tracks)
        ready = sum(
            1 for t in active_tracks if t["control"] not in ("active", "paused", "cancelled")
        )
        paused = sum(1 for t in active_tracks if t["control"] == "paused")
        running = sum(1 for t in active_tracks if t["control"] == "active")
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
                "paused": paused,
                "running": running,
                "decisions": len(open_decs),
                "watch": len(open_watches),
            },
            "revision": self.store.event_revision(),
            "observedAt": time.time(),
            "project": {
                "github": cfg.get("github"),
                "base": cfg.get("base"),
                "endpoint": cfg.get("endpoint"),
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

        open_dec_tracks = {d["track"] for d in self.store.decisions(status="open")}
        rows = []
        needle = q.lower().strip()

        for meta in self.store.all_tracks():
            if view == "completed" and meta["status"] != "done":
                continue
            if view == "active" and meta["status"] == "done":
                continue
            if view == "completed" and meta.get("updated", 0) > anchor:
                continue

            if control == "ready" and meta["control"] in ("active", "paused"):
                continue
            elif control == "running" and meta["control"] != "active":
                continue
            elif control == "waiting" and meta["id"] not in open_dec_tracks:
                continue
            elif control not in ("all", "ready", "running", "waiting"):
                if control not in ("active", "idle", "paused", "cancelled", "finished"):
                    raise ValueError("Unknown control filter")
                if meta["control"] != control:
                    continue

            doc = self.store.document(meta["id"])
            area = doc.get("area") or []
            if needle:
                hay = " ".join(
                    [meta["id"], doc.get("title", ""), doc.get("goal", ""), " ".join(area)]
                ).lower()
                if needle not in hay:
                    continue

            rows.append(
                {
                    "id": meta["id"],
                    "revision": meta["revision"],
                    "status": meta["status"],
                    "control": meta["control"],
                    "issue": meta.get("issue"),
                    "pr": meta.get("pr"),
                    "updated": meta.get("updated", 0),
                    "title": doc.get("title"),
                    "goal": doc.get("goal"),
                    "trigger": doc.get("trigger"),
                    "track_group": doc.get("group"),
                    "priority": doc.get("priority", "Unspecified"),
                    "area": json.dumps(area, ensure_ascii=False),
                    "planning": _planning_summary(doc),
                    "delivery": _delivery_summary(self.store, meta),
                    "selectable": meta["status"] != "done"
                    and meta["control"] not in ("active", "paused"),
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
        triage_rec = self.store.read_track_artifact(track_id, "triage.json")
        next_info = state_machine.next_action(self.store, track_id)

        return {
            **meta,
            "document": doc,
            "documentView": {
                "url": f"/documents/{track_id}/{meta['revision']}/index.html",
                "format": pres.get("format", "markdown"),
                "assets": len(pres.get("assets", [])),
            },
            "delivery": _delivery_summary(self.store, meta),
            "nextAction": next_info,
            "triage": triage_rec,
            "verification": (
                {k: verification[k] for k in ("ok", "outcome", "head", "at") if k in verification}
                if verification
                else None
            ),
            "review": (
                {
                    k: latest_rev[k]
                    for k in ("verdict", "head", "at", "conditions", "counts", "round")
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
        }

    def evidence(self, track_id: str, kind: str) -> dict:
        if kind not in ("verification", "review", "landing"):
            raise ValueError("Unknown evidence kind")
        self.store.track(track_id)
        if kind == "verification":
            value = self.store.read_track_artifact(track_id, "verification.json")
        elif kind == "review":
            value = evidence.latest_review(self.store, track_id)
        else:
            value = self.store.read_track_artifact(track_id, "landing.json")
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
            decs = open_decs.get(meta["id"], 0)
            if meta["control"] != "active" and decs == 0:
                continue
            nxt = state_machine.next_action(self.store, meta["id"])
            ver = self.store.read_track_artifact(meta["id"], "verification.json") or {}
            rows.append(
                {
                    "id": meta["id"],
                    "title": meta["title"],
                    "control": meta["control"],
                    "taskCount": 1,
                    "running": 1 if meta["control"] == "active" and decs == 0 else 0,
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
                        "id": f"next-{meta['id']}",
                        "track": meta["id"],
                        "kind": nxt["action"],
                        "status": "waiting" if decs > 0 else "running",
                        "purpose": nxt["reason"],
                        "updated": meta.get("updated", now),
                    },
                }
            )
        result = _paginate(rows, limit, offset)
        result["taskTotal"] = len(rows)
        result["observedAt"] = now
        return result

    def activity_tasks(self, track: str, limit: int = 10, offset: int = 0) -> dict:
        limit, offset = bounds(limit, offset)
        nxt = state_machine.next_action(self.store, track)
        items = [
            {
                "id": f"next-{track}",
                "track": track,
                "kind": nxt["action"],
                "status": "waiting" if nxt["action"] == "awaiting-decision" else "running",
                "purpose": nxt["reason"],
                "updated": time.time(),
            }
        ]
        return _paginate(items, limit, offset)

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
            summary = (
                body.get("summary")
                or body.get("reason")
                or body.get("action")
                or body.get("title")
                or ""
            )
            formatted.append(
                {
                    "seq": ev["seq"],
                    "type": ev["type"],
                    "track": ev.get("track"),
                    "at": ev["at"],
                    "summary": str(summary)[:350],
                }
            )
        return {"items": formatted, "next": raw["next"]}

    def watches(self, status: str = "open", limit: int = 25, offset: int = 0) -> dict:
        limit, offset = bounds(limit, offset)
        items = self.store.watches(status=status)
        wrapped = [
            {
                "id": w["id"],
                "track": w.get("track"),
                "status": w["status"],
                "created": w["created"],
                "body": w,
            }
            for w in items
        ]
        return _paginate(wrapped, limit, offset)
