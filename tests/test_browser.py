import importlib.util
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "infra-team" / "scripts"
spec = importlib.util.spec_from_file_location("infra_team_browser", SCRIPTS / "browser.py")
browser = importlib.util.module_from_spec(spec)
spec.loader.exec_module(browser)

GOOD = """<!doctype html><html lang="en"><head><meta name="viewport" content="width=device-width"><title>List</title></head>
<body><h1>List</h1><label>Name <input id="name"></label><button id="add">Add</button><ul id="list"></ul>
<script>document.getElementById('add').onclick = () => { const li = document.createElement('li');
li.textContent = document.getElementById('name').value; document.getElementById('list').append(li); };</script></body></html>
"""
BAD = """<!doctype html><html lang="en"><head><meta name="viewport" content="width=device-width"><title>Bad</title>
<style>.f{display:flex}.w{width:600px;background:#eee}.g{color:#aaa}</style></head><body><h1>Bad</h1>
<form class="f" hidden><p>secret form</p></form><div class="w">wide</div><p class="g">grey text</p><button></button>
<img src="https://example.com/x.png" alt="x"><script>missing()</script></body></html>
"""
SERVER = """import argparse, http.server
p = argparse.ArgumentParser(); p.add_argument('--host'); p.add_argument('--port', type=int); p.add_argument('--data')
a = p.parse_args(); print('organiser key: k123', flush=True)
class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        body = b"<!doctype html><title>s</title><body><p>served</p><input aria-label='Key'><button onclick=\\"document.body.append('got '+document.querySelector('input').value)\\">Open</button>"
        self.send_response(200); self.send_header('Content-Type', 'text/html'); self.end_headers(); self.wfile.write(body)
    def log_message(self, *a): pass
http.server.HTTPServer((a.host, a.port), H).serve_forever()
"""


class FindBrowserTests(unittest.TestCase):
    def test_off_and_missing(self):
        with mock.patch.dict(os.environ, {"INFRA_TEAM_BROWSER": "off"}):
            self.assertIsNone(browser.find_browser())
        with mock.patch.object(browser, "find_browser", return_value=None):
            got = browser.look("page.html")
        self.assertFalse(got["ran"])
        self.assertTrue(got["why"])

    def test_the_check_says_when_no_browser_was_used(self):
        with tempfile.TemporaryDirectory() as folder:
            page = Path(folder) / "list.html"
            page.write_text(GOOD, encoding="utf-8")
            done = subprocess.run([sys.executable, "-B", str(SCRIPTS / "policy.py"), "built", "--lang", "ko", "--look",
                                   str(Path(folder) / "look.png"), str(page)], capture_output=True, text=True,
                                  encoding="utf-8", env=dict(os.environ, INFRA_TEAM_BROWSER="off", PYTHONUTF8="1"))
            self.assertEqual(done.returncode, 0, done.stderr)
            self.assertIn("Browser: not opened (", done.stdout)
            self.assertIn("브라우저로 열어 보지는 않았습니다.", done.stdout)


@unittest.skipIf(os.name == "nt" or not browser.find_browser(), "no browser here")
class LookTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.folder.cleanup)
        cls.path = Path(cls.folder.name)
        (cls.path / "good.html").write_text(GOOD, encoding="utf-8")
        first = browser.look(cls.path / "good.html")
        if not first["ran"]:
            raise unittest.SkipTest(f"the browser does not start here: {first['why']}")

    def test_a_sound_page_passes_its_steps_and_leaves_a_picture(self):
        got = browser.look(self.path / "good.html", picture=self.path / "look.png",
                           steps='await fill("Name", "Bori"); await click("Add"); await see("Bori");')
        self.assertEqual((got["ran"], got["errors"], got["looks"], got["stopped"]), (True, [], [], None))
        self.assertEqual((self.path / "look.png").read_bytes()[:4], b"\x89PNG")

    def test_defects_a_user_would_meet_are_named(self):
        (self.path / "bad.html").write_text(BAD, encoding="utf-8")
        got = browser.look(self.path / "bad.html", steps='await click("Nowhere")')
        self.assertIn("missing is not defined", got["errors"][0])
        said = "\n".join(got["looks"])
        for words in ("wider than a phone screen", "hidden attribute", "no name a screen reader can say", "hard to read",
                      "asks another site for something, which an offline or strict network refuses: example.com"):
            self.assertIn(words, said)
        self.assertIn("nothing visible to click: Nowhere", got["stopped"])

    def test_a_server_is_started_on_its_own_port_and_stopped(self):
        server = self.path / "list_server.py"
        server.write_text(SERVER, encoding="utf-8")
        got = browser.look(server, serve=True, steps='await fill("Key", printed.match(/key: (\\w+)/)[1]); await click("Open"); '
                                                     'await see("got k123")')
        self.assertEqual((got["ran"], got.get("stopped")), (True, None), got)
        server.write_text("import sys; sys.exit('unknown option --data')", encoding="utf-8")
        refused = browser.look(server, serve=True)
        self.assertFalse(refused["ran"])
        self.assertIn("unknown option --data", refused["why"])


if __name__ == "__main__":
    unittest.main()
