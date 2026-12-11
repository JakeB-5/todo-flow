"""Command-line interface for TODO Flow V2."""

import argparse
import json
from pathlib import Path
import sys

from . import (
    documents,
    driver,
    evidence,
    git_ops,
    picks,
    providers,
    skills_mgr,
    state_machine,
    triage,
    upgrade,
    web,
    worktrees,
)
from .language import select_language
from .release import CONTRACTS, VERSION, CompatibilityError, project_compatibility
from .store import Conflict, Store


def _parse_json_arg(raw: str, label: str):
    try:
        return json.loads(raw)
    except ValueError as error:
        raise ValueError(f"Invalid JSON for {label}: {error}") from error


def _load_json_input(file_path: str | None, use_stdin: bool) -> dict:
    if use_stdin:
        return json.loads(sys.stdin.read())
    if not file_path:
        raise ValueError("Provide --file PATH or --stdin")
    return json.loads(Path(file_path).read_text(encoding="utf-8"))


def _add_trackrun_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("tracks", nargs="+", help="Explicitly selected track IDs")
    parser.add_argument(
        "--provider",
        choices=("auto", "claude", "codex", "agy", "command"),
        default=None,
        help="Coding agent provider (default: project config)",
    )
    parser.add_argument("--model", help="Optional model override")
    parser.add_argument("--effort", help="Optional reasoning effort override")
    parser.add_argument(
        "--mode", help="Optional agent execution mode (e.g. agy --mode accept-edits)"
    )
    parser.add_argument(
        "--launcher",
        choices=("auto", "orca", "git", "headless"),
        default=None,
        help="Worktree/session backend (default: project config)",
    )
    parser.add_argument(
        "--endpoint",
        choices=("review", "land", "done"),
        default=None,
        help="Target completion boundary",
    )
    parser.add_argument(
        "--jobs",
        type=int,
        default=0,
        help="Optional max parallel tracks (0 = unlimited, default: 0)",
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="Inspect next actions without launching"
    )
    parser.add_argument(
        "--auto-approve",
        action="store_true",
        help="Explicitly auto-approve headless worker tool permissions inside isolated worktrees",
    )
    parser.add_argument(
        "--command-template",
        help="JSON argv array containing '{prompt}' when using --provider command",
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="todo-flow",
        description="TODO Flow V2 — Thin deterministic workflow spine for parallel coding agents",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {VERSION}")
    parser.add_argument("--state", default="todo", help="Project state directory (default: todo)")
    sub = parser.add_subparsers(dest="command", required=True)

    # init
    p_init = sub.add_parser("init", help="Initialize a TODO Flow V2 state directory")
    p_init.add_argument("--repo", default=".", help="Git repository path")
    p_init.add_argument("--base", default="main", help="Base branch (default: main)")
    p_init.add_argument("--language", default=None, help="Primary language (en|ko|ja|zh-CN)")
    p_init.add_argument(
        "--provider",
        choices=("auto", "claude", "codex", "agy", "command"),
        default="auto",
        help="Default coding agent provider",
    )
    p_init.add_argument(
        "--launcher",
        choices=("auto", "orca", "git", "headless"),
        default="auto",
        help="Default worktree/session launcher (Orca-first when auto)",
    )
    p_init.add_argument(
        "--verify",
        action="append",
        help="JSON argv array for verification (repeatable)",
    )
    p_init.add_argument("--github", help="Optional GitHub OWNER/REPO")
    p_init.add_argument("--endpoint", choices=("review", "land", "done"), default="done")
    p_init.add_argument("--max-review-rounds", type=int, default=3)
    p_init.add_argument("--display-name", help="Optional dashboard project name")
    p_init.add_argument("--demo", action="store_true", help="Mark workspace read-only demo")

    # register
    p_reg = sub.add_parser("register", help="Register or revise a track document (HTML/MD/JSON)")
    p_reg.add_argument("file", help="Path to track document (.html, .md, or .json)")
    p_reg.add_argument("--assets", help="Optional relative assets directory for HTML/MD docs")
    p_reg.add_argument(
        "--update", action="store_true", help="Create a new revision for an existing track"
    )

    # query
    p_q = sub.add_parser("query", help="Read-only ledger queries")
    q_sub = p_q.add_subparsers(dest="query_kind", required=True)
    p_ql = q_sub.add_parser("list", help="List tracks")
    p_ql.add_argument("--status", default=None)
    p_ql.add_argument("--group", default=None)
    p_ql.add_argument("--active", action="store_true", help="Exclude done and cancelled tracks")
    p_qg = q_sub.add_parser("get", help="Get track metadata and document")
    p_qg.add_argument("track")
    p_qd = q_sub.add_parser("decisions", help="List decisions")
    p_qd.add_argument("--status", default="open")
    p_qd.add_argument("--track", default=None)
    p_qw = q_sub.add_parser("watches", help="List watches")
    p_qw.add_argument("--status", default="open")
    q_sub.add_parser("summary", help="Compact workspace summary")

    # picks
    p_picks = sub.add_parser("picks", help="Read-only readiness check and parallel wave planning")
    p_picks.add_argument("--group", default=None)

    # next
    p_next = sub.add_parser("next", help="Deterministic next action for a track")
    p_next.add_argument("--track", required=True)
    p_next.add_argument("--endpoint", choices=("review", "land", "done"), default=None)

    # prepare
    p_prep = sub.add_parser(
        "prepare", help="Prepare or attach a track worktree (Orca-first, git fallback)"
    )
    p_prep.add_argument("track")
    p_prep.add_argument("--launcher", choices=("auto", "orca", "git", "headless"), default=None)
    p_prep.add_argument("--base-ref", default=None)

    # verify
    p_ver = sub.add_parser("verify", help="Run exact-HEAD verification or record honest omission")
    p_ver.add_argument("track")
    p_ver.add_argument("--cmd", action="append", help="JSON argv array (repeatable)")
    p_ver.add_argument(
        "--skip-reason", help="Explicit reason when no executable check is necessary"
    )
    p_ver.add_argument(
        "--force", action="store_true", help="Re-run even if matching receipt exists"
    )

    # record-review
    p_rev = sub.add_parser("record-review", help="Record an independent exact-HEAD review verdict")
    p_rev.add_argument("track")
    p_rev.add_argument("--file", help="Path to review JSON file")
    p_rev.add_argument("--stdin", action="store_true", help="Read review JSON from stdin")

    # land
    p_land = sub.add_parser("land", help="Single-writer landing of a verified and reviewed track")
    p_land.add_argument("track")
    p_land.add_argument("--method", choices=("merge", "squash", "rebase"), default="merge")

    # triage
    p_tri = sub.add_parser("triage", help="Atomically triage post-landing findings and watches")
    p_tri.add_argument("track")
    p_tri.add_argument("--file", help="Path to triage JSON file")
    p_tri.add_argument("--stdin", action="store_true", help="Read triage JSON from stdin")
    p_tri.add_argument(
        "--empty", action="store_true", help="Clear triage when 0 pending sources exist"
    )
    p_tri.add_argument("--summary", help="Summary text when using --empty")

    # sync-local / cleanup / complete
    p_sync = sub.add_parser("sync-local", help="Safely fast-forward primary local base checkout")
    p_sync.add_argument("track")

    p_cl = sub.add_parser("cleanup", help="Remove owned worktree and verify Git + Orca absence")
    p_cl.add_argument("track")
    p_cl.add_argument("--dry-run", action="store_true")
    p_cl.add_argument("--force", action="store_true")

    p_comp = sub.add_parser(
        "complete", help="Finalize track as done after landing, triage, sync, cleanup"
    )
    p_comp.add_argument("track")

    # trackrun
    p_tr = sub.add_parser("trackrun", help="Run selected tracks in parallel via next_action()")
    _add_trackrun_args(p_tr)

    # status
    p_st = sub.add_parser("status", help="Compact workspace or single-track status")
    p_st.add_argument("--track", default=None)

    # pause / resume / cancel
    for action in ("pause", "resume", "cancel"):
        p_ctl = sub.add_parser(action, help=f"{action.capitalize()} a track")
        p_ctl.add_argument("track")

    # decide / answer
    p_dec = sub.add_parser("decide", help="Open a human decision wait for a track")
    p_dec.add_argument("track")
    p_dec.add_argument("--question", required=True)
    p_dec.add_argument("--option", action="append", default=[])

    p_ans = sub.add_parser("answer", help="Answer an open decision")
    p_ans.add_argument("decision")
    p_ans.add_argument("--text", required=True)

    # watches
    p_w = sub.add_parser("watches", help="List conditional observations")
    p_w.add_argument("--status", default="open")

    p_wa = sub.add_parser("watch-add", help="Create a conditional observation")
    p_wa.add_argument("--observation", required=True)
    p_wa.add_argument("--reason", required=True)
    p_wa.add_argument("--trigger", required=True)
    p_wa.add_argument("--next-action", required=True)
    p_wa.add_argument("--track", default=None)
    p_wa.add_argument("--area", action="append", default=[])

    p_wd = sub.add_parser("watch-dispose", help="Resolve, dismiss, or promote a watch")
    p_wd.add_argument("watch")
    p_wd.add_argument("--status", choices=("resolved", "dismissed", "promoted"), required=True)
    p_wd.add_argument("--evidence", required=True)
    p_wd.add_argument("--target", default=None)

    # doctor / serve
    sub.add_parser(
        "doctor", help="Check Git, GitHub, Orca, and installed agent CLIs (claude, codex, agy)"
    )
    p_srv = sub.add_parser("serve", help="Run loopback read-only dashboard server")
    p_srv.add_argument("--port", type=int, default=8765)

    # skill management
    p_is = sub.add_parser(
        "install-skills", help="Install bundled V2 skills for claude, codex, and/or agy"
    )
    p_is.add_argument("--agent", choices=("claude", "codex", "agy", "all"), default=None)
    p_is.add_argument("--target", default=None, help="Explicit skill directory path")
    p_is.add_argument("--alias", action="append", default=[], help="Coexistence alias ROLE=NAME")

    p_us = sub.add_parser(
        "update-skills", help="Three-way update of managed skills with conflict checks"
    )
    p_us.add_argument("--target", required=True)
    p_us.add_argument("--dry-run", action="store_true")
    p_us.add_argument("--rollback", default=None)

    # compatibility / diagnose-versions / upgrade
    p_compat = sub.add_parser(
        "compatibility", help="Inspect engine, state, and skill compatibility"
    )
    p_compat.add_argument("--target", default=None)

    p_diag = sub.add_parser(
        "diagnose-versions", help="Read-only version and upgrade plan diagnostics"
    )
    p_diag.add_argument("--wheel", default=None)

    p_upg = sub.add_parser("upgrade", help="Guarded uv tool upgrade from an explicit local wheel")
    p_upg.add_argument("--wheel", default=None)
    p_upg.add_argument("--dry-run", action="store_true")
    p_upg.add_argument("--rollback", default=None)

    return parser


def _dispatch(args: argparse.Namespace) -> dict | None:
    store = Store(args.state)
    cmd = args.command

    if cmd == "init":
        verify = [_parse_json_arg(raw, "--verify") for raw in (args.verify or [])]
        lang = select_language(
            args.language, interactive=args.language is None and sys.stdin.isatty()
        )
        return store.init(
            args.repo,
            base=args.base,
            language=lang,
            provider=args.provider,
            launcher=args.launcher,
            verify=verify,
            github=args.github,
            endpoint=args.endpoint,
            max_review_rounds=args.max_review_rounds,
            display_name=args.display_name,
            demo=args.demo,
        )

    if cmd == "register":
        doc = documents.load(args.file, assets=args.assets)
        return store.register(doc, update=args.update)

    if cmd == "query":
        if args.query_kind == "list":
            rows = store.all_tracks()
            if args.active:
                rows = [r for r in rows if r["status"] != "done" and r["control"] != "cancelled"]
            if args.status:
                rows = [r for r in rows if r["status"] == args.status]
            if args.group:
                rows = [r for r in rows if r.get("group") == args.group]
            return {"count": len(rows), "items": rows}
        if args.query_kind == "get":
            return {"track": store.track(args.track), "document": store.document(args.track)}
        if args.query_kind == "decisions":
            rows = store.decisions(status=args.status, track=args.track)
            return {"count": len(rows), "items": rows}
        if args.query_kind == "watches":
            rows = store.watches(status=args.status)
            return {"count": len(rows), "items": rows}
        return store.status_summary()

    if cmd == "picks":
        return picks.evaluate_picks(store, group=args.group)

    if cmd == "next":
        return state_machine.next_action(store, args.track, endpoint=args.endpoint)

    if cmd == "prepare":
        return worktrees.prepare_worktree(
            store, args.track, launcher=args.launcher, base_ref=args.base_ref
        )

    if cmd == "verify":
        cmds = [_parse_json_arg(raw, "--cmd") for raw in args.cmd] if args.cmd else None
        return evidence.run_verification(
            store, args.track, commands=cmds, skip_reason=args.skip_reason, force=args.force
        )

    if cmd == "record-review":
        payload = _load_json_input(args.file, args.stdin)
        return evidence.record_review(store, args.track, payload)

    if cmd == "land":
        return state_machine.land_track(store, args.track, merge_method=args.method)

    if cmd == "triage":
        if args.empty:
            payload = {
                "summary": args.summary or "No review findings or overlapping watches to dispose.",
                "dispositions": [],
            }
        else:
            payload = _load_json_input(args.file, args.stdin)
        return triage.apply_triage(store, args.track, payload)

    if cmd == "sync-local":
        return state_machine.sync_local(store, args.track)

    if cmd == "cleanup":
        return worktrees.cleanup_worktree(store, args.track, dry_run=args.dry_run, force=args.force)

    if cmd == "complete":
        return state_machine.complete_track(store, args.track)

    if cmd == "trackrun":
        cfg = store.config()
        tpl = (
            _parse_json_arg(args.command_template, "--command-template")
            if args.command_template
            else None
        )
        return driver.run_tracks(
            store,
            args.tracks,
            provider=args.provider or cfg.get("provider", "auto"),
            model=args.model,
            effort=args.effort,
            mode=args.mode,
            launcher=args.launcher or cfg.get("launcher", "auto"),
            endpoint=args.endpoint or cfg.get("endpoint", "done"),
            jobs=args.jobs,
            dry_run=args.dry_run,
            auto_approve=args.auto_approve,
            command_template=tpl,
        )

    if cmd == "status":
        return store.status_summary(args.track)

    if cmd in ("pause", "resume", "cancel"):
        return store.control(args.track, cmd)

    if cmd == "decide":
        return store.open_decision(args.track, args.question, options=args.option)

    if cmd == "answer":
        return store.answer_decision(args.decision, args.text)

    if cmd == "watches":
        return {"items": store.watches(status=args.status)}

    if cmd == "watch-add":
        return store.add_watch(
            args.observation,
            args.reason,
            args.trigger,
            args.next_action,
            track=args.track,
            area=args.area,
        )

    if cmd == "watch-dispose":
        return store.dispose_watch(args.watch, args.status, args.evidence, target=args.target)

    if cmd == "doctor":
        repo = Path(store.config()["repo"]) if store.is_initialized() else Path.cwd()
        git_ver = git_ops.run_cmd(["git", "--version"], check=False).stdout.strip()
        orca_info = worktrees.detect_orca(repo)
        return {
            "version": VERSION,
            "git": git_ver,
            "githubCli": git_ops.gh_available(),
            "orca": orca_info,
            "providers": providers.detect_providers(),
            "compatibility": project_compatibility(store.path),
        }

    if cmd == "serve":
        web.serve(store, port=args.port)
        return None

    if cmd == "install-skills":
        cfg = store.config() if store.is_initialized() else {}
        repo = Path(cfg.get("repo") or Path.cwd()).resolve()
        language = cfg.get("language", "en")
        targets = skills_mgr.target_dirs_for_agent(repo, args.agent, args.target)
        results = [
            skills_mgr.install_skills(
                target=t, state=store.path, language=language, aliases=args.alias
            )
            for t in targets
        ]
        return results[0] if len(results) == 1 else {"installations": results}

    if cmd == "update-skills":
        return skills_mgr.update_skills(
            target=args.target, dry_run=args.dry_run, rollback=args.rollback
        )

    if cmd == "compatibility":
        result = {
            "contracts": CONTRACTS,
            "engine": VERSION,
            "project": project_compatibility(store.path),
        }
        if args.target:
            result["skills"] = skills_mgr.inspect_skills(args.target)
        return result

    if cmd == "diagnose-versions":
        return upgrade.diagnose_versions(wheel=args.wheel)

    if cmd == "upgrade":
        return upgrade.upgrade_engine(
            wheel=args.wheel, dry_run=args.dry_run, rollback=args.rollback
        )

    raise ValueError(f"Unknown command: {cmd}")


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        output = _dispatch(args)
    except (
        Conflict,
        CompatibilityError,
        ValueError,
        KeyError,
        RuntimeError,
        git_ops.GitError,
    ) as error:
        print(json.dumps({"error": str(error)}, ensure_ascii=False), file=sys.stderr)
        return 1
    if output is not None:
        print(json.dumps(output, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


def trackrun(argv: list[str] | None = None) -> int:
    """Direct entrypoint alias for `todo-flow trackrun`."""
    parser = argparse.ArgumentParser(
        prog="trackrun",
        description="Execute selected TODO Flow tracks in parallel via next_action()",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {VERSION}")
    parser.add_argument("--state", default="todo", help="Project state directory (default: todo)")
    _add_trackrun_args(parser)
    args = parser.parse_args(argv)
    args.command = "trackrun"
    try:
        output = _dispatch(args)
    except (
        Conflict,
        CompatibilityError,
        ValueError,
        KeyError,
        RuntimeError,
        git_ops.GitError,
    ) as error:
        print(json.dumps({"error": str(error)}, ensure_ascii=False), file=sys.stderr)
        return 1
    if output is not None:
        print(json.dumps(output, ensure_ascii=False, indent=2, sort_keys=True))
    return 0
