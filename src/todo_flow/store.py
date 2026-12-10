"""Filesystem-authoritative V2 store with atomic writes and bounded queries."""

import base64
import contextlib
import hashlib
import json
import os
from pathlib import Path
import re
import threading
import time
import uuid

try:
    import fcntl
except ImportError:  # pragma: no cover - non-POSIX fallback
    fcntl = None

from . import documents
from .language import select_language
from .release import (
    CONFIG_FORMAT,
    STATE_FORMAT,
    VERSION,
    WORKER_PROTOCOL,
    check_catalog,
    check_config,
    validate_verify_commands,
)

TRACK_ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,79}$")
VALID_PRIORITIES = {"HIGH", "MEDIUM", "LOW", "Unspecified"}
VALID_STATUSES = {"planned", "in-progress", "in-review", "waiting-decision", "tail", "done"}
VALID_CONTROLS = {"idle", "active", "paused", "cancelled", "finished"}
VALID_WATCH_STATUSES = {"open", "resolved", "dismissed", "promoted"}


class Conflict(RuntimeError):
    """Raised on invalid state transitions or concurrency conflicts."""


def uid(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:12]}"


def encode(value) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True)


def fingerprint(value) -> str:
    return hashlib.sha256(encode(value).encode("utf-8")).hexdigest()


def write_json_atomic(path: Path, payload) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.parent / f".{path.name}.{os.getpid()}.{uuid.uuid4().hex[:8]}.tmp"
    data = (json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode(
        "utf-8"
    )
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, path)
    except BaseException:
        with contextlib.suppress(OSError):
            tmp.unlink()
        raise


def read_json(path: Path, default=None):
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


_THREAD_LOCKS_GUARD = threading.Lock()
_THREAD_LOCKS: dict[str, threading.RLock] = {}
_LOCAL_LOCK_DEPTH = threading.local()


def _thread_lock_for(key: str) -> threading.RLock:
    with _THREAD_LOCKS_GUARD:
        lock = _THREAD_LOCKS.get(key)
        if lock is None:
            lock = threading.RLock()
            _THREAD_LOCKS[key] = lock
        return lock


@contextlib.contextmanager
def file_lock(path: Path, *, nonblocking: bool = False):
    """Cross-process fcntl lock that is safely reentrant within the same thread."""
    resolved = str(path.resolve())
    tlock = _thread_lock_for(resolved)
    acquired_tlock = tlock.acquire(blocking=not nonblocking)
    if not acquired_tlock:
        raise Conflict(f"Resource is locked by another thread: {path.name}")
    depths: dict[str, int] = getattr(_LOCAL_LOCK_DEPTH, "counts", None)
    if depths is None:
        depths = {}
        _LOCAL_LOCK_DEPTH.counts = depths
    depth = depths.get(resolved, 0)
    if depth > 0:
        depths[resolved] = depth + 1
        try:
            yield None
        finally:
            depths[resolved] -= 1
            tlock.release()
        return

    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with open(path, "a+", encoding="utf-8") as handle:
            if fcntl is not None:
                flags = fcntl.LOCK_EX | (fcntl.LOCK_NB if nonblocking else 0)
                try:
                    fcntl.flock(handle.fileno(), flags)
                except BlockingIOError as error:
                    raise Conflict(f"Resource is locked by another process: {path.name}") from error
            depths[resolved] = 1
            try:
                yield handle
            finally:
                depths[resolved] = 0
                if fcntl is not None:
                    fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
    finally:
        tlock.release()


def validate_track_id(track_id: str) -> str:
    if not isinstance(track_id, str) or not TRACK_ID_RE.fullmatch(track_id):
        raise ValueError(
            "Track ID must be 1..80 lowercase alphanumeric characters or hyphens (starting with a-z0-9)"
        )
    return track_id


