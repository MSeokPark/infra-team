#!/usr/bin/env python3
"""Install, update or remove one Infra Team platform's native files."""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import os
import re
import stat
import sys
import tempfile
from pathlib import Path, PurePosixPath

if os.name == "nt":
    import msvcrt
else:
    import fcntl

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "infra-team"
sys.path.insert(0, str(SKILL / "scripts"))
import policy  # noqa: E402
MANIFEST = ".infra-team-install.json"
WINDOWS_LOCK = ".infra-team-install.lock"
# Files that hosts and tools create on their own inside an installed skill. They are never
# owned, never block update or uninstall, and are removed with the skill.
DISPOSABLE_NAMES = {".DS_Store", "Thumbs.db", "desktop.ini", "__pycache__"}
DISPOSABLE_SUFFIXES = (".pyc", ".pyo")
RESERVED_PATH_NAMES = {"CON", "PRN", "AUX", "NUL"} | {
    f"{prefix}{index}" for prefix in ("COM", "LPT") for index in range(1, 10)
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def redirected(path):
    try:
        metadata = path.lstat()
    except FileNotFoundError:
        return False
    return stat.S_ISLNK(metadata.st_mode) or bool(
        getattr(metadata, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    )


def inside(path, leaf_type):
    """Reject redirections, including Windows junctions and dangling links."""
    current = Path(path.anchor)
    for part in path.parts[1:-1]:
        current /= part
        if redirected(current) or (current.exists() and not current.is_dir()):
            raise ValueError(f"Unsafe directory component: {current}")
    if redirected(path) or (path.exists() and not leaf_type(path)):
        raise ValueError(f"Unsafe destination: {path}")
    return path


def disposable(relative):
    return any(part in DISPOSABLE_NAMES for part in relative.parts) or relative.name.endswith(DISPOSABLE_SUFFIXES)


def default_mode(directory=False):
    mask = os.umask(0)
    os.umask(mask)
    return (0o777 if directory else 0o666) & ~mask


def read_file(path):
    inside(path, Path.is_file)
    return path.read_bytes() if path.exists() else None


def targets(args):
    root = (args.root or (Path.home() if args.scope == "user" else Path.cwd())).expanduser()
    home_link = args.root is None and args.allow_symlinked_config
    root = root.resolve(strict=True)
    if not root.is_dir():
        raise ValueError(f"Root must be an existing directory: {root}")
    config_name = ".claude" if args.platform == "claude" else ".codex"
    config = root / config_name
    if args.scope == "user" and args.root is None:
        variable = "CLAUDE_CONFIG_DIR" if args.platform == "claude" else "CODEX_HOME"
        if os.environ.get(variable):
            # Resolve the user-chosen location first: system links such as macOS /tmp -> /private/tmp
            # are not redirections inside the install and must not block it.
            config = Path(os.environ[variable]).expanduser().resolve()
    if home_link and config.exists():
        # Dotfile managers often link ~/.claude or ~/.codex elsewhere in the home directory.
        resolved = config.resolve(strict=True)
        if args.scope == "user" and not resolved.is_relative_to(Path.home().resolve()):
            raise ValueError(f"Linked config must stay inside the home directory: {resolved}")
        config = resolved
    skill_parent = config if args.platform == "claude" else root / ".agents"
    return config, {"skill": skill_parent / "skills" / "infra-team", "agent": config / "agents"}


AGENT_SOURCES = {"claude": ROOT / "agents", "codex": ROOT / "adapters" / "codex"}
CORE_ROLES = policy.DESIGNERS
agent_stem = policy.agent_name


def expected_agents(core_only):
    roles = json.loads((SKILL / "references" / "roles.json").read_text(encoding="utf-8"))
    selected = [role for role in roles if not core_only or role in (*CORE_ROLES, policy.AUDITOR_ROLE)]
    return {agent_stem(role) for role in selected}


def plugin_installed(config):
    """True when Claude Code has infra-team installed as a plugin under this config directory."""
    registry = config / "plugins" / "installed_plugins.json"
    try:
        plugins = json.loads(registry.read_text(encoding="utf-8")).get("plugins", {})
    except (OSError, ValueError, AttributeError):
        return False
    return any(isinstance(key, str) and key.split("@", 1)[0] == "infra-team" for key in plugins)


def inventory(platform, core_only):
    result = {}
    for path in sorted(SKILL.rglob("*")):
        relative = path.relative_to(SKILL)
        if disposable(relative):
            continue
        if redirected(path):
            raise ValueError(f"Unexpected source redirection: {path}")
        if path.is_file():
            result[f"skill/{relative.as_posix()}"] = path.read_bytes()
    if "skill/SKILL.md" not in result:
        raise ValueError("Missing source SKILL.md")
    wanted = expected_agents(core_only)
    found = set()
    for path in sorted(AGENT_SOURCES[platform].iterdir()):
        if disposable(Path(path.name)):
            continue
        if redirected(path) or not path.is_file():
            raise ValueError(f"Unexpected native agent source: {path}")
        if path.stem in wanted:
            result[f"agent/{path.name}"] = path.read_bytes()
            found.add(path.stem)
    if found != wanted:
        raise ValueError(f"Native agent sources do not match the role catalog: {sorted(wanted ^ found)}")
    return result


def destination(key, locations, platform):
    group, subpath = key.split("/", 1)
    parts = PurePosixPath(subpath).parts
    if not parts or any(
        not re.fullmatch(r"[\w.-]+", part) or part.endswith(".")
        or part.split(".")[0].upper() in RESERVED_PATH_NAMES for part in parts
    ):
        raise ValueError(f"Unsafe manifest entry: {key}")
    if group == "agent":
        suffix = "md" if platform == "claude" else "toml"
        if not re.fullmatch(rf"infra-[a-z0-9-]+\.{suffix}", subpath):
            raise ValueError(f"Outside managed agent namespace: {key}")
    elif group != "skill":
        raise ValueError(f"Unknown manifest entry: {key}")
    if "/".join(parts) != subpath:
        raise ValueError(f"Noncanonical manifest entry: {key}")
    return locations[group].joinpath(*parts)


def manifest(data, platform):
    if data is None:
        return {}
    item = json.loads(data)
    if (not isinstance(item, dict) or item.get("schema") != 1 or item.get("platform") != platform
            or not isinstance(item.get("files"), dict) or "skill/SKILL.md" not in item["files"]
            or not isinstance(item.get("version"), str)
            or type(item.get("core_only")) is not bool):
        raise ValueError("Invalid ownership manifest")
    if not all(isinstance(value, str) and re.fullmatch(r"[a-f0-9]{64}", value)
               for value in item["files"].values()):
        raise ValueError("Invalid file checksum in ownership manifest")
    return item


def skill_tree(skill):
    """Return (managed paths, disposable paths) found in an installed skill directory."""
    paths, junk = set(), set()
    if not skill.exists():
        return paths, junk
    for path in skill.rglob("*"):
        if redirected(path) or not (path.is_file() or path.is_dir()):
            raise ValueError(f"Unmanaged skill entry: {path}")
        relative = path.relative_to(skill)
        (junk if disposable(relative) else paths).add(relative)
    return paths, junk


def preflight(old, new, locations, platform, repair=False):
    skill = inside(locations["skill"], Path.is_dir)
    if skill.exists() and not old and not repair:
        raise ValueError(f"Existing unowned skill directory: {skill} (rerun install with --repair "
                         "to adopt files left by an interrupted install)")
    owned = set()
    existing = {}
    seen = set()
    for key in sorted(old.keys() | new.keys()):
        normalized = key.casefold()
        if normalized in seen:
            raise ValueError(f"Case-insensitive path conflict: {key}")
        seen.add(normalized)
        path = destination(key, locations, platform)
        before = read_file(path)
        if key in old:
            if before is None or digest(before) != old[key]:
                raise ValueError(f"Owned file is missing or modified: {path}")
            if key.startswith("skill/"):
                relative = path.relative_to(skill)
                owned.update([relative, *(parent for parent in relative.parents if parent != Path("."))])
        elif before is not None and not (repair and key in new and digest(before) == digest(new[key])):
            raise ValueError(f"Existing unowned file: {path}")
        elif before is not None and key.startswith("skill/"):
            # --repair: identical bytes to this release, left by an interrupted install.
            relative = path.relative_to(skill)
            owned.update([relative, *(parent for parent in relative.parents if parent != Path("."))])
        existing[path] = before
    managed, junk = skill_tree(skill)
    extras = managed - owned
    if extras:
        raise ValueError(f"Unowned content in skill directory: {skill / min(extras)}")
    return existing, sorted((skill / item for item in junk), key=lambda p: -len(p.parts))


def place(path, data, expected):
    if read_file(path) != expected:
        raise ValueError(f"Destination changed during operation: {path}")
    if data is None:
        path.unlink()
        return
    path.parent.mkdir(mode=default_mode(directory=True), parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".infra-team-", delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        if expected is None and os.name == "nt":
            # Windows rename fails if the destination already exists.
            os.rename(temporary, path)
        elif expected is None:
            os.chmod(temporary, default_mode())
            os.link(temporary, path)
        else:
            os.chmod(temporary, stat.S_IMODE(path.stat().st_mode))
            os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def prune(skill, paths):
    parents = {skill}
    for path in paths:
        if path.is_relative_to(skill):
            parents.update(parent for parent in path.parents if parent.is_relative_to(skill))
    for parent in sorted(parents, key=lambda path: -len(path.parts)):
        if inside(parent, Path.is_dir).is_dir() and not any(parent.iterdir()):
            parent.rmdir()


def discard(junk):
    for path in junk:
        if redirected(path):
            raise ValueError(f"Unmanaged skill entry: {path}")
        if path.is_dir():
            if not any(path.iterdir()):
                path.rmdir()
        elif path.exists():
            path.unlink()


def apply(changes, skill):
    applied = []
    try:
        for path, before, after in changes:
            place(path, after, before)
            applied.append((path, before, after))
        prune(skill, [path for path, _, _ in changes])
    except BaseException:
        errors = []
        for path, before, after in reversed(applied):
            try:
                place(path, before, after)
            except (OSError, ValueError) as error:
                errors.append(str(error))
        try:
            prune(skill, [path for path, _, _ in changes])
        except (OSError, ValueError) as error:
            errors.append(str(error))
        if errors:
            raise ValueError("Rollback incomplete: " + "; ".join(errors)) from None
        raise


@contextlib.contextmanager
def locked(config):
    inside(config, Path.is_dir).mkdir(parents=True, exist_ok=True)
    if os.name == "nt":
        # Retain the lock pathname so another process cannot acquire a replacement
        # file while a previous installer still holds an open handle to this one.
        path = inside(config / WINDOWS_LOCK, Path.is_file)
        descriptor = os.open(path, os.O_CREAT | os.O_RDWR | os.O_BINARY, 0o600)
        try:
            msvcrt.locking(descriptor, msvcrt.LK_NBLCK, 1)
            yield
        finally:
            os.close(descriptor)
        return
    descriptor = os.open(config, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield
    finally:
        os.close(descriptor)


def run(args, config, locations):
    file = config / MANIFEST
    previous = read_file(file)
    metadata = manifest(previous, args.platform)
    old = metadata.get("files", {})
    if args.action == "install" and previous is not None:
        raise ValueError("Already installed. Use status or update.")
    if args.action in ("update", "uninstall") and previous is None:
        raise ValueError("No owned installation at this scope.")
    if args.action == "status":
        if previous is None:
            print(f"{args.platform}: not installed ({config})")
            return
        preflight(old, {}, locations, args.platform)
        print(f"{args.platform}: {metadata['version']} verified ({len(old)} files, {config})")
        print(f"Specialists: {'off' if metadata['core_only'] else 'on'}")
        return

    if args.platform == "claude" and args.action in ("install", "update") and plugin_installed(config):
        raise ValueError("infra-team is installed as a Claude Code plugin at this config directory. "
                         "Use one install method: run '/plugin uninstall infra-team' first, "
                         "or keep the plugin and skip this script.")
    core_only = args.core_only if args.core_only is not None else metadata.get("core_only", False)
    new = inventory(args.platform, core_only) if args.action != "uninstall" else {}
    repair = args.action == "install" and args.repair
    existing, junk = preflight(old, new, locations, args.platform, repair)
    next_data = {destination(key, locations, args.platform): value for key, value in new.items()}
    changes = [(path, before, next_data.get(path)) for path, before in existing.items()
               if before != next_data.get(path)]
    next_manifest = None
    if new:
        next_manifest = (json.dumps({
            "schema": 1, "platform": args.platform, "version": (ROOT / "VERSION").read_text(encoding="utf-8").strip(),
            "core_only": core_only, "files": {key: digest(data) for key, data in new.items()},
        }, sort_keys=True, indent=2) + "\n").encode()
    if previous != next_manifest:
        changes.append((file, previous, next_manifest))
    for path, before, after in changes:
        operation = "remove" if after is None else "add" if before is None else "replace"
        print(f"{operation:7} {path}")
    for path in junk:
        print(f"{'discard':7} {path}")
    if not args.dry_run:
        # Host-generated caches are not owned; drop them so stale bytecode and empty
        # directories never outlive the files they belong to. This runs before apply on purpose:
        # apply removes emptied skill directories, which a leftover __pycache__ would keep alive.
        discard(junk)
        apply(changes, locations["skill"])
    print(f"{args.platform}: {args.action} {'preview' if args.dry_run else 'complete'} "
          f"({len(changes)} changes)")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("install", "update", "uninstall", "status"))
    parser.add_argument("--platform", choices=("claude", "codex"), required=True)
    parser.add_argument("--scope", choices=("user", "project"), default="user")
    parser.add_argument("--root", type=Path, help="Existing home/project root override for an isolated install")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--repair", action="store_true",
                        help="install: adopt files identical to this release left by an interrupted install")
    parser.add_argument("--allow-symlinked-config", action="store_true",
                        help="Follow a linked ~/.claude or ~/.codex that resolves inside the home directory")
    agents = parser.add_mutually_exclusive_group()
    agents.add_argument("--core-only", dest="core_only", action="store_true")
    agents.add_argument("--with-specialists", dest="core_only", action="store_false")
    parser.set_defaults(core_only=None)
    args = parser.parse_args()
    if args.repair and args.action != "install":
        parser.error("--repair only applies to install.")
    if args.core_only is not None and args.action not in ("install", "update"):
        parser.error("Agent selection only applies to install and update.")
    try:
        config, locations = targets(args)
        if args.dry_run or args.action == "status":
            run(args, config, locations)
        else:
            with locked(config):
                run(args, config, locations)
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.exit(1, f"Infra Team: {error}\n")


if __name__ == "__main__":
    main()
