"""Deterministic next-action evaluator and single-writer landing boundary."""

from pathlib import Path
import time

from . import evidence, git_ops, triage, worktrees
from .store import Conflict, Store


def next_action(store: Store, track_id: str, *, endpoint: str | None = None) -> dict:
    """Purely evaluate observable state and return the exact next workflow action."""
    cfg = store.config()
    repo = Path(cfg["repo"]).resolve()
    base = cfg["base"]
    target_endpoint = endpoint or cfg.get("endpoint", "done")
    max_rounds = int(cfg.get("max_review_rounds", 3))

    meta = store.track(track_id)
    open_decisions = store.decisions(status="open", track=track_id)
    reviews = store.read_track_artifact(track_id, "reviews.json", default=[])
    landing = store.read_track_artifact(track_id, "landing.json")
    cleanup = store.read_track_artifact(track_id, "cleanup.json")

    def reply(
        action: str, reason: str, *, head: str | None = None, hint: str | None = None, extra=None
    ) -> dict:
        out = {
            "track": track_id,
            "action": action,
            "reason": reason,
            "endpoint": target_endpoint,
            "status": meta["status"],
            "control": meta["control"],
            "branch": meta.get("branch"),
            "worktree": meta.get("worktree"),
            "head": head or meta.get("head"),
            "pr": meta.get("pr"),
            "reviewRound": len(reviews),
            "maxReviewRounds": max_rounds,
            "openDecisions": [d["id"] for d in open_decisions],
            "commandHint": hint,
        }
        if extra:
            out.update(extra)
        return out

    if meta["control"] == "cancelled":
        return reply("cancelled", "Track execution was cancelled")
    if meta["control"] == "paused":
        return reply(
            "paused",
            "Track execution is paused; resume before continuing",
            hint=f"todo-flow resume {track_id}",
        )
    if open_decisions:
        return reply(
            "awaiting-decision",
            f"Open decision(s) require a human answer: {', '.join(d['id'] for d in open_decisions)}",
            hint=f"todo-flow answer {open_decisions[0]['id']} --text '...'",
        )

    # Post-landing stages
    if landing and landing.get("merged"):
        if not triage.is_triage_cleared(store, track_id):
            sources = triage.pending_sources(store, track_id)
            return reply(
                "triage",
                f"Confirmed landing requires post-landing triage ({len(sources)} pending source(s))",
                head=landing["merged"],
                hint=(
                    f"todo-flow triage {track_id} --empty --summary 'No findings or open watches'"
                    if not sources
                    else f"todo-flow triage {track_id} --file triage.json"
                ),
                extra={"pendingSources": sources},
            )
        if target_endpoint == "land":
            return reply(
                "done", "Target endpoint 'land' reached with cleared triage", head=landing["merged"]
            )

        # Verify local checkout sync before completion
        local_sync = landing.get("localSync") or {}
        if not local_sync.get("synced"):
            if git_ops.is_ancestor(repo, landing["merged"], base):
                local_sync = {"synced": True}
            else:
                return reply(
                    "sync-local",
                    f"Landed commit {landing['merged'][:8]} is not yet synchronized into local {base}",
                    head=landing["merged"],
                    hint=f"todo-flow sync-local {track_id}",
                )

        # Verify worktree cleanup before completion
        has_live_wt = bool(meta.get("worktree")) and Path(meta["worktree"]).exists()
        if has_live_wt or not (cleanup and cleanup.get("cleaned")):
            if has_live_wt:
                return reply(
                    "cleanup",
                    "Owned worktree still exists; run verified cleanup before completion",
                    head=landing["merged"],
                    hint=f"todo-flow cleanup {track_id}",
                )

        if meta["status"] != "done":
            return reply(
                "complete",
                "Landing, triage, local sync, and cleanup verified; ready to finalize done",
                head=landing["merged"],
                hint=f"todo-flow complete {track_id}",
            )
        return reply(
            "done", "Track delivered, triaged, synchronized, and cleaned up", head=landing["merged"]
        )

    if meta["status"] == "done":
        return reply("done", "Track is already complete")

    # Pre-landing stages: worktree -> implement -> verify -> [open-pr] -> review -> fix-loop -> land
    wt_raw = meta.get("worktree")
    if not wt_raw or not Path(wt_raw).is_dir():
        return reply(
            "prepare-worktree",
            "No live track worktree exists yet",
            hint=f"todo-flow prepare {track_id}",
        )

    wt_path = Path(wt_raw).resolve()
    head = git_ops.head_sha(wt_path)
    clean = git_ops.is_clean(wt_path)
    base_ref = git_ops.base_ref_for(repo, base)
    _, ahead = git_ops.ahead_behind(wt_path, base_ref, "HEAD")

    if not clean:
        return reply(
            "implement",
            "Worktree has uncommitted changes; finish edits, run focused tests, and commit",
            head=head,
        )
    if ahead == 0:
        return reply(
            "implement",
            f"Track branch has no commits ahead of {base_ref}; implement and commit changes",
            head=head,
        )

    if not evidence.is_verified_for_head(store, track_id, head):
        return reply(
            "verify",
            f"Candidate HEAD {head[:8]} needs an exact-HEAD verification receipt",
            head=head,
            hint=f"todo-flow verify {track_id}",
        )

    if cfg.get("github") and git_ops.has_remote(wt_path) and not meta.get("pr"):
        pr_info = (
            git_ops.gh_pr_for_branch(repo, meta["branch"], cfg.get("github"))
            if meta.get("branch")
            else None
        )
        if not pr_info:
            return reply(
                "open-pr",
                "Verified candidate needs a branch push and pull request",
                head=head,
                hint=f"git -C {wt_path} push -u origin {meta.get('branch')}",
            )

    latest = reviews[-1] if reviews else None
    if latest and latest.get("head") == head and latest.get("documentRevision") == meta["revision"]:
        if evidence.is_review_met_for_head(store, track_id, head):
            if target_endpoint == "review":
                return reply(
                    "done",
                    "Target endpoint 'review' reached with met independent review",
                    head=head,
                )
            return reply(
                "land",
                f"Candidate HEAD {head[:8]} is verified and independently reviewed (met); ready to land",
                head=head,
                hint=f"todo-flow land {track_id}",
            )
        if len(reviews) >= max_rounds:
            return reply(
                "awaiting-decision",
                f"Review round cap ({max_rounds}) reached without a 'met' verdict; human decision required",
                head=head,
                hint=f"todo-flow decide {track_id} --question 'Continue past review cap or revise scope?'",
            )
        return reply(
            "fix-loop",
            f"Review round {latest['round']} returned '{latest['verdict']}' "
            f"(p0={latest['counts']['p0']}, p1={latest['counts']['p1']}); fix issues and re-verify",
            head=head,
        )

    if len(reviews) >= max_rounds and latest and latest.get("verdict") != "met":
        return reply(
            "awaiting-decision",
            f"Review round cap ({max_rounds}) reached; human decision required before another review",
            head=head,
        )

    return reply(
        "review",
        f"Candidate HEAD {head[:8]} is verified and ready for fresh independent review",
        head=head,
        hint=f"todo-flow record-review {track_id} --file review.json",
    )


