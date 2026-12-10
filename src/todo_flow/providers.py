"""First-class coding agent providers: Claude Code, Codex, Gemini Antigravity (agy), and custom."""

import json
from dataclasses import dataclass
from pathlib import Path
import shlex
import shutil


@dataclass(frozen=True)
class ProviderSpec:
    name: str
    binary: str
    display_name: str
    skill_dir: str
    orca_agent_id: str | None


PROVIDERS: dict[str, ProviderSpec] = {
    "claude": ProviderSpec(
        name="claude",
        binary="claude",
        display_name="Claude Code",
        skill_dir=".claude/skills",
        orca_agent_id="claude",
    ),
    "codex": ProviderSpec(
        name="codex",
        binary="codex",
        display_name="Codex",
        skill_dir=".agents/skills",
        orca_agent_id="codex",
    ),
    "agy": ProviderSpec(
        name="agy",
        binary="agy",
        display_name="Gemini Antigravity (agy)",
        skill_dir=".agents/skills",
        orca_agent_id=None,  # Launched via `orca terminal create --command "agy -i ..."`
    ),
}

PROVIDER_ORDER = ("claude", "codex", "agy")


def detect_providers() -> dict[str, dict]:
    """Return installation availability for every supported agent CLI."""
    found: dict[str, dict] = {}
    for name in PROVIDER_ORDER:
        spec = PROVIDERS[name]
        path = shutil.which(spec.binary)
        found[name] = {
            "name": name,
            "displayName": spec.display_name,
            "binary": spec.binary,
            "installed": path is not None,
            "path": path,
            "skillDir": spec.skill_dir,
        }
    return found


def resolve_provider(requested: str = "auto", *, preferred: str | None = None) -> str:
    """Select an installed provider respecting explicit constraints."""
    if requested == "command":
        return "command"
    if requested != "auto":
        if requested not in PROVIDERS:
            raise ValueError(
                f"Unknown provider: {requested!r}; choose auto, claude, codex, agy, or command"
            )
        if shutil.which(PROVIDERS[requested].binary) is None:
            raise RuntimeError(
                f"Requested provider '{requested}' ({PROVIDERS[requested].binary}) is not installed on PATH"
            )
        return requested

    candidates = []
    if preferred in PROVIDERS:
        candidates.append(preferred)
    for name in PROVIDER_ORDER:
        if name not in candidates:
            candidates.append(name)
    for name in candidates:
        if shutil.which(PROVIDERS[name].binary) is not None:
            return name
    raise RuntimeError(
        "No supported coding agent CLI found on PATH (checked: claude, codex, agy). "
        "Install one or specify --provider command."
    )


def build_interactive_argv(
    provider: str,
    prompt: str,
    *,
    model: str | None = None,
    effort: str | None = None,
    mode: str | None = None,
    command_template: list[str] | None = None,
) -> list[str]:
    """Build an interactive terminal argv for a native coding agent session."""
    if provider == "command":
        if not command_template:
            raise ValueError("Custom provider 'command' requires a command template")
        return [part.replace("{prompt}", prompt) for part in command_template]

    if provider == "claude":
        argv = ["claude"]
        if model:
            argv += ["--model", model]
        if effort:
            argv += ["--effort", effort]
        argv.append(prompt)
        return argv

    if provider == "codex":
        argv = ["codex"]
        if model:
            argv += ["--model", model]
        if effort:
            argv += ["-c", f'model_reasoning_effort="{effort}"']
        argv.append(prompt)
        return argv

    if provider == "agy":
        argv = ["agy"]
        if model:
            argv += ["--model", model]
        if effort:
            argv += ["--effort", effort]
        if mode:
            argv += ["--mode", mode]
        argv += ["-i", prompt]
        return argv

    raise ValueError(f"Unsupported provider: {provider!r}")


