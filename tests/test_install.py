from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import install


class InstallerTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve()

    def run_install(self, action, platform="claude", *args, success=True):
        result = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "install.py"), action, "--platform", platform,
             "--root", str(self.root), *args], capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 0 if success else 1, result.stdout + result.stderr)
        return result

    def test_dry_run_has_no_side_effects(self):
        self.run_install("install", "claude", "--dry-run")
        self.run_install("install", "codex", "--scope", "project", "--dry-run")
        self.assertEqual(list(self.root.iterdir()), [])

    def test_both_platforms_install_update_uninstall_and_keep_ecc(self):
        for platform, scope, config, skill, suffix in (
            ("claude", "user", ".claude", ".claude/skills/infra-team", ".md"),
            ("codex", "project", ".codex", ".agents/skills/infra-team", ".toml"),
        ):
            with self.subTest(platform=platform):
                agents = self.root / config / "agents"
                ecc = agents / f"architect{suffix}"
                ecc.parent.mkdir(parents=True)
                ecc.write_bytes(b"ecc-original")
                args = ("--scope", scope)
                self.run_install("install", platform, *args, "--core-only")
                self.assertEqual(len(list(agents.glob("infra-*"))), 6)
                self.run_install("status", platform, *args)
                self.run_install("install", platform, *args, success=False)
                self.run_install("update", platform, *args, "--with-specialists")
                self.assertEqual(len(list(agents.glob("infra-*"))), 12)
                version = self.root / config / install.MANIFEST
                state = json.loads(version.read_text())
                path = self.root / skill / "SKILL.md"
                original_bytes = path.read_bytes()
                path.write_bytes(b"older package skill")
                state["version"] = "0.9.0"
                state["files"]["skill/SKILL.md"] = hashlib.sha256(path.read_bytes()).hexdigest()
                version.write_text(json.dumps(state))
                self.run_install("update", platform, *args)
                self.assertEqual(path.read_bytes(), original_bytes)
                self.assertIn("0 changes", self.run_install("update", platform, *args).stdout)
                self.run_install("update", platform, *args, "--core-only")
                self.assertEqual(len(list(agents.glob("infra-*"))), 6)
                self.run_install("uninstall", platform, *args)
                self.assertEqual(ecc.read_bytes(), b"ecc-original")
                self.assertFalse((self.root / skill).exists())
                self.assertFalse(version.exists())

    def test_preexisting_conflicting_agent_is_never_overwritten(self):
        path = self.root / ".claude/agents/infra-principal-architect.md"
        path.parent.mkdir(parents=True)
        path.write_text("user's agent")
        self.run_install("install", success=False)
        self.assertEqual(path.read_text(), "user's agent")
        self.assertFalse((self.root / ".claude/skills/infra-team").exists())

    def test_refuses_unowned_skill_tree_even_if_empty(self):
        root = self.root / ".claude/skills/infra-team"
        root.mkdir(parents=True)
        failure = self.run_install("install", success=False)
        self.assertIn("unowned skill directory", failure.stderr)
        self.assertEqual(list(root.iterdir()), [])

    def test_refuses_modified_and_extra_files(self):
        self.run_install("install")
        path = self.root / ".claude/skills/infra-team/SKILL.md"
        original = path.read_bytes()
        path.write_bytes(b"local edit")
        self.run_install("update", success=False)
        self.run_install("uninstall", success=False)
        self.assertEqual(path.read_bytes(), b"local edit")
        path.write_bytes(original)
        extra = path.with_name("local-notes.md")
        extra.write_bytes(b"preserve")
        self.run_install("uninstall", success=False)
        self.assertEqual(extra.read_bytes(), b"preserve")

    @unittest.skipIf(os.name == "nt", "Windows redirection tested with an unprivileged junction")
    def test_refuses_symlink_parent_and_dangling_symlink_file(self):
        config = self.root / ".claude"
        dest = self.root / "external"
        dest.mkdir()
        config.symlink_to(dest, target_is_directory=True)
        self.run_install("install", success=False)
        self.assertEqual(list(dest.iterdir()), [])
        config.unlink()
        agents = config / "agents"
        agents.mkdir(parents=True)
        (agents / "infra-principal-architect.md").symlink_to(dest / "missing")
        self.run_install("install", success=False)
        self.assertEqual(list(dest.iterdir()), [])

    @unittest.skipUnless(os.name == "nt", "Windows directory junction")
    def test_refuses_windows_junction_without_touching_target(self):
        config = self.root / ".claude"
        dest = self.root / "external"
        dest.mkdir()
        subprocess.run(["cmd.exe", "/d", "/c", "mklink", "/J", str(config), str(dest)],
                       check=True, capture_output=True)
        self.addCleanup(config.rmdir)
        self.run_install("install", success=False)
        self.assertEqual(list(dest.iterdir()), [])

    def test_rollback_after_mid_transaction_error(self):
        skill = self.root / "skills" / "infra-team"
        path = skill / "SKILL.md"
        failure = skill / "fail.md"
        original_place = install.place

        def place(destination, data, expected):
            if destination == failure:
                raise PermissionError("synthetic failure")
            original_place(destination, data, expected)

        with mock.patch.object(install, "place", place):
            with self.assertRaises(PermissionError):
                install.apply([(path, None, b"new"), (failure, None, b"stop")], skill)
        self.assertFalse(skill.exists())

    def test_bad_manifest_paths_cannot_target_ecc(self):
        self.run_install("install")
        config = self.root / ".claude"
        path = config / install.MANIFEST
        state = json.loads(path.read_text())
        state["files"]["skill/../../agents/architect.md"] = "0" * 64
        path.write_text(json.dumps(state))
        self.run_install("uninstall", success=False)
        self.assertTrue((config / "skills/infra-team/SKILL.md").exists())

    def test_serializes_installers_across_processes(self):
        with install.locked(self.root / ".claude"):
            self.run_install("install", success=False)
        self.run_install("install")

    def test_rejects_windows_devices_and_case_collisions(self):
        locations = {"skill": self.root / "skill", "agent": self.root / "agents"}
        for bad in ("skill/NUL.md", "skill/references/AUX", "skill/SKILL.md."):
            with self.subTest(bad=bad), self.assertRaisesRegex(ValueError, "Unsafe manifest entry"):
                install.destination(bad, locations, "claude")
        with self.assertRaisesRegex(ValueError, "Case-insensitive path conflict"):
            install.preflight({}, {"skill/SKILL.md": b"a", "skill/skill.md": b"b"}, locations, "claude")
