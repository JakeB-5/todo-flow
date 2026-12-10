"""Manifest-based skill installation, coexistence aliases, three-way updates, and rollback."""

import hashlib
import json
from pathlib import Path
import re
import shutil
import time
import uuid

from .providers import PROVIDERS
from .release import CONTRACTS, SKILL_PROTOCOL, VERSION
from .store import Conflict, write_json_atomic

MANIFEST = ".todo-flow-install.json"
SKILL_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")


def bundle_dir() -> Path:
    packaged = Path(__file__).with_name("skills")
    return packaged if packaged.exists() else Path(__file__).resolve().parents[2] / "skills"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def safe_path(root: Path, relative: str) -> Path:
    rel = Path(relative)
    if rel.is_absolute() or ".." in rel.parts or str(rel) in ("", "."):
        raise ValueError(f"Invalid managed skill path: {relative!r}")
    target = root / rel
    for part in [target, *target.parents]:
        if part == root.parent:
            break
        if part.is_symlink():
            raise ValueError(f"Symlink not permitted in managed skill path: {target}")
    return target


def bundled_payloads(source: Path | None = None) -> dict[str, dict[str, bytes]]:
    root = Path(source or bundle_dir())
    result: dict[str, dict[str, bytes]] = {}
    for folder in sorted(root.iterdir()):
        if not folder.is_dir() or not (folder / "SKILL.md").is_file():
            continue
        if not SKILL_NAME_RE.fullmatch(folder.name):
            raise ValueError(f"Invalid bundled skill folder name: {folder.name!r}")
        result[folder.name] = {
            str(file.relative_to(folder)): file.read_bytes()
            for file in sorted(folder.rglob("*"))
            if file.is_file() and str(file.relative_to(folder)) not in (MANIFEST, "project.json")
        }
    if not result:
        raise ValueError("No bundled skills found")
    return result


def parse_aliases(values: list[str] | None) -> dict[str, str]:
    aliases: dict[str, str] = {}
    for raw in values or []:
        role, sep, alias = raw.partition("=")
        if not sep or not SKILL_NAME_RE.fullmatch(role) or not SKILL_NAME_RE.fullmatch(alias):
            raise ValueError("Use --alias ROLE=NAME with lowercase alphanumeric/hyphen names")
        if role in aliases:
            raise ValueError(f"Duplicate --alias for role: {role}")
        aliases[role] = alias
    return aliases


def target_dirs_for_agent(repo: Path, agent: str | None, target: Path | str | None) -> list[Path]:
    if target is not None:
        return [Path(target).resolve()]
    if not agent or agent == "all":
        # .claude/skills for Claude Code; .agents/skills is shared by both Codex and Gemini (agy)
        return [(repo / ".claude/skills").resolve(), (repo / ".agents/skills").resolve()]
    if agent not in PROVIDERS:
        raise ValueError(f"Unknown agent '{agent}'; choose claude, codex, agy, or all")
    return [(repo / PROVIDERS[agent].skill_dir).resolve()]


def _rewrite_frontmatter_name(content: bytes, new_name: str) -> bytes:
    text = content.decode("utf-8")
    if not text.startswith("---\n"):
        return content
    head, sep, rest = text[4:].partition("\n---\n")
    if not sep:
        return content
    updated_head = re.sub(r"(?m)^name:\s*\S+\s*$", f"name: {new_name}", head, count=1)
    return ("---\n" + updated_head + "\n---\n" + rest).encode("utf-8")


def _read_manifest(skill_dir: Path) -> dict | None:
    path = skill_dir / MANIFEST
    if not path.is_file():
        return None
    record = json.loads(safe_path(skill_dir, MANIFEST).read_text(encoding="utf-8"))
    if (
        not isinstance(record, dict)
        or record.get("skill_protocol") not in CONTRACTS["skill_protocols"]
        or not isinstance(record.get("files"), dict)
    ):
        raise ValueError(f"Unsupported or invalid skill manifest in {skill_dir}")
    return record


def install_skills(
    *,
    target: Path | str,
    state: Path | str,
    language: str = "en",
    aliases: list[str] | None = None,
    source: Path | None = None,
) -> dict:
    """Install bundled V2 skills safely, refusing to clobber unmanaged same-name skills."""
    target_root = Path(target).resolve()
    target_root.mkdir(parents=True, exist_ok=True)
    alias_map = parse_aliases(aliases)
    skills = bundled_payloads(source)
    for role in alias_map:
        if role not in skills:
            raise ValueError(f"Unknown skill role in --alias: {role}")

    plan: list[tuple[str, str, dict[str, bytes]]] = []
    used_names: set[str] = set()
    for role, files in skills.items():
        installed_name = alias_map.get(role, role)
        if installed_name in used_names:
            raise ValueError(f"Duplicate target skill name: {installed_name}")
        used_names.add(installed_name)
        adjusted = dict(files)
        if installed_name != role and "SKILL.md" in adjusted:
            adjusted["SKILL.md"] = _rewrite_frontmatter_name(adjusted["SKILL.md"], installed_name)
        skill_dir = target_root / installed_name
        if skill_dir.exists() and not (skill_dir / MANIFEST).exists():
            raise Conflict(
                f"Existing unmanaged skill '{installed_name}' at {skill_dir}; "
                f"use --alias {role}=<other-name> to coexist safely."
            )
        plan.append((role, installed_name, adjusted))

    context = {
        "state": str(Path(state).resolve()),
        "language": language,
        "installedAt": time.time(),
        "engineVersion": VERSION,
    }
    installed: list[dict] = []
    for role, name, files in plan:
        skill_dir = target_root / name
        skill_dir.mkdir(parents=True, exist_ok=True)
        for rel, raw in files.items():
            dest = safe_path(skill_dir, rel)
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(raw)
        if not (skill_dir / "project.json").exists():
            write_json_atomic(skill_dir / "project.json", context)
        manifest = {
            "format": 2,
            "role": role,
            "engine_version": VERSION,
            "skill_protocol": SKILL_PROTOCOL,
            "files": {rel: sha256_bytes(raw) for rel, raw in files.items()},
        }
        write_json_atomic(skill_dir / MANIFEST, manifest)
        installed.append({"role": role, "name": name, "path": str(skill_dir)})

    return {"target": str(target_root), "engineVersion": VERSION, "installed": installed}


