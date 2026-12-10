"""Exact-HEAD verification receipts and independent review verdict recording."""

from pathlib import Path
import subprocess
import time

from . import git_ops
from .release import validate_verify_commands
from .store import Conflict, Store, fingerprint, uid


def verification_identity(tree_sha: str, commands: list[list[str]]) -> str:
    return fingerprint({"tree": tree_sha, "commands": commands})


def _resolve_workspace(store: Store, track_id: str, cwd: Path | str | None = None) -> Path:
    meta = store.track(track_id)
    if cwd is not None:
        return Path(cwd).resolve()
    if meta.get("worktree") and Path(meta["worktree"]).is_dir():
        return Path(meta["worktree"]).resolve()
    raise Conflict(
        f"Track '{track_id}' has no live worktree; run `todo-flow prepare {track_id}` first"
    )


def run_verification(
    store: Store,
    track_id: str,
    *,
    commands: list[list[str]] | list[str] | None = None,
    skip_reason: str | None = None,
    force: bool = False,
    cwd: Path | str | None = None,
) -> dict:
    """Run necessity-assessed exact-HEAD verification or record an honest omission."""
    cfg = store.config()
    workspace = _resolve_workspace(store, track_id, cwd)
    head = git_ops.head_sha(workspace)
    tree = git_ops.tree_sha(workspace)
    clean = git_ops.is_clean(workspace)

    if skip_reason is not None:
        if commands:
            raise ValueError("Cannot combine --cmd with --skip-reason")
        if not skip_reason.strip():
            raise ValueError("--skip-reason must be nonempty")
        receipt = {
            "id": uid("verify"),
            "track": track_id,
            "head": head,
            "tree": tree,
            "clean": clean,
            "commands": [],
            "identity": verification_identity(tree, []),
            "outcome": "omitted",
            "ok": None,
            "reused": False,
            "skipReason": skip_reason.strip(),
            "results": [],
            "log": None,
            "at": time.time(),
        }
        store.write_track_artifact(track_id, "verification.json", receipt)
        store.update_track(track_id, head=head)
        store.record_event(
            "verification.omitted",
            track_id,
            {"head": head, "reason": receipt["skipReason"]},
        )
        return receipt

    argv_list = (
        validate_verify_commands(commands)
        if commands is not None
        else validate_verify_commands(cfg.get("verify", []))
    )
    if not argv_list:
        raise Conflict(
            "No verification commands configured or supplied. Pass --cmd '[...]' for necessary "
            "checks or --skip-reason '...' if no executable check is needed."
        )

    ident = verification_identity(tree, argv_list)
    existing = store.read_track_artifact(track_id, "verification.json")
    if (
        not force
        and clean
        and existing
        and existing.get("ok") is True
        and existing.get("clean") is True
        and existing.get("identity") == ident
    ):
        reused = {**existing, "head": head, "reused": True}
        store.write_track_artifact(track_id, "verification.json", reused)
        store.update_track(track_id, head=head)
        return reused

    verify_id = uid("verify")
    log_dir = store.path / "logs" / track_id
    log_dir.mkdir(parents=True, exist_ok=True)
    log_path = log_dir / f"{verify_id}.log"

    results = []
    all_ok = True
    started_all = time.time()
    with open(log_path, "w", encoding="utf-8") as log_handle:
        for argv in argv_list:
            started = time.time()
            log_handle.write(f"$ {' '.join(argv)}\n")
            log_handle.flush()
            proc = subprocess.run(
                argv,
                cwd=str(workspace),
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
            )
            elapsed = round(time.time() - started, 3)
            log_handle.write(proc.stdout or "")
            log_handle.write(f"\n[exit={proc.returncode} duration={elapsed}s]\n\n")
            log_handle.flush()
            ok = proc.returncode == 0
            results.append(
                {
                    "argv": argv,
                    "exitCode": proc.returncode,
                    "ok": ok,
                    "durationSeconds": elapsed,
                }
            )
            if not ok:
                all_ok = False
                break

    # Re-check HEAD/cleanliness after running commands to preserve exact-HEAD truth.
    after_head = git_ops.head_sha(workspace)
    after_tree = git_ops.tree_sha(workspace)
    after_clean = git_ops.is_clean(workspace)
    mutated = (after_head != head) or (after_tree != tree) or (clean and not after_clean)
    if mutated:
        all_ok = False

    receipt = {
        "id": verify_id,
        "track": track_id,
        "head": head,
        "tree": tree,
        "clean": clean and after_clean and not mutated,
        "mutatedDuringVerification": mutated,
        "commands": argv_list,
        "identity": ident,
        "outcome": "passed" if (all_ok and clean and after_clean) else "failed",
        "ok": bool(all_ok and clean and after_clean),
        "reused": False,
        "durationSeconds": round(time.time() - started_all, 3),
        "results": results,
        "log": str(log_path),
        "at": time.time(),
    }
    store.write_track_artifact(track_id, "verification.json", receipt)
    store.update_track(track_id, head=after_head)
    store.record_event(
        "verification.finished",
        track_id,
        {"id": verify_id, "head": head, "ok": receipt["ok"], "outcome": receipt["outcome"]},
    )
    return receipt


