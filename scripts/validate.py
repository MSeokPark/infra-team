#!/usr/bin/env python3
"""Validate the distributed files, or run the bundled decision policy."""
from __future__ import annotations

import json
import re
import sys
import tomllib

from render_adapters import CATALOG, ROOT, definitions

SKILL = ROOT / "skills" / "infra-team"
sys.path.insert(0, str(SKILL / "scripts"))
import policy  # noqa: E402


class PackageError(Exception):
    pass


def check(condition, message="Package check failed"):
    # Explicit checks: unlike assert, these still run under python -O.
    if not condition:
        raise PackageError(message)


def package():
    role_names = set(policy.DESIGNERS + policy.SPECIALISTS + ("design-auditor",))
    check(set(json.loads(CATALOG.read_text(encoding="utf-8"))) == role_names, "Role catalog drift")
    skill = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    header = skill.split("---", 2)[1].strip().splitlines()
    check(header[0] == "name: infra-team" and header[1].startswith("description: "), "Skill metadata")
    check(0 < len(header[1].removeprefix("description: ")) <= 1024, "Skill description length")
    check(len(header) == 2 or (len(header) == 3 and header[2].startswith("argument-hint: ")),
          "Unexpected skill frontmatter keys")
    documents = [*SKILL.rglob("*.md"), *ROOT.glob("*.md"), *(ROOT / "docs").glob("*.md"),
                 *(ROOT / "evals").glob("*.md")]
    for document in documents:
        for target in re.findall(r"\]\(([^ ):]+)\)", document.read_text(encoding="utf-8")):
            if not target.startswith(("#", "http://", "https://", "mailto:")):
                check((document.parent / target).exists(), f"Broken reference: {document}: {target}")
    seen = set()
    native = set()
    for path, expected in definitions():
        check(path.is_file() and path.read_text(encoding="utf-8") == expected,
              f"Adapter needs regeneration: {path}")
        native.add(path)
        if path.suffix == ".toml":
            with path.open("rb") as stream:
                values = tomllib.load(stream)
            check(values["name"] == path.stem and set(values) == {
                "name", "description", "developer_instructions", "features"
            }, f"Invalid native agent fields: {path}")
            check(values["features"] and not any(values["features"].values()))
    check(native == set((ROOT / "adapters").glob("*/*")), "Unexpected adapter files")
    for name in policy.PROFILE_NAMES:
        profile = policy.profile(name)
        check(profile["name"] == name)
        check(set(profile["reviewers"]) <= set(policy.DESIGNERS[1:] + policy.SPECIALISTS))
        for control in profile["checks"]:
            cid = control["id"]
            check(cid.startswith("P-") and cid not in seen and control["description"])
            check(set(control["accepted"]) <= {"VERIFIED", "DOCUMENTED"} and control["accepted"])
            check(not control["test"] or "VERIFIED" in control["accepted"])
            seen.add(cid)
        for mode in policy.MODES:
            for depth in ("quick", "standard", "deep"):
                route = policy.route(mode, depth, name)
                check(all((SKILL / "templates" / filename).is_file()
                          for filename in route["templates"]), "Missing report template")
    print(f"Package verified: {len(role_names)} roles × 2 platforms, "
          f"{len(policy.PROFILE_NAMES)} profiles, {len(policy.MODES)} modes, {len(seen)} profile checks")


if __name__ == "__main__":
    if len(sys.argv) == 1 or sys.argv[1:] == ["--package"]:
        try:
            package()
        except PackageError as error:
            sys.exit(f"Package check failed: {error}")
    else:
        sys.exit(policy.main())
