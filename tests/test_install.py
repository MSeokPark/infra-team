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

    def test_fresh_install_routes_and_checks_a_standalone_plan(self):
        self.run_install("install", "codex")
        self.assertFalse((self.root / ".codex/config.toml").exists())
        self.assertFalse((self.root / ".codex/plugins").exists())
        self.assertFalse((self.root / ".claude").exists())
        skill = self.root / ".agents/skills/infra-team"
        executable = [sys.executable, "-B", str(skill / "scripts/policy.py")]
        route = subprocess.run([*executable, "route", "plan", "--depth", "quick"],
                               capture_output=True, encoding="utf-8", check=True)
        selected = json.loads(route.stdout)
        self.assertEqual(selected["coordinator"], "infra-principal-architect")
        self.assertEqual(selected["parallel"], [])
        self.assertIsNone(selected["after_candidate"])
        route = subprocess.run([*executable, "route", "plan", "--depth", "deep", "--with", "database"],
                               capture_output=True, encoding="utf-8", check=True)
        selected = json.loads(route.stdout)
        self.assertEqual(selected["parallel"], [f"infra-{lens}-architect" for lens in
                                                ("platform", "network", "security", "reliability", "database")])
        self.assertEqual(selected["after_candidate"], "infra-design-auditor")

        candidate = self.root / "draft.md"
        candidate.write_bytes(b"Internal API proposal. Recovery objective: 30 minutes.")
        report = json.loads((skill / "templates/decision.json").read_text(encoding="utf-8"))
        report.update(mode="plan", depth="quick", snapshot=hashlib.sha256(candidate.read_bytes()).hexdigest())
        review = subprocess.run([*executable, "check", "-", "--profile", "default",
                                 "--candidate", str(candidate)], input=json.dumps(report),
                                capture_output=True, encoding="utf-8", check=False)
        self.assertEqual(review.returncode, 2, review.stderr + review.stdout)
        self.assertEqual(json.loads(review.stdout)["decision"], "CONDITIONAL")

    def test_both_platforms_install_update_uninstall_and_keep_other_agents(self):
        for platform, scope, config, skill, suffix in (
            ("claude", "user", ".claude", ".claude/skills/infra-team", ".md"),
            ("codex", "project", ".codex", ".agents/skills/infra-team", ".toml"),
        ):
            with self.subTest(platform=platform):
                agents = self.root / config / "agents"
                other = agents / f"architect{suffix}"
                other.parent.mkdir(parents=True)
                other.write_bytes(b"another tool's agent")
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
                self.assertEqual(other.read_bytes(), b"another tool's agent")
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

    def test_bad_manifest_paths_cannot_target_other_files(self):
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


class InstallerRecoveryTests(unittest.TestCase):
    """Regressions for the cache, interruption, permission and linked-config cases."""

    setUp = InstallerTests.setUp
    run_install = InstallerTests.run_install

    skill_rel = ".claude/skills/infra-team"

    def test_host_caches_do_not_block_update_or_uninstall(self):
        self.run_install("install")
        skill = self.root / self.skill_rel
        cache = skill / "scripts" / "__pycache__"
        cache.mkdir()
        (cache / "policy.cpython-312.pyc").write_bytes(b"bytecode")
        (skill / ".DS_Store").write_bytes(b"finder")
        self.run_install("status")
        self.run_install("update")
        self.assertFalse(cache.exists())
        (skill / ".DS_Store").write_bytes(b"finder")
        self.run_install("uninstall")
        self.assertFalse(skill.exists())

    def test_repair_adopts_files_from_an_interrupted_install(self):
        self.run_install("install")
        (self.root / ".claude" / install.MANIFEST).unlink()
        failure = self.run_install("install", success=False)
        self.assertIn("--repair", failure.stderr)
        self.run_install("install", "claude", "--repair")
        self.run_install("status")
        self.run_install("uninstall")
        self.assertFalse((self.root / self.skill_rel).exists())

    def test_repair_never_adopts_modified_files(self):
        self.run_install("install")
        (self.root / ".claude" / install.MANIFEST).unlink()
        skill_md = self.root / self.skill_rel / "SKILL.md"
        skill_md.write_bytes(b"local edit")
        self.run_install("install", "claude", "--repair", success=False)
        self.assertEqual(skill_md.read_bytes(), b"local edit")

    @unittest.skipIf(os.name == "nt", "POSIX permission bits")
    def test_new_files_are_readable_by_other_accounts(self):
        previous = os.umask(0o022)
        self.addCleanup(os.umask, previous)
        self.run_install("install")
        mode = (self.root / self.skill_rel / "SKILL.md").stat().st_mode & 0o777
        self.assertEqual(mode, 0o644)

    @unittest.skipIf(os.name == "nt", "POSIX symlinked dotfiles")
    def test_linked_home_config_requires_opt_in(self):
        dotfiles = self.root / "dotfiles" / "claude"
        dotfiles.mkdir(parents=True)
        (self.root / ".claude").symlink_to(dotfiles, target_is_directory=True)
        env = {k: v for k, v in os.environ.items() if k != "CLAUDE_CONFIG_DIR"}
        env["HOME"] = str(self.root)
        command = [sys.executable, str(ROOT / "scripts" / "install.py"), "install", "--platform", "claude"]
        refused = subprocess.run(command, capture_output=True, text=True, env=env, check=False)
        self.assertEqual(refused.returncode, 1, refused.stdout)
        self.assertEqual(list(dotfiles.iterdir()), [])
        allowed = subprocess.run([*command, "--allow-symlinked-config"], capture_output=True, text=True,
                                 env=env, check=False)
        self.assertEqual(allowed.returncode, 0, allowed.stdout + allowed.stderr)
        self.assertTrue((dotfiles / "skills" / "infra-team" / "SKILL.md").is_file())