def update_skills(
    *,
    target: Path | str,
    dry_run: bool = False,
    rollback: str | None = None,
    source: Path | None = None,
) -> dict:
    """Three-way skill update preserving project.json and refusing local-edit conflicts."""
    target_root = Path(target).resolve()
    backups_root = target_root / ".todo-flow-backups"

    if rollback:
        backup_dir = backups_root / rollback
        if not backup_dir.is_dir():
            raise Conflict(f"Unknown skill backup: {rollback}")
        restored = []
        for folder in sorted(backup_dir.iterdir()):
            if not folder.is_dir():
                continue
            dest = target_root / folder.name
            if dest.exists():
                shutil.rmtree(dest)
            shutil.copytree(folder, dest)
            restored.append(folder.name)
        return {"target": str(target_root), "rolledBack": rollback, "restored": restored}

    skills = bundled_payloads(source)
    managed: list[tuple[Path, str, dict]] = []
    for manifest_path in sorted(target_root.glob(f"*/{MANIFEST}")):
        folder = manifest_path.parent
        rec = _read_manifest(folder)
        if rec:
            role = rec.get("role", folder.name)
            managed.append((folder, role, rec))
    if not managed:
        raise Conflict(f"No managed TODO Flow skills found in {target_root}")

    conflicts: list[str] = []
    changes: list[dict] = []
    for folder, role, rec in managed:
        if role not in skills:
            continue
        new_files = dict(skills[role])
        if folder.name != role and "SKILL.md" in new_files:
            new_files["SKILL.md"] = _rewrite_frontmatter_name(new_files["SKILL.md"], folder.name)
        baseline = rec["files"]
        for rel, base_hash in baseline.items():
            disk = safe_path(folder, rel)
            if not disk.is_file():
                conflicts.append(f"{folder.name}/{rel}: deleted locally")
                continue
            cur_hash = sha256_bytes(disk.read_bytes())
            if cur_hash != base_hash:
                conflicts.append(f"{folder.name}/{rel}: modified locally")
        for rel, new_bytes in new_files.items():
            if rel not in baseline:
                disk = safe_path(folder, rel)
                if disk.is_file() and sha256_bytes(disk.read_bytes()) != sha256_bytes(new_bytes):
                    conflicts.append(f"{folder.name}/{rel}: unmanaged file exists")
        changes.append({"folder": folder, "role": role, "files": new_files, "baseline": baseline})

    if conflicts:
        raise Conflict("Skill update aborted due to local edits:\n" + "\n".join(conflicts))

    if dry_run:
        return {
            "target": str(target_root),
            "dryRun": True,
            "skills": [item["folder"].name for item in changes],
            "engineVersion": VERSION,
        }

    backup_id = f"{int(time.time())}-{uuid.uuid4().hex[:8]}"
    backup_dir = backups_root / backup_id
    backup_dir.mkdir(parents=True, exist_ok=True)
    updated_names: list[str] = []

    for item in changes:
        folder: Path = item["folder"]
        shutil.copytree(folder, backup_dir / folder.name)
        # Remove obsolete baseline files no longer in the new bundle
        for rel in item["baseline"]:
            if rel not in item["files"]:
                old = safe_path(folder, rel)
                if old.is_file():
                    old.unlink()
        for rel, raw in item["files"].items():
            dest = safe_path(folder, rel)
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(raw)
        manifest = {
            "format": 2,
            "role": item["role"],
            "engine_version": VERSION,
            "skill_protocol": SKILL_PROTOCOL,
            "files": {rel: sha256_bytes(raw) for rel, raw in item["files"].items()},
        }
        write_json_atomic(folder / MANIFEST, manifest)
        updated_names.append(folder.name)

    return {
        "target": str(target_root),
        "updated": updated_names,
        "backup": backup_id,
        "engineVersion": VERSION,
    }


def inspect_skills(target: Path | str) -> dict:
    target_root = Path(target).resolve()
    items = []
    if target_root.is_dir():
        for manifest_path in sorted(target_root.glob(f"*/{MANIFEST}")):
            folder = manifest_path.parent
            rec = _read_manifest(folder)
            if rec:
                items.append(
                    {
                        "name": folder.name,
                        "role": rec.get("role", folder.name),
                        "engineVersion": rec.get("engine_version"),
                        "skillProtocol": rec.get("skill_protocol"),
                    }
                )
    return {"target": str(target_root), "skills": items}
