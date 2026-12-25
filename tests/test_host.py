import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "infra-team"
SCRIPT = SKILL / "base" / "host.sh"
GUIDE = SKILL / "references" / "base-host.md"


def read(path):
    return path.read_text(encoding="utf-8")


def rules(**settings):
    """The firewall host.sh writes for these settings: its own generator, taken out of the script."""
    code = read(SCRIPT).split('WEB="$(cat "$STATE/web" 2>/dev/null || true)" python3 -I - << \'EOF\'\n')[1].split("\nEOF\n")[0]
    values = dict({"ADMIN_FROM": "", "WEB_FROM": "", "OPEN": "", "SSH": "22", "PEERS": "", "WEB": ""}, **settings)
    done = subprocess.run([sys.executable, "-I", "-c", code], env=dict(os.environ, **values), capture_output=True, text=True, encoding="utf-8")
    return done.returncode, done.stdout + done.stderr


class HostBaseTests(unittest.TestCase):
    """What can be checked without a server; scripts/try_host.py runs the base for real before a release."""

    def test_the_guide_names_what_is_there(self):
        guide, script = read(GUIDE), read(SCRIPT)
        table = guide.split("| Key | Holds |")[1].split("With `base-ops.md`")[0]
        for key in re.findall(r"`([A-Z][A-Z_]+)`", table):
            self.assertRegex(script, rf"\b{key}=", key)
        for command in re.findall(r"(?m)^- `([a-z]+)", guide):
            self.assertRegex(script, rf"(?m)^    {command}\) load; ", command)
        self.assertIn("never open it and never change it", guide)
        self.assertIn("--copy host.sh", guide)

    @unittest.skipUnless(shutil.which("bash") and sys.platform != "win32", "needs bash")
    def test_the_script_parses_and_explains_itself_in_its_first_lines(self):
        self.assertEqual(subprocess.run(["bash", "-n", str(SCRIPT)], capture_output=True, text=True).stderr, "")
        said = subprocess.run(["bash", str(SCRIPT)], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(said.returncode, 1)
        for command in ("setup", "app <address>", "key", "site <address> <port>", "status", "off"):
            self.assertIn(f"sudo bash host.sh {command}", said.stdout)

    def test_every_message_speaks_both_languages(self):
        for call in re.findall(r'(?m)(?:^\s*|\|\| |&& |; |then )(?:say|die) (".*)', read(SCRIPT).replace(" \\\n", " ")):
            self.assertRegex(call, r"[가-힣]", call)

    def test_only_ssh_is_open_until_something_is_named(self):
        code, said = rules()
        self.assertEqual(code, 0, said)
        self.assertIn("policy drop;", said)
        self.assertEqual(re.findall(r"(?m)^    (?:tcp|udp) dport (\S+) accept", said), ["22"])
        self.assertIn("ct status dnat drop", said)

    def test_a_port_docker_publishes_opens_only_when_named(self):
        said = rules(OPEN="8082 8083@10.0.0.0/8 6000-6010/udp")[1]
        self.assertIn("ct status dnat meta l4proto tcp ct original proto-dst 8082 accept", said)
        self.assertIn("ct status dnat ip saddr 10.0.0.0/8 meta l4proto tcp ct original proto-dst 8083 accept", said)
        self.assertIn("udp dport 6000-6010 accept", said)
        self.assertNotRegex(said, r"(?m)^    tcp dport 8083 accept")
        self.assertLess(said.index("proto-dst 8082 accept"), said.index("ct status dnat drop"))

    def test_web_addresses_and_ssh_open_only_to_the_networks_named(self):
        said = rules(WEB="80 443 443/udp", WEB_FROM="10.0.0.0/8 fd00::/8", ADMIN_FROM="10.0.0.5")[1]
        for line in ("ip saddr 10.0.0.0/8 tcp dport 443 accept", "ip6 saddr fd00::/8 udp dport 443 accept", "ip saddr 10.0.0.5/32 tcp dport 22 accept"):
            self.assertIn(line, said)
        self.assertNotRegex(said, r"(?m)^    tcp dport (443|22) accept")

    def test_it_never_shuts_out_the_person_who_is_connected(self):
        for peer in ("203.0.113.9:50122", "[::ffff:203.0.113.9]:50122", "[2001:db8::1%eth0]:50122"):
            code, said = rules(ADMIN_FROM="10.0.0.0/8", PEERS=peer)
            self.assertEqual((code, "you could not come back in" in said), (1, True), said)
        self.assertEqual(rules(ADMIN_FROM="10.0.0.0/8", PEERS="10.1.2.3:50122 127.0.0.1:4000 [::1]:4001")[0], 0)

    def test_a_wrong_value_is_named_and_writes_no_rule(self):
        for settings, named in (({"OPEN": "eighty"}, "eighty"), ({"OPEN": "70000"}, "70000"), ({"OPEN": "80@home"}, "home"), ({"ADMIN_FROM": "10.0.0"}, "ADMIN_FROM"),
                                ({"OPEN": "80;accept"}, "80;accept")):
            code, said = rules(**settings)
            self.assertEqual((code, named in said, "table inet" in said), (1, True, False), said)

    def test_the_check_copies_it_beside_a_product(self):
        with tempfile.TemporaryDirectory() as folder:
            settings = Path(folder) / "host.env.example"
            settings.write_text("TIMEZONE='Asia/Seoul'\n", encoding="utf-8")
            said = subprocess.run([sys.executable, "-B", str(SKILL / "scripts" / "policy.py"), "built", "--lang", "en", "--copy", "host.sh", str(settings)],
                                  capture_output=True, text=True, encoding="utf-8").stdout
            self.assertIn("Product check passed", said)
            self.assertEqual((Path(folder) / "host.sh").read_bytes(), SCRIPT.read_bytes())


if __name__ == "__main__":
    unittest.main()
