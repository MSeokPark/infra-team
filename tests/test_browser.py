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


KEYED = """import argparse, http.server
p = argparse.ArgumentParser(); p.add_argument('--host'); p.add_argument('--port', type=int); p.add_argument('--data')
a = p.parse_args(); print('organiser: http://192.0.2.1:%d/?key=k123' % a.port, flush=True)
PAGE = b'''<!doctype html><title>s</title><body><button onclick="done.textContent='saved'">Save</button><p id="done"></p>
<button onclick="navigator.clipboard.writeText('x')">Copy</button><script>if (location.search) document.body.insertAdjacentHTML('beforeend',
`<button onclick="try { window.URL.createObjectURL('x') } catch (e) { done.textContent = e.message }">Export</button>
<button onclick="gone()">Close day</button><button onclick="document.body.textContent=''">Delete all</button>`)</script>'''
class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200); self.send_header('Content-Type', 'text/html'); self.end_headers(); self.wfile.write(PAGE)
    def log_message(self, *a): pass
http.server.HTTPServer((a.host, a.port), H).serve_forever()
"""


# The first reply works; its message moves into the thread, which the second reply redraws, so the third line has no toast.
TWICE = """<!doctype html><html lang="en"><head><meta name="viewport" content="width=device-width"><title>Desk</title></head><body>
<h1>Desk</h1><main id="box"></main><div id="toast" role="status"></div><script>
const $ = i => document.getElementById(i), said = [];
function draw() {
  $('box').innerHTML = said.map(() => '<p>reply</p>').join('') + '<form><label>Reply <input name="text" maxlength="40"></label><button KIND>Send</button></form>';
  const form = $('box').querySelector('form'); form.onsubmit = e => e.preventDefault();
  form.querySelector('button').onclick = () => { try {
    const text = form.elements.text.value; if (!text) return; said.push(text); draw(); $('toast').textContent = 'Sent'; MOVE
  } catch (error) { REPORT } };
}
draw();</script></body></html>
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

    def test_a_mixed_colour_is_measured_too(self):
        page = GOOD.replace("</head>", "<style>button{background:color-mix(in srgb,#1f4fa3 12%,#fff)!important;color:#fff!important}</style></head>", 1)
        self.assertNotEqual(page, GOOD)
        (self.path / "mixed.html").write_text(page, encoding="utf-8")
        self.assertIn("hard to read", "\n".join(browser.look(self.path / "mixed.html")["looks"]))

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

    def test_every_control_is_pressed_as_the_organiser(self):
        server = self.path / "keyed_server.py"
        server.write_text(KEYED, encoding="utf-8")
        got = browser.look(server, serve=True)
        said = "\n".join(got["errors"])
        self.assertIn("pressing \"Export\" shows: Failed to execute 'createObjectURL'", said)
        self.assertIn('pressing "Close day" fails: ', said)
        self.assertIn("gone is not defined", said)
        self.assertEqual(len(got["errors"]), 2, said)

    def test_a_page_that_replaces_what_it_prints_with_is_seen(self):
        # 4.4.0: an invoice page passed the check with a print button that called itself until the browser gave up.
        page = self.path / "invoice.html"
        body = GOOD.replace("</script>", "\nfunction NAME() { window.print(); }\ndocument.getElementById('list').after(Object.assign(document.createElement('button'), {textContent: 'Print', onclick: () => NAME()}));"
                            "\naddEventListener('beforeprint', () => PREPARE);</script>", 1)
        page.write_text(body.replace("NAME", "print").replace("PREPARE", "0"), encoding="utf-8")
        errors = "\n".join(browser.look(page)["errors"])
        self.assertIn("the page's own print() takes the place of the browser's window.print()", errors)
        self.assertIn('pressing "Print" fails: ', errors)
        page.write_text(body.replace("NAME", "send").replace("PREPARE", "0"), encoding="utf-8")
        self.assertEqual(browser.look(page)["errors"], [])
        page.write_text(body.replace("NAME", "send").replace("PREPARE", "gone()"), encoding="utf-8")
        self.assertIn("gone is not defined", "\n".join(browser.look(page)["errors"]))

    def test_a_form_is_sent_twice_so_that_the_second_reply_is_seen_to_fail(self):
        # 4.2.0: a help desk page passed the check and failed for its user from the second reply in an open request on.
        page, moved = self.path / "desk.html", "$('box').append($('toast'));"
        page.write_text(TWICE.replace("MOVE", "").replace("REPORT", "throw error").replace("KIND", ""), encoding="utf-8")
        self.assertEqual(browser.look(page)["errors"], [])
        for report, kind in (("throw error", ""), ("console.error(error)", 'type="button"')):
            page.write_text(TWICE.replace("MOVE", moved).replace("REPORT", report).replace("KIND", kind), encoding="utf-8")
            errors = browser.look(page)["errors"]
            self.assertEqual(len(errors), 1, errors)
            self.assertIn('pressing "Send" fails: ', errors[0])
            self.assertIn("TypeError", errors[0])


if __name__ == "__main__":
    unittest.main()