def land_track(store: Store, track_id: str, *, merge_method: str = "merge") -> dict:
    """Single-writer landing boundary: verify exact-HEAD gates, integrate, and sync local base."""
    cfg = store.config()
    repo = Path(cfg["repo"]).resolve()
    base = cfg["base"]

    with store.lock("land"):
        meta = store.track(track_id)
        wt_raw = meta.get("worktree")
        if not wt_raw or not Path(wt_raw).is_dir():
            raise Conflict(f"Track '{track_id}' has no live worktree to land")
        wt_path = Path(wt_raw).resolve()
        if not git_ops.is_clean(wt_path):
            raise Conflict("Cannot land a dirty worktree; commit or clean changes first")
        head = git_ops.head_sha(wt_path)
        if not evidence.is_verified_for_head(store, track_id, head):
            raise Conflict(f"Cannot land unverified HEAD {head[:8]}")
        if not evidence.is_review_met_for_head(store, track_id, head):
            raise Conflict(
                f"Cannot land HEAD {head[:8]} without a current 'met' independent review"
            )

        base_before = git_ops.head_sha(repo, base)
        merged_sha = None
        pr_number = meta.get("pr")

        if pr_number and cfg.get("github") and git_ops.gh_available():
            git_ops.gh_pr_merge(repo, pr_number, method=merge_method, github=cfg.get("github"))
            git_ops.fetch_base(repo, base)
            merged_sha = git_ops.head_sha(repo, f"origin/{base}")
            local_sync = git_ops.pull_ff_only(repo, base)
        else:
            # Local integration into base branch without forcing branch switches or stashing.
            current = git_ops.current_branch(repo)
            if current != base:
                raise Conflict(
                    f"Primary checkout is on '{current or '(detached)'}', not '{base}'; "
                    "switch cleanly to base before local landing"
                )
            if not git_ops.is_clean(repo):
                raise Conflict("Primary checkout has uncommitted changes; preserving user edits")
            try:
                git_ops.git(
                    ["merge", "--no-ff", head, "-m", f"Merge track '{track_id}' ({head[:8]})"],
                    repo,
                )
            except git_ops.GitError as error:
                git_ops.run_cmd(["git", "merge", "--abort"], cwd=repo, check=False)
                raise Conflict(
                    f"Merge conflict landing '{track_id}' ({head[:8]}) onto '{base}'; "
                    f"merge '{base}' into '{meta.get('branch')}' inside the track worktree, "
                    f"re-verify, and review again. Details: {error}"
                ) from error
            merged_sha = git_ops.head_sha(repo, base)
            local_sync = {
                "synced": git_ops.is_ancestor(repo, head, merged_sha),
                "head": merged_sha,
                "behind": 0,
                "ahead": 0,
                "blocker": None,
            }

        receipt = {
            "track": track_id,
            "head": head,
            "base": base,
            "baseBefore": base_before,
            "merged": merged_sha,
            "pr": pr_number,
            "localSync": local_sync,
            "at": time.time(),
        }
        store.write_track_artifact(track_id, "landing.json", receipt)
        store.update_track(track_id, head=head)
        store.record_event(
            "track.landed",
            track_id,
            {"head": head, "merged": merged_sha, "localSynced": local_sync.get("synced")},
        )
        return receipt


