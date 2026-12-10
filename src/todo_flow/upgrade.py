"""Guarded local-wheel uv tool upgrades, active-runtime leases, and standalone recovery."""

import argparse
import contextlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import uuid
import zipfile

try:
    import fcntl
except ImportError:  # pragma: no cover
    fcntl = None

try:
    from .release import VERSION, release_number
except ImportError:  # Standalone recovery execution outside installed package
    VERSION = "2.0.0"

    def release_number(value: str) -> tuple[int, int, int]:
        return tuple(int(part) for part in value.split("."))


def runtime_home() -> Path:
    override = os.environ.get("TODO_FLOW_HOME")
    if override:
        return Path(override).resolve()
    return (Path.home() / ".local/state/todo-flow").resolve()


@contextlib.contextmanager
def runtime_lease(name: str = "serve"):
    """Register an active long-lived runtime (e.g., dashboard) so upgrades refuse overlap."""
    leases_dir = runtime_home() / "leases"
    leases_dir.mkdir(parents=True, exist_ok=True)
    path = leases_dir / f"{name}-{os.getpid()}-{uuid.uuid4().hex[:6]}.lock"
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(json.dumps({"pid": os.getpid(), "name": name, "at": time.time()}) + "\n")
        handle.flush()
        if fcntl is not None:
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        try:
            yield path
        finally:
            if fcntl is not None:
                fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
            with contextlib.suppress(OSError):
                path.unlink()


def active_leases() -> list[str]:
    leases_dir = runtime_home() / "leases"
    if not leases_dir.is_dir():
        return []
    live: list[str] = []
    for path in sorted(leases_dir.glob("*.lock")):
        if fcntl is None:
            continue
        try:
            with open(path, "r+", encoding="utf-8") as handle:
                try:
                    fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                    fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
                except BlockingIOError:
                    live.append(path.name)
        except OSError:
            continue
    return live


def wheel_metadata(wheel_path: Path) -> tuple[str, str]:
    with zipfile.ZipFile(wheel_path) as archive:
        for member in archive.namelist():
            if member.endswith(".dist-info/METADATA"):
                name = ver = None
                for line in archive.read(member).decode("utf-8").splitlines():
                    if line.startswith("Name: "):
                        name = line.split(": ", 1)[1].strip()
                    elif line.startswith("Version: "):
                        ver = line.split(": ", 1)[1].strip()
                if name and ver:
                    return name, ver
    raise ValueError(f"Could not read wheel metadata from {wheel_path}")


def _uv_tool_dirs() -> tuple[Path, Path]:
    tool_dir = Path(
        os.environ.get("UV_TOOL_DIR") or (Path.home() / ".local/share/uv/tools")
    ).resolve()
    bin_dir = Path(os.environ.get("UV_TOOL_BIN_DIR") or (Path.home() / ".local/bin")).resolve()
    return tool_dir, bin_dir


def _write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _restore_backup(receipt: dict) -> dict:
    backup_root = Path(receipt["backupRoot"])
    tool_dir = Path(receipt["toolDir"])
    bin_dir = Path(receipt["binDir"])
    target_tool = tool_dir / "todo-flow"
    saved_tool = backup_root / "tool-todo-flow"

    if saved_tool.is_dir():
        if target_tool.exists():
            shutil.rmtree(target_tool)
        shutil.copytree(saved_tool, target_tool, symlinks=True)

    saved_bins = backup_root / "bins"
    if saved_bins.is_dir():
        bin_dir.mkdir(parents=True, exist_ok=True)
        for entry in saved_bins.iterdir():
            dest = bin_dir / entry.name
            if dest.exists() or dest.is_symlink():
                dest.unlink()
            if entry.is_symlink():
                os.symlink(os.readlink(entry), dest)
            else:
                shutil.copy2(entry, dest)

    pending = Path(receipt["home"]) / "engine-pending.json"
    with contextlib.suppress(OSError):
        pending.unlink()
    receipt["phase"] = "rolled-back"
    _write_json(backup_root / "receipt.json", receipt)
    return {"rolledBack": receipt["id"], "restoredVersion": receipt["previousVersion"]}


def recover_pending(home_dir: Path | None = None) -> dict:
    home = (home_dir or runtime_home()).resolve()
    pending_path = home / "engine-pending.json"
    if not pending_path.is_file():
        return {"recovered": False, "reason": "No pending engine update"}
    pending = json.loads(pending_path.read_text(encoding="utf-8"))
    receipt_path = home / "engine-updates" / pending["id"] / "receipt.json"
    if not receipt_path.is_file():
        raise RuntimeError(f"Missing recovery receipt: {receipt_path}")
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    return {"recovered": True, **_restore_backup(receipt)}


