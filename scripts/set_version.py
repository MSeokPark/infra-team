#!/usr/bin/env python3
"""Keep every release version in step with VERSION.

    python3 scripts/set_version.py 1.5.0   # write 1.5.0 to VERSION and every copy
    python3 scripts/set_version.py --check # exit 1 if any copy differs from VERSION (CI)
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VERSION = ROOT / "VERSION"
SKILL = ROOT / "skills" / "infra-team" / "SKILL.md"
PLUGIN = ROOT / ".claude-plugin" / "plugin.json"
MARKETPLACE = ROOT / ".claude-plugin" / "marketplace.json"
SEMVER = re.compile(r"\d+\.\d+\.\d+")
SKILL_LINE = re.compile(r'^(  version: ")([^"]*)(")$', re.M)


def read(path):
    return path.read_text(encoding="utf-8")


def copies():
    """Every place a release version lives, other than VERSION itself."""
    skill = SKILL_LINE.search(read(SKILL))
    return {
        str(SKILL.relative_to(ROOT)): skill.group(2) if skill else None,
        str(PLUGIN.relative_to(ROOT)): json.loads(read(PLUGIN)).get("version"),
        str(MARKETPLACE.relative_to(ROOT)): [p.get("version") for p in json.loads(read(MARKETPLACE))["plugins"]],
    }


def mismatches(version):
    return {path: value for path, value in copies().items() if value not in (version, [version])}


def write(version):
    """Build every new file first, so a malformed copy stops the run before anything is written."""
    text = read(SKILL)
    if not SKILL_LINE.search(text):
        raise SystemExit(f"{SKILL}: no metadata version line")
    planned = {VERSION: version + "\n",
               SKILL: SKILL_LINE.sub(lambda m: f"{m.group(1)}{version}{m.group(3)}", text, count=1)}
    for path in (PLUGIN, MARKETPLACE):
        data = json.loads(read(path))
        for target in (data["plugins"] if path == MARKETPLACE else [data]):
            target["version"] = version
        planned[path] = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    for path, content in planned.items():
        path.write_text(content, encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("version", nargs="?", help="New version (MAJOR.MINOR.PATCH)")
    parser.add_argument("--check", action="store_true", help="Only report copies that differ from VERSION")
    args = parser.parse_args()
    if args.check == bool(args.version):
        parser.error("give either a version or --check")
    if args.version:
        if not SEMVER.fullmatch(args.version):
            parser.error(f"not MAJOR.MINOR.PATCH: {args.version}")
        write(args.version)
    version = read(VERSION).strip()
    drift = mismatches(version)
    for path, value in drift.items():
        print(f"{path}: {value!r} != VERSION {version!r}", file=sys.stderr)
    if not drift:
        print(f"All versions are {version}.")
    return 1 if drift else 0


if __name__ == "__main__":
    sys.exit(main())