def sync_local(store: Store, track_id: str) -> dict:
    """Safely synchronize primary checkout base branch with origin via git pull --ff-only."""
    cfg = store.config()
    repo = Path(cfg["repo"]).resolve()
    base = cfg["base"]
    landing = store.read_track_artifact(track_id, "landing.json")
    if not landing or not landing.get("merged"):
        raise Conflict(f"Track '{track_id}' has no landing receipt")
    sync_result = git_ops.pull_ff_only(repo, base)
    if sync_result.get("synced"):
        included = git_ops.is_ancestor(repo, landing["merged"], git_ops.head_sha(repo))
        sync_result["landedIncluded"] = included
        if not included:
            sync_result["synced"] = False
            sync_result["blocker"] = (
                f"Landed commit {landing['merged'][:8]} is not an ancestor of local {base}"
            )
    landing["localSync"] = sync_result
    store.write_track_artifact(track_id, "landing.json", landing)
    store.record_event("track.local_sync", track_id, sync_result)
    return sync_result


def complete_track(store: Store, track_id: str) -> dict:
    """Finalize track as 'done' only when landing, triage, local sync, and cleanup are verified."""
    cfg = store.config()
    repo = Path(cfg["repo"]).resolve()
    base = cfg["base"]
    landing = store.read_track_artifact(track_id, "landing.json")
    if not landing or not landing.get("merged"):
        raise Conflict("Cannot complete track without confirmed landing")
    if not triage.is_triage_cleared(store, track_id):
        raise Conflict("Cannot complete track without cleared post-landing triage")
    local_sync = landing.get("localSync") or {}
    if not local_sync.get("synced") and not git_ops.is_ancestor(repo, landing["merged"], base):
        raise Conflict("Cannot complete track while primary local checkout is not synchronized")
    meta = store.track(track_id)
    if meta.get("worktree") and Path(meta["worktree"]).exists():
        raise Conflict("Cannot complete track while owned worktree still exists; run cleanup first")
    updated = store.update_track(track_id, status="done", control="finished")
    store.record_event("track.completed", track_id, {"merged": landing["merged"]})
    return updated


def auto_finalize_if_ready(store: Store, track_id: str, *, endpoint: str = "done") -> dict:
    """Run safe post-landing sync + cleanup + done transitions once triage is cleared."""
    state = next_action(store, track_id, endpoint=endpoint)
    if state["action"] == "sync-local":
        sync_local(store, track_id)
        state = next_action(store, track_id, endpoint=endpoint)
    if state["action"] == "cleanup":
        worktrees.cleanup_worktree(store, track_id)
        state = next_action(store, track_id, endpoint=endpoint)
    if state["action"] == "complete":
        complete_track(store, track_id)
        state = next_action(store, track_id, endpoint=endpoint)
    return state