class PluginLayoutTests(unittest.TestCase):
    setUp = InstallerTests.setUp
    run_install = InstallerTests.run_install

    def test_refuses_script_install_over_the_claude_plugin(self):
        registry = self.root / ".claude" / "plugins" / "installed_plugins.json"
        registry.parent.mkdir(parents=True)
        registry.write_text(json.dumps({"version": 2, "plugins": {"infra-team@infra-team": []}}))
        refused = self.run_install("install", "claude", success=False)
        self.assertIn("plugin", refused.stderr + refused.stdout)
        self.assertFalse((self.root / ".claude" / "skills").exists())
        # Codex has no plugin agents, so the script stays the Codex install path.
        self.run_install("install", "codex")

    def test_config_dir_behind_a_system_link_is_resolved(self):
        real = self.root / "real"
        real.mkdir()
        (self.root / "linked").symlink_to(real, target_is_directory=True)
        env = {k: v for k, v in os.environ.items() if k != "CLAUDE_CONFIG_DIR"}
        env.update(HOME=str(self.root), CLAUDE_CONFIG_DIR=str(self.root / "linked" / "config"))
        (real / "config").mkdir()
        result = subprocess.run([sys.executable, str(ROOT / "scripts" / "install.py"), "install",
                                 "--platform", "claude"], capture_output=True, text=True, env=env, check=False)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue((real / "config" / "skills" / "infra-team" / "SKILL.md").is_file())

    def test_agent_set_comes_from_the_role_catalog(self):
        roles = json.loads((ROOT / "skills/infra-team/references/roles.json").read_text(encoding="utf-8"))
        self.assertEqual(len(install.expected_agents(False)), len(roles))
        self.assertEqual(len(install.expected_agents(True)), len(install.CORE_ROLES) + 1)
        files = install.inventory("claude", False)
        self.assertEqual({key for key in files if key.startswith("agent/")},
                         {f"agent/{name}.md" for name in install.expected_agents(False)})
        self.assertFalse(any("__pycache__" in key or key.endswith(".pyc") for key in files))


class SingleSourceTests(unittest.TestCase):
    def test_role_catalog_order_and_names_come_from_policy(self):
        roles = json.loads((ROOT / "skills/infra-team/references/roles.json").read_text(encoding="utf-8"))
        self.assertEqual(tuple(roles), install.policy.ROLES)
        self.assertEqual(install.agent_stem("design-auditor"), install.policy.AUDITOR)
        self.assertEqual(install.agent_stem("gpu"), "infra-gpu-architect")

    def test_every_version_copy_matches_version_file(self):
        sys.path.insert(0, str(ROOT / "scripts"))
        import set_version
        version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
        self.assertEqual(set_version.mismatches(version), {})
        self.assertTrue(set_version.mismatches("0.0.0"))

    def test_write_updates_every_copy_or_none(self):
        import shutil
        sys.path.insert(0, str(ROOT / "scripts"))
        import set_version
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for relative in ("VERSION", "skills/infra-team/SKILL.md", ".claude-plugin/plugin.json",
                             ".claude-plugin/marketplace.json"):
                (root / relative).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(ROOT / relative, root / relative)
            paths = {"ROOT": root, "VERSION": root / "VERSION", "SKILL": root / "skills/infra-team/SKILL.md",
                     "PLUGIN": root / ".claude-plugin/plugin.json",
                     "MARKETPLACE": root / ".claude-plugin/marketplace.json"}
            with mock.patch.multiple(set_version, **paths):
                set_version.write("9.8.7")
                self.assertEqual(set_version.mismatches("9.8.7"), {})
                self.assertEqual((root / "VERSION").read_text(encoding="utf-8"), "9.8.7\n")
                (root / ".claude-plugin/marketplace.json").write_text("{broken", encoding="utf-8")
                with self.assertRaises(ValueError):
                    set_version.write("1.0.0")
                self.assertEqual((root / "VERSION").read_text(encoding="utf-8"), "9.8.7\n")