def validate_document(doc: dict) -> dict:
    if not isinstance(doc, dict):
        raise ValueError("Track document must be a JSON object")
    validate_track_id(doc.get("id", ""))
    for field in ("title", "goal", "scope", "evidence"):
        value = doc.get(field)
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"Track document requires nonempty string field: {field}")
    conditions = doc.get("conditions")
    if not isinstance(conditions, list) or not conditions:
        raise ValueError("Track document requires at least one condition")
    seen_ids: set[str] = set()
    for item in conditions:
        if not isinstance(item, dict):
            raise ValueError("Each condition must be an object")
        cid = item.get("id")
        if not isinstance(cid, str) or not cid.strip() or cid in seen_ids:
            raise ValueError(f"Duplicate or invalid condition ID: {cid!r}")
        seen_ids.add(cid)
        for key in ("text", "method"):
            if not isinstance(item.get(key), str) or not item[key].strip():
                raise ValueError(f"Condition {cid} requires nonempty {key}")
    if "language" in doc:
        select_language(doc["language"])
    priority = doc.get("priority", "Unspecified")
    if priority not in VALID_PRIORITIES:
        raise ValueError(f"Invalid priority: {priority!r}")
    for list_field in ("area", "dependencies"):
        if list_field in doc:
            val = doc[list_field]
            if not isinstance(val, list) or any(
                not isinstance(x, str) or not x.strip() for x in val
            ):
                raise ValueError(f"{list_field} must be a list of nonempty strings")
    documents.validate_presentation(doc)
    return doc


