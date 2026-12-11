"""Thin non-LLM parallel driver advancing selected tracks via deterministic next_action()."""

from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
import subprocess
import time

from . import evidence, providers, state_machine, worktrees
from .store import Store, uid


def _launch_in_orca(
    *,
    repo: Path,
    orca_worktree_id: str,
    orca_cli: str,
    track_id: str,
    role: str,
    provider_name: str,
    prompt: str,
    model: str | None,
    effort: str | None,
    mode: str | None,
) -> dict:
    """Open a visible interactive agent session inside the track's managed Orca worktree."""
    argv = providers.build_interactive_argv(
        provider_name, prompt, model=model, effort=effort, mode=mode
    )
    cmd = providers.shell_command(argv)
    created = worktrees.call_orca(
        [
            "terminal",
            "create",
            "--worktree",
            f"id:{orca_worktree_id}",
            "--title",
            f"{track_id}:{role}",
            "--command",
            cmd,
            "--json",
        ],
        repo,
        cli=orca_cli,
        timeout=30,
    )
    if not created or not created.get("result", {}).get("terminal", {}).get("handle"):
        return {"launched": False, "error": "Orca terminal create failed", "argv": argv}
    term = created["result"]["terminal"]
    return {
        "launched": True,
        "backend": "orca",
        "mode": "interactive",
        "provider": provider_name,
        "model": model,
        "effort": effort,
        "handle": term["handle"],
        "argv": argv,
        "worktreeId": orca_worktree_id,
    }