def build_headless_argv(
    provider: str,
    prompt: str,
    *,
    model: str | None = None,
    effort: str | None = None,
    mode: str | None = None,
    add_dirs: list[Path | str] | None = None,
    read_only: bool = False,
    auto_approve: bool = False,
    command_template: list[str] | None = None,
) -> list[str]:
    """Build a non-interactive fallback argv when interactive Orca sessions are unavailable."""
    if provider == "command":
        if not command_template:
            raise ValueError("Custom provider 'command' requires a command template")
        return [part.replace("{prompt}", prompt) for part in command_template]

    extra_dirs = [str(Path(d).resolve()) for d in (add_dirs or [])]

    if provider == "claude":
        argv = ["claude", "-p", prompt]
        if model:
            argv += ["--model", model]
        if effort:
            argv += ["--effort", effort]
        if read_only:
            argv += [
                "--disallowedTools",
                "Edit",
                "Write",
                "--allowedTools",
                "Read",
                "Grep",
                "Glob",
                "Bash(git diff*)",
                "Bash(git log*)",
                "Bash(git show*)",
                "Bash(git status*)",
                "Bash(git rev-parse*)",
                "Bash(todo-flow *)",
            ]
        elif auto_approve:
            argv.append("--dangerously-skip-permissions")
        else:
            perm = mode or "acceptEdits"
            if perm:
                argv += ["--permission-mode", perm]
        for directory in extra_dirs:
            argv += ["--add-dir", directory]
        return argv

    if provider == "codex":
        argv = ["codex", "exec"]
        if model:
            argv += ["--model", model]
        if effort:
            argv += ["-c", f'model_reasoning_effort="{effort}"']
        if auto_approve and not read_only:
            argv.append("--full-auto")
        argv.append(prompt)
        return argv

    if provider == "agy":
        argv = ["agy", "-p", prompt, "--output-format", "text"]
        if model:
            argv += ["--model", model]
        if effort:
            argv += ["--effort", effort]
        if auto_approve and not read_only:
            argv.append("--dangerously-skip-permissions")
        else:
            argv += ["--mode", mode or "auto"]
        for directory in extra_dirs:
            argv += ["--add-dir", directory]
        return argv

    raise ValueError(f"Unsupported provider: {provider!r}")


def shell_command(argv: list[str]) -> str:
    return shlex.join(argv)


def build_worker_prompt(
    *,
    track_id: str,
    state_dir: Path,
    worktree: Path,
    action: str,
    language: str,
) -> str:
    """Path-based prompt for a direct-execution coding worker (never injects repo file bodies)."""
    doc_path = state_dir / "tracks" / track_id / "document.json"
    reviews_path = state_dir / "tracks" / track_id / "reviews.json"
    return (
        f"You are working on TODO Flow track '{track_id}' (action: {action}).\n"
        f"- Worktree: {worktree}\n"
        f"- State directory: {state_dir}\n"
        f"- Track specification: {doc_path}\n"
        f"- Review history (if any): {reviews_path}\n"
        f"- Language for reports: {language}\n\n"
        f"Instructions:\n"
        f"1. Run `todo-flow --state {shlex.quote(str(state_dir))} next --track {track_id} --json` "
        f"and read the track specification.\n"
        f"2. Work directly inside this worktree: edit files, run focused checks to verify your "
        f"changes, and commit cleanly on the track branch.\n"
        f"3. Stay strictly within the track's scope and acceptance conditions.\n"
        f"4. Run `todo-flow --state {shlex.quote(str(state_dir))} verify {track_id}` once ready.\n"
        f"5. Do not merge/land to the base branch yourself; stop cleanly once verified and ready "
        f"for independent review, or record a concrete decision wait if blocked."
    )


def build_reviewer_prompt(
    *,
    track_id: str,
    state_dir: Path,
    worktree: Path,
    head: str,
    provider: str,
    model: str | None,
    language: str,
) -> str:
    """Path-based prompt for an independent read-only exact-HEAD reviewer session."""
    doc_path = state_dir / "tracks" / track_id / "document.json"
    verify_path = state_dir / "tracks" / track_id / "verification.json"
    reviewer_json = json.dumps(
        {"provider": provider, "model": model, "independent": True}, ensure_ascii=False
    )
    return (
        f"You are an independent reviewer for TODO Flow track '{track_id}'.\n"
        f"- Worktree (read-only review; do not edit code): {worktree}\n"
        f"- Exact candidate HEAD: {head}\n"
        f"- Track specification: {doc_path}\n"
        f"- Verification receipt: {verify_path}\n"
        f"- Language for summaries: {language}\n\n"
        f"Instructions:\n"
        f"1. Inspect the exact diff against the base branch, every acceptance condition ID, and "
        f"the verification receipt.\n"
        f"2. Submit a valid JSON review object via stdin (do not create or edit any files):\n"
        f"   todo-flow --state {shlex.quote(str(state_dir))} record-review {track_id} --stdin <<'EOF'\n"
        f"   {{\n"
        f'     "head": "{head}",\n'
        f'     "documentRevision": 1,\n'
        f'     "verdict": "met",\n'
        f'     "summary": "...",\n'
        f'     "counts": {{"p0": 0, "p1": 0, "p2": 0, "p3": 0}},\n'
        f'     "conditions": [{{"id": "...", "verdict": "met", "evidence": "..."}}],\n'
        f'     "findings": [],\n'
        f'     "reviewer": {reviewer_json}\n'
        f"   }}\n"
        f"   EOF\n"
        f"   (Use the actual documentRevision from document.json, verdict in met|unmet|cannot-assess, "
        f"and every registered condition ID.)\n"
        f"3. Never modify repository files or push commits during review."
    )