class Store:
    """Filesystem-authoritative TODO Flow V2 state directory."""

    def __init__(self, state: Path | str):
        self.path = Path(state).resolve()

    @property
    def catalog_path(self) -> Path:
        return self.path / ".catalog.json"

    @property
    def config_path(self) -> Path:
        return self.path / "config.json"

    @property
    def events_path(self) -> Path:
        return self.path / "events.jsonl"

    def lock(self, name: str = "store", *, nonblocking: bool = False):
        return file_lock(self.path / "locks" / f"{name}.lock", nonblocking=nonblocking)

    def ensure_compatible(self) -> None:
        if self.catalog_path.exists():
            check_catalog(read_json(self.catalog_path))
        if self.config_path.exists():
            check_config(read_json(self.config_path))

    def is_initialized(self) -> bool:
        return self.catalog_path.exists() and self.config_path.exists()

    def init(
        self,
        repo: Path | str,
        *,
        base: str = "main",
        language: str = "en",
        provider: str = "auto",
        launcher: str = "auto",
        verify: list[list[str]] | list[str] | None = None,
        github: str | None = None,
        endpoint: str = "done",
        max_review_rounds: int = 3,
        display_name: str | None = None,
        demo: bool = False,
    ) -> dict:
        if self.catalog_path.exists():
            check_catalog(read_json(self.catalog_path))
        if endpoint not in ("review", "land", "done"):
            raise ValueError("endpoint must be review, land, or done")
        if provider not in ("auto", "claude", "codex", "agy", "command"):
            raise ValueError("provider must be auto, claude, codex, agy, or command")
        if launcher not in ("auto", "orca", "git", "headless"):
            raise ValueError("launcher must be auto, orca, git, or headless")
        language = select_language(language)
        verify_cmds = validate_verify_commands(verify)
        repo_path = str(Path(repo).resolve())
        self.path.mkdir(parents=True, exist_ok=True)
        for sub in ("tracks", "decisions", "watches", "runs", "logs", "locks"):
            (self.path / sub).mkdir(parents=True, exist_ok=True)
        with self.lock("store"):
            catalog = {
                "format": STATE_FORMAT,
                "min_engine_version": "2.0.0",
                "engine_version": VERSION,
            }
            config = {
                "schema_version": CONFIG_FORMAT,
                "worker_protocol": WORKER_PROTOCOL,
                "min_engine_version": "2.0.0",
                "repo": repo_path,
                "base": base,
                "language": language,
                "provider": provider,
                "launcher": launcher,
                "verify": verify_cmds,
                "github": github,
                "endpoint": endpoint,
                "max_review_rounds": max_review_rounds,
                "display_name": display_name or Path(repo_path).name,
                "demo": bool(demo),
            }
            check_config(config)
            write_json_atomic(self.catalog_path, catalog)
            write_json_atomic(self.config_path, config)
            self.record_event("project.initialized", None, {"repo": repo_path, "base": base})
        return config

    def config(self) -> dict:
        self.ensure_compatible()
        cfg = read_json(self.config_path)
        if not cfg:
            raise Conflict(f"TODO Flow state not initialized at {self.path}; run `todo-flow init`")
        return cfg

    def update_config(self, **updates) -> dict:
        with self.lock("store"):
            cfg = self.config()
            cfg.update(updates)
            check_config(cfg)
            write_json_atomic(self.config_path, cfg)
            return cfg

    # ---- Track persistence ----

    def track_dir(self, track_id: str) -> Path:
        validate_track_id(track_id)
        return self.path / "tracks" / track_id

    def track_exists(self, track_id: str) -> bool:
        return (self.track_dir(track_id) / "meta.json").is_file()

    def register(self, doc: dict, *, update: bool = False) -> dict:
        self.ensure_compatible()
        cfg = self.config()
        if "language" not in doc:
            doc = {**doc, "language": cfg.get("language", "en")}
        validate_document(doc)
        track_id = doc["id"]
        tdir = self.track_dir(track_id)
        now = time.time()

        with self.lock("store"):
            existing = read_json(tdir / "meta.json")
            if existing and not update:
                raise Conflict(f"Track '{track_id}' already exists; pass --update to revise it")
            revision = (existing["revision"] + 1) if existing else 1

            # Persist full revisioned source + assets
            rev_dir = tdir / "revisions" / str(revision)
            rev_dir.mkdir(parents=True, exist_ok=True)
            presentation = doc.get("presentation")
            plain_doc = {k: v for k, v in doc.items() if k != "presentation"}
            write_json_atomic(rev_dir / "document.json", plain_doc)

            if presentation:
                fmt = presentation["format"]
                ext = "html" if fmt == "html" else "md"
                (rev_dir / f"source.{ext}").write_text(presentation["source"], encoding="utf-8")
                assets_manifest = []
                for asset in presentation.get("assets", []):
                    name = documents.asset_name(asset["path"])
                    dest = rev_dir / "assets" / name
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    dest.write_bytes(base64.b64decode(asset["data"], validate=True))
                    assets_manifest.append(name)
                write_json_atomic(
                    rev_dir / "presentation.json", {"format": fmt, "assets": assets_manifest}
                )
            else:
                (rev_dir / "source.md").write_text(documents.render(plain_doc), encoding="utf-8")
                write_json_atomic(
                    rev_dir / "presentation.json", {"format": "markdown", "assets": []}
                )

            write_json_atomic(tdir / "document.json", plain_doc)

            if existing:
                meta = {
                    **existing,
                    "revision": revision,
                    "title": plain_doc["title"],
                    "priority": plain_doc.get("priority", "Unspecified"),
                    "group": plain_doc.get("group"),
                    "area": plain_doc.get("area", []),
                    "dependencies": plain_doc.get("dependencies", []),
                    "worktreeGroup": plain_doc.get("worktreeGroup"),
                    "updated": now,
                }
                if existing["status"] == "done":
                    meta["status"] = "planned"
                    meta["control"] = "idle"
            else:
                meta = {
                    "id": track_id,
                    "title": plain_doc["title"],
                    "revision": revision,
                    "status": "planned",
                    "control": "idle",
                    "priority": plain_doc.get("priority", "Unspecified"),
                    "group": plain_doc.get("group"),
                    "area": plain_doc.get("area", []),
                    "dependencies": plain_doc.get("dependencies", []),
                    "worktreeGroup": plain_doc.get("worktreeGroup"),
                    "branch": None,
                    "worktree": None,
                    "worktreeBackend": None,
                    "orcaWorktreeId": None,
                    "head": None,
                    "pr": None,
                    "prUrl": None,
                    "issue": None,
                    "lastRun": None,
                    "created": now,
                    "updated": now,
                }
            write_json_atomic(tdir / "meta.json", meta)
            self.record_event(
                "track.revised" if existing else "track.registered",
                track_id,
                {"revision": revision, "title": plain_doc["title"]},
            )
        return meta

    def track(self, track_id: str) -> dict:
        self.ensure_compatible()
        meta = read_json(self.track_dir(track_id) / "meta.json")
        if meta is None:
            raise KeyError(f"Unknown track: {track_id}")
        return meta

    def document(
        self, track_id: str, revision: int | None = None, *, include_presentation: bool = False
    ) -> dict:
        meta = self.track(track_id)
        rev = revision if revision is not None else meta["revision"]
        rev_dir = self.track_dir(track_id) / "revisions" / str(rev)
        doc = read_json(rev_dir / "document.json")
        if doc is None:
            if revision is None:
                doc = read_json(self.track_dir(track_id) / "document.json")
            if doc is None:
                raise KeyError(f"Unknown document revision {rev} for track {track_id}")
        if not include_presentation:
            return doc
        pres = read_json(rev_dir / "presentation.json")
        if pres:
            fmt = pres["format"]
            ext = "html" if fmt == "html" else "md"
            src_path = rev_dir / f"source.{ext}"
            assets = []
            for name in pres.get("assets", []):
                asset_path = rev_dir / "assets" / name
                if asset_path.is_file():
                    assets.append(
                        {
                            "path": name,
                            "data": base64.b64encode(asset_path.read_bytes()).decode("ascii"),
                        }
                    )
            if src_path.is_file():
                doc = {
                    **doc,
                    "presentation": {
                        "format": fmt,
                        "source": src_path.read_text(encoding="utf-8"),
                        "assets": assets,
                    },
                }
        return doc

    def document_asset(self, track_id: str, revision: int, asset_path_str: str) -> bytes | None:
        name = documents.asset_name(asset_path_str)
        target = self.track_dir(track_id) / "revisions" / str(revision) / "assets" / name
        if target.is_file():
            return target.read_bytes()
        return None

    def all_tracks(self) -> list[dict]:
        self.ensure_compatible()
        tracks_root = self.path / "tracks"
        if not tracks_root.is_dir():
            return []
        rows = []
        for entry in sorted(tracks_root.iterdir()):
            meta = read_json(entry / "meta.json")
            if meta:
                rows.append(meta)
        return rows

    def update_track(self, track_id: str, **updates) -> dict:
        with self.lock(f"track-{track_id}"):
            meta = self.track(track_id)
            if "status" in updates and updates["status"] not in VALID_STATUSES:
                raise ValueError(f"Invalid track status: {updates['status']!r}")
            if "control" in updates and updates["control"] not in VALID_CONTROLS:
                raise ValueError(f"Invalid track control: {updates['control']!r}")
            meta.update(updates)
            meta["updated"] = time.time()
            write_json_atomic(self.track_dir(track_id) / "meta.json", meta)
            return meta

    def control(self, track_id: str, action: str) -> dict:
        if action not in ("pause", "resume", "cancel"):
            raise ValueError("action must be pause, resume, or cancel")
        with self.lock(f"track-{track_id}"):
            meta = self.track(track_id)
            if meta["status"] == "done":
                raise Conflict(f"Track '{track_id}' is already done")
            if action == "pause":
                meta["control"] = "paused"
            elif action == "resume":
                if meta["control"] not in ("paused", "idle"):
                    raise Conflict(
                        f"Track '{track_id}' cannot be resumed from control={meta['control']}"
                    )
                meta["control"] = "active"
            elif action == "cancel":
                meta["control"] = "cancelled"
            meta["updated"] = time.time()
            write_json_atomic(self.track_dir(track_id) / "meta.json", meta)
            self.record_event(
                "track.control", track_id, {"action": action, "control": meta["control"]}
            )
            return meta

    # ---- Evidence artifacts per track ----

    def read_track_artifact(self, track_id: str, filename: str, default=None):
        return read_json(self.track_dir(track_id) / filename, default=default)

    def write_track_artifact(self, track_id: str, filename: str, payload) -> Path:
        target = self.track_dir(track_id) / filename
        write_json_atomic(target, payload)
        return target

    # ---- Decisions ----

    def open_decision(
        self,
        track_id: str,
        question: str,
        *,
        options: list[str] | None = None,
        kind: str = "general",
    ) -> dict:
        self.track(track_id)
        if not isinstance(question, str) or not question.strip():
            raise ValueError("Decision question must be nonempty")
        now = time.time()
        record = {
            "id": uid("dec"),
            "track": track_id,
            "kind": kind,
            "status": "open",
            "question": question.strip(),
            "options": list(options or []),
            "answer": None,
            "created": now,
            "answered": None,
        }
        with self.lock("store"):
            write_json_atomic(self.path / "decisions" / f"{record['id']}.json", record)
            self.update_track(track_id, status="waiting-decision")
            self.record_event(
                "decision.opened", track_id, {"id": record["id"], "question": record["question"]}
            )
        return record

    def answer_decision(self, decision_id: str, answer: str) -> dict:
        if not isinstance(answer, str) or not answer.strip():
            raise ValueError("Answer text must be nonempty")
        path = self.path / "decisions" / f"{decision_id}.json"
        with self.lock("store"):
            record = read_json(path)
            if record is None:
                raise KeyError(f"Unknown decision: {decision_id}")
            if record["status"] != "open":
                raise Conflict(f"Decision '{decision_id}' is already {record['status']}")
            record["status"] = "answered"
            record["answer"] = answer.strip()
            record["answered"] = time.time()
            write_json_atomic(path, record)
            # If no other open decisions remain on this track, leave waiting-decision cleanly
            track_id = record["track"]
            if self.track_exists(track_id):
                meta = self.track(track_id)
                still_open = [d for d in self.decisions(status="open", track=track_id)]
                if meta["status"] == "waiting-decision" and not still_open:
                    self.update_track(
                        track_id, status="in-progress" if meta["branch"] else "planned"
                    )
            self.record_event(
                "decision.answered",
                track_id,
                {"id": decision_id, "summary": answer.strip()[:200]},
            )
        return record

    def decisions(self, *, status: str | None = None, track: str | None = None) -> list[dict]:
        self.ensure_compatible()
        folder = self.path / "decisions"
        if not folder.is_dir():
            return []
        items = []
        for path in sorted(folder.glob("*.json")):
            row = read_json(path)
            if not row:
                continue
            if status and status != "all" and row.get("status") != status:
                continue
            if track and row.get("track") != track:
                continue
            items.append(row)
        items.sort(key=lambda r: (r.get("created", 0), r.get("id", "")))
        return items

    # ---- Watches ----

    def add_watch(
        self,
        observation: str,
        reason: str,
        trigger: str,
        next_action: str,
        *,
        track: str | None = None,
        area: list[str] | None = None,
    ) -> dict:
        for label, value in (
            ("observation", observation),
            ("reason", reason),
            ("trigger", trigger),
            ("next_action", next_action),
        ):
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"Watch requires nonempty {label}")
        now = time.time()
        record = {
            "id": uid("watch"),
            "track": track,
            "area": list(area or []),
            "status": "open",
            "observation": observation.strip(),
            "reason": reason.strip(),
            "trigger": trigger.strip(),
            "next_action": next_action.strip(),
            "disposition": None,
            "created": now,
            "updated": now,
        }
        with self.lock("store"):
            write_json_atomic(self.path / "watches" / f"{record['id']}.json", record)
            self.record_event(
                "watch.created", track, {"id": record["id"], "observation": record["observation"]}
            )
        return record

    def dispose_watch(
        self, watch_id: str, status: str, evidence: str, *, target: str | None = None
    ) -> dict:
        if status not in ("resolved", "dismissed", "promoted"):
            raise ValueError("Watch disposition status must be resolved, dismissed, or promoted")
        if not isinstance(evidence, str) or not evidence.strip():
            raise ValueError("Watch disposition requires concrete evidence")
        if status == "promoted" and (not isinstance(target, str) or not target.strip()):
            raise ValueError("Promoted watch requires target track ID")
        path = self.path / "watches" / f"{watch_id}.json"
        with self.lock("store"):
            record = read_json(path)
            if record is None:
                raise KeyError(f"Unknown watch: {watch_id}")
            record["status"] = status
            record["disposition"] = {
                "status": status,
                "evidence": evidence.strip(),
                "target": target,
                "at": time.time(),
            }
            record["updated"] = time.time()
            write_json_atomic(path, record)
            self.record_event(
                "watch.disposed",
                record.get("track"),
                {"id": watch_id, "status": status, "target": target},
            )
        return record

    def watches(self, *, status: str | None = "open") -> list[dict]:
        self.ensure_compatible()
        folder = self.path / "watches"
        if not folder.is_dir():
            return []
        if status and status != "all" and status not in VALID_WATCH_STATUSES:
            raise ValueError(f"Invalid watch status filter: {status!r}")
        items = []
        for path in sorted(folder.glob("*.json")):
            row = read_json(path)
            if not row:
                continue
            if status and status != "all" and row.get("status") != status:
                continue
            items.append(row)
        items.sort(key=lambda r: (-r.get("created", 0), r.get("id", "")))
        return items

    # ---- Runs ----

    def save_run(self, run: dict) -> dict:
        with self.lock("store"):
            write_json_atomic(self.path / "runs" / f"{run['id']}.json", run)
        return run

    def load_run(self, run_id: str) -> dict:
        row = read_json(self.path / "runs" / f"{run_id}.json")
        if row is None:
            raise KeyError(f"Unknown run: {run_id}")
        return row

    def list_runs(self, *, limit: int = 20) -> list[dict]:
        folder = self.path / "runs"
        if not folder.is_dir():
            return []
        items = [read_json(p) for p in folder.glob("*.json")]
        items = [row for row in items if row]
        items.sort(key=lambda r: r.get("started", 0), reverse=True)
        return items[:limit]

    # ---- Compact append-only event log ----

    def record_event(self, event_type: str, track: str | None, body: dict) -> dict:
        self.events_path.parent.mkdir(parents=True, exist_ok=True)
        with self.lock("events"):
            seq = 1
            if self.events_path.exists():
                lines = self.events_path.read_text(encoding="utf-8").splitlines()
                if lines:
                    try:
                        seq = json.loads(lines[-1]).get("seq", len(lines)) + 1
                    except ValueError:
                        seq = len(lines) + 1
            event = {
                "seq": seq,
                "type": event_type,
                "track": track,
                "at": time.time(),
                "body": body,
            }
            with open(self.events_path, "a", encoding="utf-8") as handle:
                handle.write(encode(event) + "\n")
        return event

    def events(
        self, *, track: str | None = None, before: int | None = None, limit: int = 25
    ) -> dict:
        if not self.events_path.exists():
            return {"items": [], "next": None}
        rows = []
        for line in reversed(self.events_path.read_text(encoding="utf-8").splitlines()):
            if not line.strip():
                continue
            try:
                ev = json.loads(line)
            except ValueError:
                continue
            if track and ev.get("track") != track:
                continue
            if before is not None and ev.get("seq", 0) >= before:
                continue
            rows.append(ev)
            if len(rows) > limit:
                break
        has_more = len(rows) > limit
        page = rows[:limit]
        return {"items": page, "next": page[-1]["seq"] if has_more and page else None}

    def event_revision(self) -> int:
        if not self.events_path.exists():
            return 0
        lines = self.events_path.read_text(encoding="utf-8").splitlines()
        if not lines:
            return 0
        try:
            return int(json.loads(lines[-1]).get("seq", len(lines)))
        except ValueError:
            return len(lines)

    # ---- Compact status summary (no multi-MB dumps!) ----

    def status_summary(self, track_id: str | None = None) -> dict:
        cfg = self.config()
        if track_id:
            meta = self.track(track_id)
            return {
                "track": meta,
                "verification": self.read_track_artifact(track_id, "verification.json"),
                "reviews": self.read_track_artifact(track_id, "reviews.json", default=[]),
                "landing": self.read_track_artifact(track_id, "landing.json"),
                "triage": self.read_track_artifact(track_id, "triage.json"),
                "cleanup": self.read_track_artifact(track_id, "cleanup.json"),
                "openDecisions": self.decisions(status="open", track=track_id),
            }
        tracks = self.all_tracks()
        counts = {
            "total": len(tracks),
            "planned": sum(1 for t in tracks if t["status"] == "planned"),
            "inProgress": sum(
                1 for t in tracks if t["status"] in ("in-progress", "in-review", "tail")
            ),
            "waitingDecision": sum(1 for t in tracks if t["status"] == "waiting-decision"),
            "done": sum(1 for t in tracks if t["status"] == "done"),
            "openDecisions": len(self.decisions(status="open")),
            "openWatches": len(self.watches(status="open")),
        }
        return {
            "project": {
                "repo": cfg["repo"],
                "base": cfg["base"],
                "language": cfg["language"],
                "provider": cfg["provider"],
                "launcher": cfg["launcher"],
                "endpoint": cfg["endpoint"],
            },
            "counts": counts,
            "tracks": [
                {
                    "id": t["id"],
                    "title": t["title"],
                    "status": t["status"],
                    "control": t["control"],
                    "priority": t["priority"],
                    "revision": t["revision"],
                    "branch": t["branch"],
                    "worktree": t["worktree"],
                    "head": t["head"],
                    "pr": t["pr"],
                }
                for t in tracks
            ],
            "runs": self.list_runs(limit=5),
        }
