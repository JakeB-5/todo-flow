"""Versioned compatibility contracts; package versions do not imply silent state migrations."""

from importlib.metadata import PackageNotFoundError, version
import json
from pathlib import Path
import re

try:
    VERSION = version("todo-flow")
except PackageNotFoundError:
    VERSION = "2.0.0"

CONTRACTS = json.loads(Path(__file__).with_name("release.json").read_text(encoding="utf-8"))
STATE_FORMAT = 2
CONFIG_FORMAT = 2
WORKER_PROTOCOL = 3
SKILL_PROTOCOL = 2


class CompatibilityError(RuntimeError):
    """Raised when on-disk state or config format is incompatible with this engine."""


def release_number(value: str) -> tuple[int, int, int]:
    if not isinstance(value, str) or not re.fullmatch(r"\d+\.\d+\.\d+", value):
        raise ValueError("Expected a major.minor.patch version string")
    return tuple(int(part) for part in value.split("."))


def validate_verify_commands(commands) -> list[list[str]]:
    if commands is None:
        return []
    if isinstance(commands, list) and commands and all(isinstance(arg, str) for arg in commands):
        commands = [commands]
    if not isinstance(commands, list):
        raise ValueError("verify commands must be an argv array or array of argv arrays")
    normalized: list[list[str]] = []
    for argv in commands:
        if (
            not isinstance(argv, list)
            or not argv
            or any(not isinstance(arg, str) or not arg or "\0" in arg for arg in argv)
        ):
            raise ValueError("Each verification command must be a nonempty string argv array")
        normalized.append(list(argv))
    return normalized


def check_catalog(catalog: dict, contracts=CONTRACTS, engine_version=VERSION) -> None:
    if not isinstance(catalog, dict):
        raise CompatibilityError("Invalid state catalog")
    fmt = catalog.get("format")
    if fmt == 1:
        raise CompatibilityError(
            "Detected TODO Flow v1 state (format 1). V2 uses a redesigned direct-worker state "
            "format (format 2); preserve or archive the v1 directory and initialize a fresh v2 state."
        )
    if type(fmt) is not int or fmt not in contracts["state_formats"]:
        raise CompatibilityError(
            f"Unsupported state format: {fmt}; preserve the state and use a compatible engine"
        )
    minimum = catalog.get("min_engine_version", "2.0.0")
    if release_number(engine_version) < release_number(minimum):
        raise CompatibilityError(f"State requires TODO Flow >= {minimum}")


def check_config(config: dict, contracts=CONTRACTS, engine_version=VERSION) -> None:
    if not isinstance(config, dict):
        raise CompatibilityError("Invalid project configuration")
    for key, accepted in (
        ("schema_version", "config_formats"),
        ("worker_protocol", "worker_protocols"),
    ):
        value = config.get(key)
        if type(value) is not int or value not in contracts[accepted]:
            raise CompatibilityError(f"Unsupported project {key}: {value}")
    minimum = config.get("min_engine_version", "2.0.0")
    if release_number(engine_version) < release_number(minimum):
        raise CompatibilityError(f"Project requires TODO Flow >= {minimum}")
    validate_verify_commands(config.get("verify", []))
    max_rounds = config.get("max_review_rounds", 3)
    if type(max_rounds) is not int or max_rounds < 1:
        raise CompatibilityError("max_review_rounds must be a positive integer")


def project_compatibility(state, contracts=CONTRACTS, engine_version=VERSION) -> dict:
    state_path = Path(state).resolve()
    result = {
        "state": str(state_path),
        "engine": engine_version,
        "compatible": True,
        "initialized": False,
        "issues": [],
    }
    catalog_path = state_path / ".catalog.json"
    if not catalog_path.exists():
        if (state_path / "state.sqlite").exists():
            result["issues"].append("Legacy SQLite state detected; initialize a fresh v2 state.")
    else:
        result["initialized"] = True
        try:
            catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
            check_catalog(catalog, contracts, engine_version)
            result["stateFormat"] = catalog["format"]
            config_path = state_path / "config.json"
            if config_path.exists():
                config = json.loads(config_path.read_text(encoding="utf-8"))
                check_config(config, contracts, engine_version)
                result["configFormat"] = config.get("schema_version")
                result["workerProtocol"] = config.get("worker_protocol")
        except (CompatibilityError, ValueError, KeyError, TypeError, OSError) as error:
            result["issues"].append(str(error))
    result["compatible"] = not result["issues"]
    return result