def diagnose_versions(*, wheel: Path | str | None = None) -> dict:
    sources = [
        {"source": "process", "version": VERSION, "path": str(Path(__file__).resolve().parent)}
    ]
    for cmd in ("todo-flow", "trackrun"):
        exe = shutil.which(cmd)
        if exe:
            proc = subprocess.run([exe, "--version"], capture_output=True, text=True)
            ver = (
                proc.stdout.strip().split()[-1]
                if proc.returncode == 0 and proc.stdout.strip()
                else None
            )
            sources.append({"source": f"path:{cmd}", "version": ver, "path": exe})
    plan = None
    if wheel is not None:
        whl = Path(wheel).resolve()
        pkg_name, pkg_ver = wheel_metadata(whl)
        plan = {
            "wheel": str(whl),
            "package": pkg_name,
            "targetVersion": pkg_ver,
            "currentVersion": VERSION,
            "upgrade": release_number(pkg_ver) > release_number(VERSION),
        }
    return {
        "runtimeHome": str(runtime_home()),
        "sources": sources,
        "activeLeases": active_leases(),
        "plan": plan,
    }


def upgrade_engine(
    *,
    wheel: Path | str | None = None,
    dry_run: bool = False,
    rollback: str | None = None,
) -> dict:
    home = runtime_home()
    leases = active_leases()
    if leases:
        raise RuntimeError(
            f"Cannot modify engine while active runtime leases exist: {', '.join(leases)}"
        )

    if rollback:
        receipt_path = home / "engine-updates" / rollback / "receipt.json"
        if not receipt_path.is_file():
            raise RuntimeError(f"Unknown upgrade backup: {rollback}")
        receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
        return _restore_backup(receipt)

    if not wheel:
        raise ValueError("Specify --wheel PATH or --rollback BACKUP_ID")
    whl = Path(wheel).resolve()
    if not whl.is_file():
        raise ValueError(f"Wheel file not found: {whl}")
    pkg_name, target_ver = wheel_metadata(whl)
    if pkg_name != "todo-flow":
        raise ValueError(f"Expected todo-flow wheel, got {pkg_name!r}")
    release_number(target_ver)

    if dry_run:
        return {
            "dryRun": True,
            "wheel": str(whl),
            "currentVersion": VERSION,
            "version": target_ver,
        }

    tool_dir, bin_dir = _uv_tool_dirs()
    backup_id = f"{int(time.time())}-{uuid.uuid4().hex[:8]}"
    backup_root = home / "engine-updates" / backup_id
    backup_root.mkdir(parents=True, exist_ok=True)

    # Copy standalone recovery runner independent of the installed tool environment.
    shutil.copy2(Path(__file__).resolve(), backup_root / "upgrade.py")

    current_tool = tool_dir / "todo-flow"
    if current_tool.is_dir():
        shutil.copytree(current_tool, backup_root / "tool-todo-flow", symlinks=True)

    saved_bins = backup_root / "bins"
    saved_bins.mkdir(parents=True, exist_ok=True)
    for binary in ("todo-flow", "trackrun"):
        src_bin = bin_dir / binary
        if src_bin.is_symlink():
            os.symlink(os.readlink(src_bin), saved_bins / binary)
        elif src_bin.is_file():
            shutil.copy2(src_bin, saved_bins / binary)

    receipt = {
        "id": backup_id,
        "phase": "prepared",
        "home": str(home),
        "backupRoot": str(backup_root),
        "toolDir": str(tool_dir),
        "binDir": str(bin_dir),
        "python": sys.executable,
        "previousVersion": VERSION,
        "targetVersion": target_ver,
        "wheel": str(whl),
        "at": time.time(),
    }
    _write_json(backup_root / "receipt.json", receipt)
    _write_json(home / "engine-pending.json", {"id": backup_id})

    try:
        proc = subprocess.run(
            ["uv", "tool", "install", "--force", str(whl)],
            capture_output=True,
            text=True,
        )
        if proc.returncode != 0:
            raise RuntimeError((proc.stderr or proc.stdout).strip())
        verify_bin = bin_dir / "todo-flow"
        check = subprocess.run([str(verify_bin), "--version"], capture_output=True, text=True)
        if check.returncode != 0 or target_ver not in check.stdout:
            raise RuntimeError(
                (check.stderr or check.stdout or "Version verification failed").strip()
            )
    except BaseException as error:
        _restore_backup(receipt)
        raise RuntimeError(f"Upgrade failed and rolled back to {VERSION}: {error}") from error

    receipt["phase"] = "committed"
    _write_json(backup_root / "receipt.json", receipt)
    with contextlib.suppress(OSError):
        (home / "engine-pending.json").unlink()
    return {
        "upgraded": True,
        "previousVersion": VERSION,
        "version": target_ver,
        "backup": backup_id,
    }


def _standalone_main() -> int:
    parser = argparse.ArgumentParser(description="Standalone TODO Flow engine recovery runner")
    parser.add_argument("--recover", action="store_true")
    parser.add_argument("--home", type=Path)
    args = parser.parse_args()
    if args.recover:
        receipt_path = Path(__file__).resolve().with_name("receipt.json")
        if receipt_path.is_file():
            receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
            out = _restore_backup(receipt)
        else:
            out = recover_pending(args.home)
        print(json.dumps(out, indent=2))
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(_standalone_main())
