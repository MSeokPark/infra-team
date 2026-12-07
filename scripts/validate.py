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


def package():
    role_names = set(policy.DESIGNERS + policy.SPECIALISTS + ("design-auditor",))
    assert set(json.loads(CATALOG.read_text(encoding="utf-8"))) == role_names, "Role catalog drift"
    skill = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    header = skill.split("---", 2)[1].strip().splitlines()
    assert header[0] == "name: infra-team" and header[1].startswith("description: "), "Skill metadata"
    assert 0 < len(header[1].removeprefix("description: ")) <= 1024 and len(header) == 2
    for document in SKILL.rglob("*.md"):
        for target in re.findall(r"\]\(([^ ):]+)\)", document.read_text(encoding="utf-8")):
            if not target.startswith("#"):
                assert (document.parent / target).exists(), f"Broken reference: {document}: {target}"
    seen = set()
    native = set()
    for path, expected in definitions():
        assert path.read_text(encoding="utf-8") == expected, f"Adapter needs regeneration: {path}"
        native.add(path)
        if path.suffix == ".toml":
            with path.open("rb") as stream:
                values = tomllib.load(stream)
            assert values["name"] == path.stem and set(values) == {
                "name", "description", "developer_instructions", "features"
            }, f"Invalid native agent fields: {path}"
            assert values["features"] and not any(values["features"].values())
    assert native == set((ROOT / "adapters").glob("*/*")), "Unexpected adapter files"
    for name in policy.PROFILE_NAMES:
        profile = policy.profile(name)
        assert profile["name"] == name
        assert set(profile["reviewers"]) <= set(policy.DESIGNERS[1:] + policy.SPECIALISTS)
        for control in profile["checks"]:
            cid = control["id"]
            assert cid.startswith("P-") and cid not in seen and control["description"]
            assert set(control["accepted"]) <= {"VERIFIED", "DOCUMENTED"} and control["accepted"]
            assert not control["test"] or "VERIFIED" in control["accepted"]
            seen.add(cid)
        for mode in policy.MODES:
            for depth in ("quick", "standard", "deep"):
                route = policy.route(mode, depth, name)
                assert all((SKILL / "templates" / filename).is_file()
                           for filename in route["templates"]), "Missing report template"
    print(f"Package verified: {len(role_names)} roles × 2 platforms, "
          f"{len(policy.PROFILE_NAMES)} profiles, {len(policy.MODES)} modes, {len(seen)} profile checks")


if __name__ == "__main__":
    if len(sys.argv) == 1 or sys.argv[1:] == ["--package"]:
        package()
    else:
        sys.exit(policy.main())
