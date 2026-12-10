"""Orca-first worktree lifecycle with plain git-worktree baseline and verified cleanup."""

import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import time

from . import git_ops
from .store import Conflict, Store


def resolve_orca_cli() -> str | None:
    """Resolve the session-appropriate Orca CLI executable without guessing across builds."""
    if os.environ.get("ORCA_CLI_COMMAND"):
        return os.environ["ORCA_CLI_COMMAND"]
    if os.environ.get("ORCA_DEV_REPO_ROOT"):
        return shutil.which("orca-dev")
    if platform.system() == "Linux" and not os.environ.get("ORCA_WORKTREE_ID"):
        return shutil.which("orca-ide")
    return shutil.which("orca")


def call_orca(
    args: list[str], cwd: Path | str, *, cli: str | None = None, timeout: float = 30
) -> dict | None:
    exe = cli or resolve_orca_cli()
    if not exe:
        return None
    proc = subprocess.run(
        [exe, *args],
        cwd=str(cwd),
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    if proc.returncode != 0 or not proc.stdout.strip():
        return None
    try:
        payload = json.loads(proc.stdout)
    except ValueError:
        return None
    if not isinstance(payload, dict) or payload.get("ok") is not True:
        return None
    return payload


def detect_orca(repo: Path | str) -> dict:
    """Inspect whether Orca CLI is available and manages the target repository."""
    exe = resolve_orca_cli()
    if not exe:
        return {"available": False, "cli": None, "repoId": None, "reason": "Orca CLI not found"}
    resolved = str(Path(repo).resolve())
    shown = call_orca(
        ["worktree", "show", "--worktree", f"path:{resolved}", "--json"], resolved, cli=exe
    )
    if not shown:
        return {
            "available": False,
            "cli": exe,
            "repoId": None,
            "reason": "Repository is not registered in a running Orca runtime",
        }
    wt = shown.get("result", {}).get("worktree") or {}
    return {
        "available": bool(wt.get("repoId")),
        "cli": exe,
        "repoId": wt.get("repoId"),
        "mainWorktreeId": wt.get("id"),
        "reason": None if wt.get("repoId") else "Orca did not report a repoId",
    }


def _find_git_worktree(repo: Path, path: Path) -> dict | None:
    target = str(path.resolve())
    for row in git_ops.list_git_worktrees(repo):
        if row.get("path") == target:
            return row
    return None


def prepare_worktree(
    store: Store,
    track_id: str,
    *,
    launcher: str | None = None,
    base_ref: str | None = None,
) -> dict:
    """Idempotently attach an existing track worktree or create one (Orca-first, git fallback)."""
    cfg = store.config()
    repo = Path(cfg["repo"]).resolve()
    base = cfg["base"]
    chosen_launcher = launcher or cfg.get("launcher", "auto")
    if chosen_launcher not in ("auto", "orca", "git", "headless"):
        raise ValueError(f"Invalid launcher: {chosen_launcher!r}")

    meta = store.track(track_id)
    if meta.get("worktree"):
        existing_path = Path(meta["worktree"]).resolve()
        if existing_path.is_dir() and _find_git_worktree(repo, existing_path):
            head = git_ops.head_sha(existing_path)
            branch = git_ops.current_branch(existing_path) or meta.get("branch")
            store.update_track(track_id, head=head, branch=branch)
            return {
                "reused": True,
                "backend": meta.get("worktreeBackend") or "git",
                "path": str(existing_path),
                "branch": branch,
                "head": head,
                "orcaWorktreeId": meta.get("orcaWorktreeId"),
                "fallbackReason": None,
            }

    git_ops.fetch_base(repo, base)
    resolved_base = base_ref or git_ops.base_ref_for(repo, base)
    fallback_reason = None

    if chosen_launcher in ("auto", "orca"):
        orca_info = detect_orca(repo)
        if orca_info["available"]:
            wt_name = f"todo-{track_id}"
            created = call_orca(
                [
                    "worktree",
                    "create",
                    "--repo",
                    f"id:{orca_info['repoId']}",
                    "--name",
                    wt_name,
                    "--no-parent",
                    "--base-branch",
                    resolved_base,
                    "--json",
                ],
                repo,
                cli=orca_info["cli"],
                timeout=60,
            )
            if created and created.get("result", {}).get("worktree", {}).get("path"):
                wt = created["result"]["worktree"]
                wt_path = str(Path(wt["path"]).resolve())
                branch = (wt.get("branch") or "").removeprefix(
                    "refs/heads/"
                ) or git_ops.current_branch(wt_path)
                head = git_ops.head_sha(wt_path)
                store.update_track(
                    track_id,
                    status="in-progress" if meta["status"] == "planned" else meta["status"],
                    control="active" if meta["control"] == "idle" else meta["control"],
                    worktree=wt_path,
                    branch=branch,
                    head=head,
                    worktreeBackend="orca",
                    orcaWorktreeId=wt.get("id"),
                )
                store.record_event(
                    "worktree.prepared",
                    track_id,
                    {
                        "backend": "orca",
                        "path": wt_path,
                        "branch": branch,
                        "orcaWorktreeId": wt.get("id"),
                    },
                )
                return {
                    "reused": False,
                    "backend": "orca",
                    "path": wt_path,
                    "branch": branch,
                    "head": head,
                    "orcaWorktreeId": wt.get("id"),
                    "fallbackReason": None,
                }
            fallback_reason = "Orca worktree creation did not return a confirmed worktree"
        else:
            fallback_reason = orca_info["reason"]

        if chosen_launcher == "orca":
            raise Conflict(
                f"Orca launcher explicitly requested, but unavailable: {fallback_reason}"
            )

    # Plain git worktree baseline (works in every environment with or without Orca).
    branch = meta.get("branch") or f"todo/{track_id}"
    wt_path = store.path / "worktrees" / f"todo-{track_id}"
    created_path = git_ops.create_git_worktree(repo, wt_path, branch, resolved_base)
    head = git_ops.head_sha(created_path)
    store.update_track(
        track_id,
        status="in-progress" if meta["status"] == "planned" else meta["status"],
        control="active" if meta["control"] == "idle" else meta["control"],
        worktree=str(created_path),
        branch=branch,
        head=head,
        worktreeBackend="git",
        orcaWorktreeId=None,
    )
    store.record_event(
        "worktree.prepared",
        track_id,
        {
            "backend": "git",
            "path": str(created_path),
            "branch": branch,
            "fallbackReason": fallback_reason,
        },
    )
    return {
        "reused": False,
        "backend": "git",
        "path": str(created_path),
        "branch": branch,
        "head": head,
        "orcaWorktreeId": None,
        "fallbackReason": fallback_reason,
    }


def _orca_has_worktree(repo: Path, worktree_id: str, *, cli: str | None) -> bool | None:
    if not cli:
        return None
    shown = call_orca(
        ["worktree", "show", "--worktree", f"id:{worktree_id}", "--json"], repo, cli=cli
    )
    return shown is not None


def cleanup_worktree(
    store: Store,
    track_id: str,
    *,
    dry_run: bool = False,
    force: bool = False,
) -> dict:
    """Safely remove a track's owned worktree and verify absence in both Git and Orca."""
    cfg = store.config()
    repo = Path(cfg["repo"]).resolve()
    base = cfg["base"]
    meta = store.track(track_id)
    wt_raw = meta.get("worktree")
    orca_id = meta.get("orcaWorktreeId")
    backend = meta.get("worktreeBackend") or ("orca" if orca_id else "git")

    if not wt_raw:
        receipt = {
            "track": track_id,
            "cleaned": True,
            "dryRun": dry_run,
            "reason": "No worktree registered",
            "verifiedGitAbsent": True,
            "verifiedOrcaAbsent": True,
            "at": time.time(),
        }
        if not dry_run:
            store.write_track_artifact(track_id, "cleanup.json", receipt)
        return receipt

    wt_path = Path(wt_raw).resolve()
    in_git = _find_git_worktree(repo, wt_path) is not None
    exe = resolve_orca_cli() if orca_id else None
    in_orca = _orca_has_worktree(repo, orca_id, cli=exe) if orca_id else False

    if not in_git and not in_orca and not wt_path.exists():
        receipt = {
            "track": track_id,
            "cleaned": True,
            "dryRun": dry_run,
            "path": str(wt_path),
            "backend": backend,
            "reason": "Worktree already absent",
            "verifiedGitAbsent": True,
            "verifiedOrcaAbsent": True,
            "at": time.time(),
        }
        if not dry_run:
            store.write_track_artifact(track_id, "cleanup.json", receipt)
            store.update_track(track_id, worktree=None, orcaWorktreeId=None)
        return receipt

    # Safety guards: preserve dirty user changes and unmerged commits unless forced.
    blockers: list[str] = []
    if wt_path.is_dir():
        if not git_ops.is_clean(wt_path) and not force:
            blockers.append("Worktree has uncommitted changes; preserving user edits")
        head = git_ops.head_sha(wt_path)
        base_ref = git_ops.base_ref_for(repo, base)
        landed = git_ops.is_ancestor(repo, head, base) or git_ops.is_ancestor(repo, head, base_ref)
        if not landed and not force:
            blockers.append(
                f"Worktree HEAD {head[:8]} is not included in {base}; pass --force only to discard"
            )

    if orca_id and exe:
        terms = call_orca(
            ["terminal", "list", "--worktree", f"id:{orca_id}", "--json"], repo, cli=exe
        )
        live = [
            t for t in (terms or {}).get("result", {}).get("terminals", []) if t.get("connected")
        ]
        if live and not force:
            blockers.append(
                f"Worktree still has {len(live)} connected Orca terminal(s); close them before removal"
            )

    if blockers:
        return {
            "track": track_id,
            "cleaned": False,
            "dryRun": dry_run,
            "path": str(wt_path),
            "backend": backend,
            "blockers": blockers,
            "verifiedGitAbsent": not in_git,
            "verifiedOrcaAbsent": not bool(in_orca),
        }

    if dry_run:
        return {
            "track": track_id,
            "cleaned": False,
            "dryRun": True,
            "wouldRemove": True,
            "path": str(wt_path),
            "backend": backend,
            "orcaWorktreeId": orca_id,
        }

    removed_via = None
    preserved_branch = None
    if orca_id and exe and in_orca:
        args = ["worktree", "rm", "--worktree", f"id:{orca_id}", "--json"]
        if force:
            args.insert(-1, "--force")
        resp = call_orca(args, repo, cli=exe, timeout=60)
        if not resp or not resp.get("result", {}).get("removed"):
            raise Conflict(f"Orca did not confirm removal of worktree {orca_id}")
        preserved_branch = resp.get("result", {}).get("preservedBranch")
        removed_via = "orca"
    elif in_git:
        git_ops.remove_git_worktree(repo, wt_path, force=force)
        removed_via = "git"

    # Re-verify absence in BOTH Git and Orca inventories.
    git_absent = _find_git_worktree(repo, wt_path) is None and not wt_path.exists()
    orca_absent = (not _orca_has_worktree(repo, orca_id, cli=exe)) if (orca_id and exe) else True

    receipt = {
        "track": track_id,
        "cleaned": bool(git_absent and orca_absent),
        "dryRun": False,
        "path": str(wt_path),
        "backend": backend,
        "removedVia": removed_via,
        "preservedBranch": preserved_branch,
        "verifiedGitAbsent": git_absent,
        "verifiedOrcaAbsent": orca_absent,
        "at": time.time(),
    }
    store.write_track_artifact(track_id, "cleanup.json", receipt)
    if receipt["cleaned"]:
        store.update_track(track_id, worktree=None, orcaWorktreeId=None)
    store.record_event(
        "worktree.cleaned" if receipt["cleaned"] else "worktree.cleanup_incomplete",
        track_id,
        receipt,
    )
    return receipt
