#!/usr/bin/env python3
"""Validate the distributed files, or run the bundled decision policy."""
from __future__ import annotations

import json
import re
import sys
import tomllib

import check_doc_style
from render_adapters import CATALOG, CLAUDE_AGENTS, CODEX_AGENTS, ROOT, definitions, generated_files

SKILL = ROOT / "skills" / "infra-team"
sys.path.insert(0, str(SKILL / "scripts"))
import policy  # noqa: E402


class PackageError(Exception):
    pass


def check(condition, message="Package check failed"):
    # Explicit checks: unlike assert, these still run under python -O.
    if not condition:
        raise PackageError(message)


def frontmatter(text):
    """Parse the simple YAML front matter of SKILL.md: top-level scalars and one nested map level."""
    lines = text.splitlines()
    check(lines and lines[0] == "---" and "---" in lines[1:], "SKILL.md front matter")
    result, parent = {}, None
    for line in lines[1:lines.index("---", 1)]:
        match = re.fullmatch(r"( *)([A-Za-z][\w-]*):(?: (.*))?", line)
        check(match, f"Unsupported front matter line: {line}")
        indent, key, value = match.groups()
        value = (value or "").strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        if indent:
            check(parent is not None, f"Unexpected indentation: {line}")
            result[parent][key] = value
        elif value:
            result[key], parent = value, None
        else:
            result[key], parent = {}, key
    return result


def package():
    role_names = set(policy.ROLES)
    check(set(json.loads(CATALOG.read_text(encoding="utf-8"))) == role_names, "Role catalog drift")
    skill = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    header = frontmatter(skill)
    check(header.get("name") == "infra-team", "Skill name")
    check(0 < len(header.get("description", "")) <= 1024, "Skill description length")
    check(set(header) <= {"name", "description", "argument-hint", "effort", "metadata"},
          f"Unexpected skill frontmatter keys: {sorted(set(header) - {'name', 'description', 'argument-hint', 'effort', 'metadata'})}")
    version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
    check(re.fullmatch(r"\d+\.\d+\.\d+", version), "VERSION must be MAJOR.MINOR.PATCH")
    check(header.get("metadata", {}).get("version") == version, "SKILL.md metadata version differs from VERSION")
    plugin = json.loads((ROOT / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
    market = json.loads((ROOT / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
    check(plugin.get("name") == "infra-team" and plugin.get("version") == version, "plugin.json name or version")
    check(plugin.get("skills") == ["./skills/"], "plugin.json skills must be [\"./skills/\"]")
    check(not {"agents", "hooks", "commands"} & set(plugin), "plugin.json must rely on agents/ auto-discovery")
    entries = [entry for entry in market.get("plugins", []) if entry.get("name") == "infra-team"]
    check(len(entries) == 1 and entries[0].get("version") == version and entries[0].get("source") == "./",
          "marketplace.json entry name, version or source")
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
            check(values["features"] and not any(values["features"].values()), f"Native agent must disable every listed feature: {path}")
    check({path for path in native if path.parent in (CLAUDE_AGENTS, CODEX_AGENTS)} == generated_files(),
          "Unexpected files in agents/ or adapters/codex/")
    check(not (ROOT / "adapters" / "claude").exists(), "Claude agents belong in agents/")
    style = [f"{path.relative_to(ROOT)}:{number}: {message}" for path in check_doc_style.documents()
             for number, message in check_doc_style.violations(path.read_text(encoding="utf-8"))]
    check(not style, "Documentation style:\n" + "\n".join(style[:20]))
    for name in policy.PROFILE_NAMES:
        profile = policy.profile(name)
        check(profile["name"] == name, f"Profile {name}: name field is {profile['name']!r}")
        check(set(profile["reviewers"]) <= set(policy.DESIGNERS[1:] + policy.SPECIALISTS),
              f"Profile {name}: reviewers must be domain designers or specialists, not "
              f"{sorted(set(profile['reviewers']) - set(policy.DESIGNERS[1:] + policy.SPECIALISTS))}")
        for control in profile["checks"]:
            cid = control["id"]
            check(cid.startswith("P-") and cid not in seen and control["description"],
                  f"Profile {name}: check {cid!r} needs a unique P- ID and a description")
            check(set(control["accepted"]) <= {"VERIFIED", "DOCUMENTED"} and control["accepted"],
                  f"Profile {name}: check {cid} must accept VERIFIED and/or DOCUMENTED only")
            check(not control["test"] or "VERIFIED" in control["accepted"],
                  f"Profile {name}: check {cid} requires a test, so it must accept VERIFIED")
            seen.add(cid)
        for mode in policy.MODES:
            for depth in ("quick", "standard", "deep"):
                route = policy.route(mode, depth, name)
                check(all((SKILL / "templates" / filename).is_file()
                          for filename in route["templates"]), "Missing report template")
    print(f"Package verified: version {version}, {len(role_names)} roles × 2 platforms, "
          f"{len(policy.PROFILE_NAMES)} profiles, {len(policy.MODES)} modes, {len(seen)} profile checks")


if __name__ == "__main__":
    if len(sys.argv) == 1 or sys.argv[1:] == ["--package"]:
        try:
            package()
        except PackageError as error:
            sys.exit(f"Package check failed: {error}")
        except (OSError, ValueError, KeyError, TypeError) as error:
            # A missing file or malformed JSON/TOML is a package defect, not a crash.
            sys.exit(f"Package check failed: {type(error).__name__}: {error}")
    else:
        sys.exit(policy.main())
