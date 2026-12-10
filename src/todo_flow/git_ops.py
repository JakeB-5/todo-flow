"""Subprocess helpers for Git and optional GitHub CLI integration."""

from pathlib import Path
import shutil
import subprocess


class GitError(RuntimeError):
    """Raised when a Git or GitHub CLI command fails."""


def run_cmd(
    argv: list[str],
    cwd: Path | str | None = None,
    *,
    check: bool = True,
    timeout: float | None = 60,
    env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(
        [str(part) for part in argv],
        cwd=str(cwd) if cwd is not None else None,
        capture_output=True,
        text=True,
        timeout=timeout,
        env=env,
    )
    if check and result.returncode != 0:
        detail = (result.stderr or result.stdout or "").strip()
        raise GitError(f"{' '.join(map(str, argv))} failed ({result.returncode}): {detail}")
    return result


def git(args: list[str], cwd: Path | str, *, check: bool = True, timeout: float = 60) -> str:
    result = run_cmd(["git", *args], cwd=cwd, check=check, timeout=timeout)
    return result.stdout.strip()


def repo_root(path: Path | str) -> Path:
    return Path(git(["rev-parse", "--show-toplevel"], path)).resolve()


def current_branch(path: Path | str) -> str:
    return git(["branch", "--show-current"], path)


def head_sha(path: Path | str, ref: str = "HEAD") -> str:
    return git(["rev-parse", f"{ref}^{{commit}}"], path)


def tree_sha(path: Path | str, ref: str = "HEAD") -> str:
    return git(["rev-parse", f"{ref}^{{tree}}"], path)


def status_porcelain(path: Path | str) -> str:
    return git(["status", "--porcelain"], path)


def is_clean(path: Path | str) -> bool:
    return status_porcelain(path) == ""


def is_ancestor(path: Path | str, ancestor: str, descendant: str) -> bool:
    proc = run_cmd(
        ["git", "merge-base", "--is-ancestor", ancestor, descendant], cwd=path, check=False
    )
    return proc.returncode == 0


def ahead_behind(path: Path | str, base_ref: str, head_ref: str = "HEAD") -> tuple[int, int]:
    """Return (behind_base, ahead_of_base) comparing base_ref...head_ref."""
    out = git(["rev-list", "--left-right", "--count", f"{base_ref}...{head_ref}"], path)
    parts = out.split()
    return int(parts[0]), int(parts[1])


def ref_exists(path: Path | str, ref: str) -> bool:
    proc = run_cmd(["git", "show-ref", "--verify", "--quiet", ref], cwd=path, check=False)
    return proc.returncode == 0


def branch_exists(path: Path | str, branch: str) -> bool:
    return ref_exists(path, f"refs/heads/{branch}")


def has_remote(path: Path | str, remote: str = "origin") -> bool:
    proc = run_cmd(["git", "remote", "get-url", remote], cwd=path, check=False)
    return proc.returncode == 0


def base_ref_for(path: Path | str, base: str, remote: str = "origin") -> str:
    remote_ref = f"refs/remotes/{remote}/{base}"
    if ref_exists(path, remote_ref):
        return f"{remote}/{base}"
    return base


def fetch_base(path: Path | str, base: str, remote: str = "origin") -> bool:
    if not has_remote(path, remote):
        return False
    proc = run_cmd(["git", "fetch", remote, base], cwd=path, check=False, timeout=60)
    return proc.returncode == 0


def pull_ff_only(path: Path | str, base: str, remote: str = "origin") -> dict:
    """Safely fast-forward primary checkout on base without forcing branch changes or stashing."""
    branch = current_branch(path)
    if branch != base:
        return {
            "synced": False,
            "blocker": f"Primary checkout is on branch '{branch or '(detached)'}', not '{base}'",
        }
    if not is_clean(path):
        return {"synced": False, "blocker": "Primary checkout has uncommitted changes"}
    if not has_remote(path, remote):
        return {
            "synced": True,
            "head": head_sha(path),
            "note": f"No '{remote}' remote configured; local '{base}' is authoritative",
        }
    if not fetch_base(path, base, remote):
        return {"synced": False, "blocker": f"Failed to fetch {remote}/{base}"}
    remote_ref = f"{remote}/{base}"
    behind, ahead = ahead_behind(path, remote_ref, "HEAD")
    # ahead_behind(remote_ref, HEAD): behind = commits in remote not in HEAD
    if behind > 0:
        proc = run_cmd(["git", "pull", "--ff-only", remote, base], cwd=path, check=False)
        if proc.returncode != 0:
            detail = (proc.stderr or proc.stdout).strip()
            return {"synced": False, "blocker": f"git pull --ff-only failed: {detail}"}
    behind_after, ahead_after = ahead_behind(path, remote_ref, "HEAD")
    return {
        "synced": behind_after == 0,
        "head": head_sha(path),
        "behind": behind_after,
        "ahead": ahead_after,
        "blocker": None if behind_after == 0 else f"Local {base} still behind {remote_ref}",
    }


def list_git_worktrees(path: Path | str) -> list[dict]:
    out = git(["worktree", "list", "--porcelain"], path)
    entries: list[dict] = []
    current: dict = {}
    for line in out.splitlines():
        if not line.strip():
            if current:
                entries.append(current)
                current = {}
            continue
        key, _, value = line.partition(" ")
        if key == "worktree":
            current["path"] = str(Path(value).resolve())
        elif key == "HEAD":
            current["head"] = value
        elif key == "branch":
            current["branch"] = value.removeprefix("refs/heads/")
        elif key in ("bare", "detached", "locked", "prunable"):
            current[key] = True
    if current:
        entries.append(current)
    return entries


def create_git_worktree(repo: Path | str, path: Path | str, branch: str, base_ref: str) -> Path:
    target = Path(path).resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    if branch_exists(repo, branch):
        git(["worktree", "add", str(target), branch], repo)
    else:
        git(["worktree", "add", "-b", branch, str(target), base_ref], repo)
    return target


def remove_git_worktree(repo: Path | str, path: Path | str, *, force: bool = False) -> None:
    args = ["worktree", "remove"]
    if force:
        args.append("--force")
    args.append(str(Path(path).resolve()))
    git(args, repo)


def diff_stat(path: Path | str, base_ref: str, head_ref: str = "HEAD") -> str:
    return git(["diff", "--stat", f"{base_ref}...{head_ref}"], path)


def gh_available() -> bool:
    return shutil.which("gh") is not None


def gh_pr_for_branch(repo_path: Path | str, branch: str, github: str | None = None) -> dict | None:
    if not gh_available():
        return None
    argv = [
        "gh",
        "pr",
        "list",
        "--head",
        branch,
        "--state",
        "all",
        "--json",
        "number,url,state,headRefOid,baseRefName,mergeable",
        "--limit",
        "1",
    ]
    if github:
        argv += ["--repo", github]
    proc = run_cmd(argv, cwd=repo_path, check=False)
    if proc.returncode != 0 or not proc.stdout.strip():
        return None
    import json

    rows = json.loads(proc.stdout)
    return rows[0] if rows else None


def gh_pr_create(
    repo_path: Path | str,
    *,
    title: str,
    body: str,
    base: str,
    head: str,
    github: str | None = None,
) -> str:
    argv = ["gh", "pr", "create", "--title", title, "--body", body, "--base", base, "--head", head]
    if github:
        argv += ["--repo", github]
    return run_cmd(argv, cwd=repo_path).stdout.strip()


def gh_pr_merge(
    repo_path: Path | str, pr: str | int, *, method: str = "merge", github: str | None = None
) -> str:
    flag = {"merge": "--merge", "squash": "--squash", "rebase": "--rebase"}.get(method, "--merge")
    argv = ["gh", "pr", "merge", str(pr), flag]
    if github:
        argv += ["--repo", github]
    return run_cmd(argv, cwd=repo_path).stdout.strip()