def _run_headless(
    *,
    worktree: Path,
    state_dir: Path,
    log_path: Path,
    provider_name: str,
    prompt: str,
    model: str | None,
    effort: str | None,
    mode: str | None,
    read_only: bool = False,
    auto_approve: bool = False,
    command_template: list[str] | None,
    fallback_reason: str | None,
) -> dict:
    """Execute a bounded headless coding-agent invocation inside the track worktree."""
    argv = providers.build_headless_argv(
        provider_name,
        prompt,
        model=model,
        effort=effort,
        mode=mode,
        add_dirs=[state_dir],
        read_only=read_only,
        auto_approve=auto_approve,
        command_template=command_template,
    )
    log_path.parent.mkdir(parents=True, exist_ok=True)
    started = time.time()
    proc = subprocess.run(
        argv,
        cwd=str(worktree),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    elapsed = round(time.time() - started, 3)
    log_path.write_text(proc.stdout or "", encoding="utf-8")
    return {
        "launched": True,
        "backend": "headless",
        "mode": "headless",
        "provider": provider_name,
        "model": model,
        "effort": effort,
        "argv": argv,
        "exitCode": proc.returncode,
        "durationSeconds": elapsed,
        "log": str(log_path),
        "fallbackReason": fallback_reason,
    }


def _role_settings(
    doc: dict,
    role: str,
    *,
    override_provider: str,
    override_model: str | None,
    override_effort: str | None,
) -> tuple[str, str | None, str | None]:
    plan = (doc.get("workerPlan") or {}).get("roles") or {}
    role_plan = plan.get(role) if isinstance(plan.get(role), dict) else {}
    preferred = role_plan.get("provider") if override_provider == "auto" else None
    provider_name = providers.resolve_provider(override_provider, preferred=preferred)
    model = override_model or (
        role_plan.get("model") if role_plan.get("provider") == provider_name else None
    )
    effort = override_effort or (
        role_plan.get("effort") if role_plan.get("provider") == provider_name else None
    )
    return provider_name, model, effort


def advance_track(
    store: Store,
    track_id: str,
    *,
    provider: str = "auto",
    model: str | None = None,
    effort: str | None = None,
    mode: str | None = None,
    launcher: str = "auto",
    endpoint: str | None = None,
    dry_run: bool = False,
    auto_approve: bool = False,
    command_template: list[str] | None = None,
    max_steps: int = 8,
) -> dict:
    """Advance one track deterministically through next_action() until interactive handoff or terminal state."""
    cfg = store.config()
    repo = Path(cfg["repo"]).resolve()
    target_endpoint = endpoint or cfg.get("endpoint", "done")
    language = cfg.get("language", "en")
    history: list[dict] = []

    for _ in range(max_steps):
        state = state_machine.next_action(store, track_id, endpoint=target_endpoint)
        action = state["action"]

        if action in ("done", "paused", "cancelled", "awaiting-decision", "triage", "open-pr"):
            return {"track": track_id, "state": state, "steps": history}

        if dry_run:
            return {"track": track_id, "state": state, "steps": history, "dryRun": True}

        if action == "prepare-worktree":
            prep = worktrees.prepare_worktree(store, track_id, launcher=launcher)
            history.append({"action": action, "result": prep})
            continue

        if action == "verify":
            receipt = evidence.run_verification(store, track_id)
            history.append({"action": action, "ok": receipt["ok"], "outcome": receipt["outcome"]})
            if not receipt["ok"]:
                # Verification failed -> let a worker fix it on the next step or stop if interactive.
                return {
                    "track": track_id,
                    "state": state_machine.next_action(store, track_id, endpoint=target_endpoint),
                    "steps": history,
                }
            continue

        if action == "land":
            receipt = state_machine.land_track(store, track_id)
            history.append({"action": action, "merged": receipt["merged"]})
            continue

        if action in ("sync-local", "cleanup", "complete"):
            final_state = state_machine.auto_finalize_if_ready(
                store, track_id, endpoint=target_endpoint
            )
            history.append({"action": action, "next": final_state["action"]})
            continue

        if action in ("implement", "fix-loop", "review"):
            meta = store.track(track_id)
            doc = store.document(track_id)
            wt_path = Path(meta["worktree"]).resolve()
            role = "review" if action == "review" else "work"
            provider_name, chosen_model, chosen_effort = _role_settings(
                doc,
                role,
                override_provider=provider,
                override_model=model,
                override_effort=effort,
            )
            prompt = (
                providers.build_reviewer_prompt(
                    track_id=track_id,
                    state_dir=store.path,
                    worktree=wt_path,
                    head=state["head"],
                    provider=provider_name,
                    model=chosen_model,
                    language=language,
                )
                if role == "review"
                else providers.build_worker_prompt(
                    track_id=track_id,
                    state_dir=store.path,
                    worktree=wt_path,
                    action=action,
                    language=language,
                )
            )

            orca_id = meta.get("orcaWorktreeId")
            orca_cli = worktrees.resolve_orca_cli() if orca_id else None
            if launcher in ("auto", "orca") and orca_id and orca_cli and provider_name != "command":
                launch = _launch_in_orca(
                    repo=repo,
                    orca_worktree_id=orca_id,
                    orca_cli=orca_cli,
                    track_id=track_id,
                    role=role,
                    provider_name=provider_name,
                    prompt=prompt,
                    model=chosen_model,
                    effort=chosen_effort,
                    mode=mode,
                )
                history.append({"action": action, "launch": launch})
                store.record_event("worker.launched", track_id, launch)
                # Visible interactive Orca sessions run live in their own worktree terminal;
                # hand off cleanly without polling/scraping PTY transcripts.
                return {
                    "track": track_id,
                    "state": state,
                    "steps": history,
                    "interactiveSession": launch,
                }

            fallback_reason = (
                "Explicit headless/command launcher requested"
                if launcher in ("headless", "git") or provider_name == "command"
                else "Orca managed worktree or CLI unavailable for interactive session"
            )
            log_path = store.path / "logs" / track_id / f"{role}-{uid('run')}.log"
            launch = _run_headless(
                worktree=wt_path,
                state_dir=store.path,
                log_path=log_path,
                provider_name=provider_name,
                prompt=prompt,
                model=chosen_model,
                effort=chosen_effort,
                mode=mode,
                read_only=(role == "review"),
                auto_approve=auto_approve,
                command_template=command_template,
                fallback_reason=fallback_reason,
            )
            history.append({"action": action, "launch": launch})
            store.record_event("worker.finished", track_id, launch)
            if launch["exitCode"] != 0:
                return {
                    "track": track_id,
                    "state": state_machine.next_action(store, track_id, endpoint=target_endpoint),
                    "steps": history,
                }
            # Re-evaluate state_machine after worker exits; stop if action did not advance.
            after = state_machine.next_action(store, track_id, endpoint=target_endpoint)
            if after["action"] == action and after.get("head") == state.get("head"):
                return {"track": track_id, "state": after, "steps": history}
            continue

    return {
        "track": track_id,
        "state": state_machine.next_action(store, track_id, endpoint=target_endpoint),
        "steps": history,
    }


def run_tracks(
    store: Store,
    track_ids: list[str],
    *,
    provider: str = "auto",
    model: str | None = None,
    effort: str | None = None,
    mode: str | None = None,
    launcher: str = "auto",
    endpoint: str | None = None,
    jobs: int | None = None,
    dry_run: bool = False,
    auto_approve: bool = False,
    command_template: list[str] | None = None,
) -> dict:
    """Execute explicitly selected tracks in parallel (unlimited by default, or capped by `jobs`)."""
    if not track_ids:
        raise ValueError("Select at least one track ID to run")
    if jobs is not None and jobs < 0:
        raise ValueError("--jobs must be >= 0 (0 = unlimited)")
    effective_jobs = len(track_ids) if not jobs else min(jobs, len(track_ids))
    for tid in track_ids:
        store.track(tid)

    run_id = uid("run")
    run_record = {
        "id": run_id,
        "tracks": list(track_ids),
        "provider": provider,
        "model": model,
        "effort": effort,
        "launcher": launcher,
        "endpoint": endpoint or store.config().get("endpoint", "done"),
        "jobs": jobs if jobs else None,
        "maxWorkers": effective_jobs,
        "dryRun": dry_run,
        "status": "running",
        "started": time.time(),
        "finished": None,
        "results": {},
    }
    if not dry_run:
        store.save_run(run_record)
        for tid in track_ids:
            meta = store.track(tid)
            if meta["status"] != "done" and meta["control"] != "cancelled":
                store.update_track(tid, lastRun=run_id)

    results: dict[str, dict] = {}
    with ThreadPoolExecutor(max_workers=max(1, effective_jobs)) as pool:
        future_map = {
            pool.submit(
                advance_track,
                store,
                tid,
                provider=provider,
                model=model,
                effort=effort,
                mode=mode,
                launcher=launcher,
                endpoint=endpoint,
                dry_run=dry_run,
                auto_approve=auto_approve,
                command_template=command_template,
            ): tid
            for tid in track_ids
        }
        for future in as_completed(future_map):
            tid = future_map[future]
            try:
                results[tid] = future.result()
            except Exception as error:
                results[tid] = {"track": tid, "error": str(error)}

    run_record["results"] = {tid: results[tid] for tid in track_ids}
    run_record["finished"] = time.time()
    all_done = all((results[tid].get("state") or {}).get("action") == "done" for tid in track_ids)
    run_record["status"] = "completed" if all_done else "stopped"
    if not dry_run:
        store.save_run(run_record)
    return run_record
