import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import update_versions


def release(name, latest, until=None, ended=False, lasting=False, since="2025-01-01"):
    return {"name": name, "label": name + " (label)", "releaseDate": since, "isLts": lasting, "isEol": ended, "eolFrom": until,
            "isMaintained": not ended, "latest": {"name": latest} if latest else None}


class VersionTableTests(unittest.TestCase):
    def test_a_line_names_the_newest_patches_and_the_newest_ended_line(self):
        product = {"name": "postgresql", "label": "PostgreSQL", "releases": [
            release("20", "20.0", since="2027-09-01"), release("19", "19.0", "2031-11-19"), release("18", "18.7", "2030-11-14"),
            release("17", "17.11", "2029-11-08"), release("14", "14.24", "2026-11-12", ended=True), release("13", "13.23", "2025-11-13", ended=True)]}
        self.assertEqual(update_versions.line(product, "2026-12-25"), "PostgreSQL 19.0 to 2031, 18.7 to 2030, not 14")

    def test_long_term_releases_come_first_where_there_are_any(self):
        product = {"name": "nodejs", "label": "Node.js", "releases": [
            release("27", "27.1.0", "2027-06-01"), release("26", "26.15.1", "2029-04-30", lasting=True),
            release("25", "25.9.0", "2026-06-01", ended=True), release("20", "20.20.0", "2026-04-30", ended=True, lasting=True)]}
        self.assertEqual(update_versions.line(product, "2026-12-25"), "Node.js 26.15.1 to 2029, not 20")

    def test_a_patch_that_does_not_belong_to_its_line_is_not_named(self):
        self.assertEqual(update_versions.version(release("2025", "10.0.26100")), "2025")
        self.assertEqual(update_versions.version(release("25", "25.0.5.1+2")), "25.0.5.1")
        self.assertEqual(update_versions.version(release("9", None)), "9")

    def test_the_plan_path_reads_the_table_and_not_the_web(self):
        skill = ROOT / "skills" / "infra-team"
        table = (skill / "references" / "versions.md").read_text(encoding="utf-8")
        self.assertRegex(table, r"Checked on 20\d\d-\d\d-\d\d ")
        self.assertLess(len(table), 3_600)
        for name in ("Ubuntu", "PostgreSQL", "MariaDB", "Kubernetes", "nginx", "Prometheus", "GitLab"):
            self.assertTrue(re.search(rf"\b{name} \d", table), name)
        self.assertIn("`base-ops.md` and `versions.md` in `<skill-dir>/references/`", (skill / "SKILL.md").read_text(encoding="utf-8"))
        plan = (skill / "references" / "plan.md").read_text(encoding="utf-8")
        self.assertIn("take versions from `versions.md`", plan)
        self.assertNotIn("at most one web search", plan)


if __name__ == "__main__":
    unittest.main()
