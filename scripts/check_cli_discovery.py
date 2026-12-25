#!/usr/bin/env python3
"""Verify the installed skill and native role discovery without a model login."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
# Claude Code log and output strings these checks depend on. They are not a public interface:
# when a CLI release rewords one, update it here; failures print the CLI version to make that obvious.
SIGN_IN_BOUNDARY = "not logged in"
PROJECT_SKILL_LINE = ("Loaded ", "unique skills", "project: 1")
PLUGIN_AGENTS_LINE = "Loaded {count} agents from plugin infra-team"
PLUGIN_SKILL_LINE = "Loaded 1 skills from plugin infra-team"


def cli_failure(message, name="claude"):
    """Exit with the message and the CLI version, since most failures here are log wording drift."""
    try:
        version = subprocess.run([executable(name), "--version"], capture_output=True, encoding="utf-8",
                                 timeout=30, check=False).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        version = "unknown"
    raise SystemExit(f"{message}\n({name} --version: {version or 'unknown'}; see the strings at the top of "
                     f"scripts/check_cli_discovery.py)")


def executable(name):
    native = shutil.which(f"{name}.exe") if os.name == "nt" else None
    return native or shutil.which(name) or sys.exit(f"{name} CLI executable was not found on PATH")


def strings_of(value):
    """Every text in a parsed JSON value, as it reads and not as JSON escapes it."""
    if isinstance(value, str):
        return [value]
    children = value.values() if isinstance(value, dict) else value if isinstance(value, list) else ()
    return [text for child in children for text in strings_of(child)]


def check_codex(project, home, env):
    codex_home = home / ".codex"
    codex_home.mkdir()
    path = json.dumps(str(project), ensure_ascii=False)
    (codex_home / "config.toml").write_text(
        f'cli_auth_credentials_store = "file"\n[projects.{path}]\ntrust_level = "trusted"\n',
        encoding="utf-8",
    )
    env["CODEX_HOME"] = str(codex_home)
    # Adapters disable features by name; an unknown name would be silently ignored.
    sys.path.insert(0, str(ROOT / "scripts"))
    from render_adapters import CODEX_FEATURES
    listed = subprocess.run([executable("codex"), "features", "list"], cwd=project, env=env,
                            capture_output=True, encoding="utf-8", timeout=60, check=False)
    known = {line.split()[0] for line in listed.stdout.splitlines() if line.strip()}
    unknown = sorted(set(CODEX_FEATURES) - known)
    if listed.returncode or unknown:
        raise SystemExit(f"Codex does not know adapter features: {unknown or listed.stderr}")
    result = subprocess.run(
        [executable("codex"), "debug", "prompt-input", "--disable", "apps", "--disable", "plugins",
         "--disable", "hooks", "-c", "sandbox_mode=read-only", "$infra-team review --depth quick"],
        cwd=project, env=env, capture_output=True, encoding="utf-8", timeout=90, check=False,
    )
    if result.returncode:
        raise SystemExit(result.stderr or "Codex prompt preview failed")
    prompt = "\n".join(strings_of(json.loads(result.stdout)))
    roles = {path.stem for path in (ROOT / "adapters/codex").glob("*.toml")}
    missing = roles - {role for role in roles if role in prompt}
    skill = ROOT / "skills/infra-team/SKILL.md"
    description = next(line.removeprefix("description: ") for line in skill.read_text(encoding="utf-8").splitlines()
                       if line.startswith("description: "))
    if missing or description not in prompt:
        raise SystemExit(f"Native Codex roles missing: {sorted(missing)}; skill description found: {description in prompt}")
    print(f"Native Codex discovered the skill and {len(roles)} roles in an isolated project.")


def check_claude(project, home, env):
    config = home / ".claude"
    config.mkdir()
    env.update(CLAUDE_CONFIG_DIR=str(config), CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC="1")
    debug = home / "claude-discovery.log"
    result = subprocess.run(
        [executable("claude"), "--print", "--agent", "infra-design-auditor", "--permission-mode", "plan",
         "--strict-mcp-config", "--debug-file", str(debug), "--tools", "Agent,Read,Grep,Glob",
         "--", "/infra-team review --depth quick"],
        cwd=project, env=env, capture_output=True, encoding="utf-8", timeout=90, check=False,
    )
    output = result.stdout + result.stderr
    if SIGN_IN_BOUNDARY not in output.lower() or "not found" in output.lower():
        cli_failure(output or "Claude startup did not reach the expected sign-in boundary")
    logs = debug.read_text(encoding="utf-8")
    if not any(all(part in line for part in PROJECT_SKILL_LINE) for line in logs.splitlines()):
        cli_failure("Claude did not discover the isolated project skill")
    print("Native Claude Code discovered the project skill and the named auditor before sign-in.")


def check_claude_plugin(project, home, env):
    """Load this checkout as a plugin, with no script install, and confirm its agents and skill load."""
    config = home / ".claude"
    config.mkdir()
    env.update(CLAUDE_CONFIG_DIR=str(config), CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC="1")
    roles = json.loads((ROOT / "skills/infra-team/references/roles.json").read_text(encoding="utf-8"))
    debug = home / "claude-plugin-discovery.log"
    result = subprocess.run(
        [executable("claude"), "--print", "--plugin-dir", str(ROOT), "--strict-mcp-config",
         "--debug-file", str(debug), "--tools", "Agent,Read,Grep,Glob", "--", "/infra-team review --depth quick"],
        cwd=project, env=env, capture_output=True, encoding="utf-8", timeout=90, check=False,
    )
    output = result.stdout + result.stderr
    if SIGN_IN_BOUNDARY not in output.lower():
        cli_failure(output or "Claude startup did not reach the expected sign-in boundary")
    logs = debug.read_text(encoding="utf-8")
    expected = (PLUGIN_AGENTS_LINE.format(count=len(roles)), PLUGIN_SKILL_LINE)
    missing = [line for line in expected if line not in logs]
    if missing:
        cli_failure(f"Claude did not load the plugin as expected: {missing}")
    print(f"Claude Code loaded the plugin's skill and {len(roles)} agents from --plugin-dir before sign-in.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("platform", choices=("codex", "claude", "claude-plugin"))
    args = parser.parse_args()
    with TemporaryDirectory(prefix="infra team discovery ") as directory:
        root = Path(directory).resolve()
        project, home = root / "project", root / "home"
        project.mkdir()
        home.mkdir()
        env = {key: value for key, value in os.environ.items()
               if not key.startswith(("ANTHROPIC_", "CLAUDE_CODE_", "OPENAI_", "CODEX_API_KEY"))}
        env.update(HOME=str(home), USERPROFILE=str(home), PYTHONUTF8="1")
        subprocess.run(["git", "-C", project, "init", "--quiet"], env=env, check=True)
        if args.platform == "claude-plugin":
            check_claude_plugin(project, home, env)
            return
        subprocess.run([sys.executable, ROOT / "scripts/install.py", "install", "--platform", args.platform,
                        "--scope", "project", "--root", project], env=env, check=True,
                       stdout=subprocess.DEVNULL)
        if args.platform == "codex":
            check_codex(project, home, env)
        else:
            check_claude(project, home, env)


if __name__ == "__main__":
    main()
