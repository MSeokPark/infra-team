import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "infra-team"
BASE = SKILL / "base"
FILES = ("ops.sh", "ops-compose.yaml", "ops-alerts.yml", "ops-dashboard.json")


def read(path):
    return path.read_text(encoding="utf-8")


class OperationsBaseTests(unittest.TestCase):
    """What can be checked without a server; scripts/try_ops.py runs the base for real before a release."""

    def test_the_guide_names_what_is_there(self):
        guide, script, compose = read(SKILL / "references" / "base-ops.md"), read(BASE / "ops.sh"), read(BASE / "ops-compose.yaml")
        self.assertIn("--copy " + ",".join(FILES), guide)
        table = guide.split("| Key | Holds |")[1].split("Beside it")[0]
        for key in re.findall(r"`([A-Z][A-Z_]+)`", table):
            if not key.startswith("AWS_"):
                self.assertRegex(script + compose, rf"\${{?!?{key}\b", key)
        for command in re.findall(r"`([a-z-]+)(?: <[^`]*)?`", guide.split("The commands, as")[1].split("\n")[0]):
            self.assertRegex(script, rf"(?m)^  (.*\| )?{command}( \|.*)?\) ", command)
        self.assertIn("never open them", guide)

    def test_a_lost_database_ends_with_the_product_running_on_the_restored_one(self):
        self.assertIn("in steps that end with the product running on it", read(SKILL / "references" / "plan.md"))
        self.assertIn("start the database alone, `restore-db`, start what uses it", read(SKILL / "references" / "base-ops.md"))
        script = read(BASE / "ops.sh")
        self.assertIn('live="$(count_db "$1" "$1")" || die "cannot look into $1, so nothing was changed', script)
        self.assertIn('[ -n "$live" ] || die', script)

    def test_the_images_are_the_versions_of_the_table(self):
        table = read(SKILL / "references" / "versions.md")
        pins = re.findall(r"\}[a-z]+/([a-z-]+):v?(\d[\d.]*)", read(BASE / "ops-compose.yaml") + read(BASE / "ops.sh"))
        self.assertEqual(len(pins), 5)
        for name, pin in pins + [("node-exporter", re.search(r"^AGENT=(\S+)", read(BASE / "ops.sh"), re.M).group(1))]:
            self.assertRegex(table.replace("_", "-").lower(), rf"\b{name} {re.escape(pin)}\b", "run scripts/try_ops.py after a change")

    def test_every_alert_speaks_both_languages_and_says_who_is_woken(self):
        alerts = re.split(r"\n      - alert: ", read(BASE / "ops-alerts.yml"))[1:]
        self.assertGreater(len(alerts), 20)
        for alert in alerts:
            self.assertRegex(alert, r"severity: (critical|warning|none)")
            self.assertRegex(alert, r'\n          en: ".+"')
            self.assertRegex(alert, r'\n          ko: ".*[가-힣].*"')

    def test_nothing_is_open_to_the_network_but_the_agent(self):
        compose = read(BASE / "ops-compose.yaml")
        self.assertEqual(compose.count("--web.listen-address=127.0.0.1:"), 3)
        self.assertIn("GF_SERVER_HTTP_ADDR: 127.0.0.1", compose)
        self.assertIn("IPAddressDeny=any", read(BASE / "ops.sh"))

    def test_the_dashboard_and_the_script_parse(self):
        self.assertEqual(json.loads(read(BASE / "ops-dashboard.json"))["uid"], "ops")
        if shutil.which("bash") and sys.platform != "win32":
            self.assertEqual(subprocess.run(["bash", "-n", str(BASE / "ops.sh")], capture_output=True, text=True).stderr, "")

    def test_the_check_copies_the_base_beside_the_design_and_never_over_a_file(self):
        with tempfile.TemporaryDirectory() as folder:
            settings = Path(folder) / "ops.env.example"
            settings.write_text("NAME='shop'\n", encoding="utf-8")
            command = [sys.executable, "-B", str(SKILL / "scripts" / "policy.py"), "built", "--lang", "en", "--copy", ",".join(FILES), str(settings)]
            said = subprocess.run(command, capture_output=True, text=True, encoding="utf-8").stdout
            self.assertIn("Product check passed", said)
            for name in FILES:
                self.assertEqual((Path(folder) / name).read_bytes(), (BASE / name).read_bytes())
            (Path(folder) / "ops.sh").write_text("mine\n", encoding="utf-8")
            said = subprocess.run(command, capture_output=True, text=True, encoding="utf-8").stdout
            self.assertIn("another file has this name", said)
            self.assertEqual(read(Path(folder) / "ops.sh"), "mine\n")


if __name__ == "__main__":
    unittest.main()