def is_verified_for_head(store: Store, track_id: str, head: str) -> bool:
    receipt = store.read_track_artifact(track_id, "verification.json")
    if not receipt or receipt.get("head") != head:
        return False
    if receipt.get("outcome") == "omitted":
        return bool(receipt.get("clean")) and bool(receipt.get("skipReason"))
    return receipt.get("ok") is True and receipt.get("clean") is True


def record_review(store: Store, track_id: str, payload: dict) -> dict:
    """Validate and append an independent exact-HEAD review round."""
    if not isinstance(payload, dict):
        raise ValueError("Review payload must be a JSON object")
    meta = store.track(track_id)
    doc = store.document(track_id)

    head = payload.get("head")
    if not isinstance(head, str) or not head.strip():
        raise ValueError("Review requires exact 'head' commit SHA")
    if meta.get("worktree") and Path(meta["worktree"]).is_dir():
        live_head = git_ops.head_sha(meta["worktree"])
        if head != live_head:
            raise Conflict(
                f"Review head {head[:8]} does not match current worktree HEAD {live_head[:8]}"
            )

    doc_rev = payload.get("documentRevision", meta["revision"])
    if doc_rev != meta["revision"]:
        raise Conflict(
            f"Review documentRevision ({doc_rev}) does not match current track revision ({meta['revision']})"
        )

    verdict = payload.get("verdict")
    if verdict not in ("met", "unmet", "cannot-assess"):
        raise ValueError("Review verdict must be met, unmet, or cannot-assess")

    summary = payload.get("summary")
    if not isinstance(summary, str) or not summary.strip():
        raise ValueError("Review requires nonempty summary")

    expected_ids = [c["id"] for c in doc.get("conditions", [])]
    conditions = payload.get("conditions")
    if not isinstance(conditions, list):
        raise ValueError("Review requires conditions list")
    by_id: dict[str, dict] = {}
    for row in conditions:
        if not isinstance(row, dict):
            raise ValueError("Each review condition must be an object")
        cid = row.get("id")
        cverdict = row.get("verdict")
        evidence = row.get("evidence")
        if cid not in expected_ids or cid in by_id:
            raise ValueError(f"Unknown or duplicate review condition ID: {cid!r}")
        if cverdict not in ("met", "unmet", "cannot-assess"):
            raise ValueError(f"Invalid condition verdict for {cid}: {cverdict!r}")
        if not isinstance(evidence, str) or not evidence.strip():
            raise ValueError(f"Condition {cid} requires nonempty evidence")
        by_id[cid] = {"id": cid, "verdict": cverdict, "evidence": evidence.strip()}

    missing = [cid for cid in expected_ids if cid not in by_id]

    counts = payload.get("counts") or {"p0": 0, "p1": 0, "p2": 0, "p3": 0}
    if not isinstance(counts, dict):
        raise ValueError("counts must be an object with integer keys p0..p3")
    norm_counts = {}
    for sev in ("p0", "p1", "p2", "p3"):
        val = counts.get(sev, 0)
        if type(val) is not int or val < 0:
            raise ValueError(f"counts.{sev} must be a nonnegative integer")
        norm_counts[sev] = val

    findings = []
    for item in payload.get("findings") or []:
        if not isinstance(item, dict):
            raise ValueError("Each finding must be an object")
        obs = item.get("observation")
        ev = item.get("evidence")
        if not isinstance(obs, str) or not obs.strip() or not isinstance(ev, str) or not ev.strip():
            raise ValueError("Each finding requires nonempty observation and evidence")
        findings.append(
            {
                "id": item.get("id") or uid("finding"),
                "observation": obs.strip(),
                "evidence": ev.strip(),
                "severity": item.get("severity", "p2"),
                "scope": item.get("scope", "uncertain"),
            }
        )

    reviewer = payload.get("reviewer") or {}
    if not isinstance(reviewer, dict):
        raise ValueError("reviewer must be an object")

    # Anti-self-contradiction guard: never allow 'met' when evidence disagrees.
    forced_reason = None
    if missing:
        verdict = "cannot-assess"
        forced_reason = f"Missing condition verdicts: {', '.join(missing)}"
    elif verdict == "met":
        unmet_ids = [cid for cid, row in by_id.items() if row["verdict"] != "met"]
        if unmet_ids:
            verdict = "cannot-assess"
            forced_reason = (
                f"Contradictory verdict 'met' with non-met conditions: {', '.join(unmet_ids)}"
            )
        elif norm_counts["p0"] > 0 or norm_counts["p1"] > 0:
            verdict = "cannot-assess"
            forced_reason = (
                f"Contradictory verdict 'met' with blocking severities "
                f"(p0={norm_counts['p0']}, p1={norm_counts['p1']})"
            )

    with store.lock(f"track-{track_id}"):
        reviews = store.read_track_artifact(track_id, "reviews.json", default=[])
        round_num = len(reviews) + 1
        entry = {
            "id": uid("review"),
            "round": round_num,
            "track": track_id,
            "head": head,
            "documentRevision": meta["revision"],
            "verdict": verdict,
            "forcedReason": forced_reason,
            "summary": summary.strip(),
            "conditions": [by_id[cid] for cid in expected_ids if cid in by_id],
            "counts": norm_counts,
            "findings": findings,
            "reviewer": {
                "provider": reviewer.get("provider"),
                "model": reviewer.get("model"),
                "effort": reviewer.get("effort"),
                "session": reviewer.get("session"),
                "independent": bool(reviewer.get("independent", True)),
            },
            "at": time.time(),
        }
        reviews.append(entry)
        store.write_track_artifact(track_id, "reviews.json", reviews)
        store.update_track(
            track_id,
            head=head,
            status="in-review" if verdict == "met" else "in-progress",
        )
        store.record_event(
            "review.recorded",
            track_id,
            {
                "round": round_num,
                "head": head,
                "verdict": verdict,
                "counts": norm_counts,
                "summary": entry["summary"][:200],
            },
        )
    return entry


def latest_review(store: Store, track_id: str) -> dict | None:
    reviews = store.read_track_artifact(track_id, "reviews.json", default=[])
    return reviews[-1] if reviews else None


def is_review_met_for_head(store: Store, track_id: str, head: str) -> bool:
    meta = store.track(track_id)
    rev = latest_review(store, track_id)
    if not rev:
        return False
    return (
        rev.get("head") == head
        and rev.get("documentRevision") == meta["revision"]
        and rev.get("verdict") == "met"
        and rev.get("counts", {}).get("p0", 0) == 0
        and rev.get("counts", {}).get("p1", 0) == 0
    )
