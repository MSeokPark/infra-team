#!/usr/bin/env python3
"""Verify the installed skill and native role registry without a model login."""
from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]


def main():
    codex = (shutil.which("codex.exe") if os.name == "nt" else None) or shutil.which("codex")
    if not codex:
        raise SystemExit("Codex CLI executable was not found on PATH")
    with TemporaryDirectory(prefix="infra team discovery ") as directory:
        root = Path(directory).resolve()
        project = root / "project"
        project.mkdir()
        home = root / "home"
        codex_home = home / ".codex"
        codex_home.mkdir(parents=True)
        path = json.dumps(str(project), ensure_ascii=False)
        (codex_home / "config.toml").write_text(
            f'cli_auth_credentials_store = "file"\n[projects.{path}]\ntrust_level = "trusted"\n',
            encoding="utf-8",
        )
        env = os.environ.copy()
        for key in ("OPENAI_API_KEY", "CODEX_API_KEY", "OPENAI_BASE_URL"):
            env.pop(key, None)
        env.update(HOME=str(home), USERPROFILE=str(home), CODEX_HOME=str(codex_home),
                   PYTHONUTF8="1")
        subprocess.run(["git", "-C", project, "init", "--quiet"], env=env, check=True)
        subprocess.run([sys.executable, ROOT / "scripts/install.py", "install", "--platform", "codex",
                        "--scope", "project", "--root", project], env=env, check=True,
                       stdout=subprocess.DEVNULL)
        result = subprocess.run(
            [codex, "debug", "prompt-input", "--disable", "apps", "--disable", "plugins",
             "--disable", "hooks", "-c", "sandbox_mode=read-only", "$infra-team review --depth quick"],
            cwd=project, env=env, capture_output=True, encoding="utf-8", timeout=90, check=False,
        )
        if result.returncode:
            raise SystemExit(result.stderr or "Codex prompt preview failed")
        json.loads(result.stdout)
        roles = {path.stem for path in (ROOT / "adapters/codex").glob("*.toml")}
        missing = roles - {role for role in roles if role in result.stdout}
        if missing or "Evidence-driven infrastructure planning" not in result.stdout:
            raise SystemExit(f"Native Codex skill or roles missing: {sorted(missing)}")
        print(f"Native Codex discovered the skill and {len(roles)} roles in an isolated project.")


if __name__ == "__main__":
    main()
