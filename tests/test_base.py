import http.client
import importlib.util
import os
import re
import shutil
import subprocess
import sys
import tempfile
import types
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "infra-team"
BASE = SKILL / "base"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


browser = load("infra_team_browser_for_base", SKILL / "scripts" / "browser.py")


def example(reference, language, nth=0):
    """The nth example in a language, as the reference shows it: what the model copies has to work."""
    text = (SKILL / "references" / reference).read_text(encoding="utf-8")
    return re.findall(rf"```{language}\n(.*?)```", text, re.S)[nth]


@unittest.skipIf(os.name == "nt", "the example servers are stopped by a signal")
class ServerBaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.path = Path(folder.name)
        for name in ("app_base.py", "app-base.js", "app-base.css"):
            shutil.copy(BASE / name, cls.path)
        (cls.path / "loans_server.py").write_text(example("base-server.md", "python"), encoding="utf-8")
        (cls.path / "test_loans.py").write_text(example("base-server.md", "python", 1), encoding="utf-8")
        head = example("base-page.md", "html").split("<body>")[0]
        (cls.path / "loans.html").write_text(head + "<body>\n" + example("base-server.md", "html") + "</body></html>\n", encoding="utf-8")
        cls.base = load("app_base_under_test", cls.path / "app_base.py")

    def trial(self, **more):
        return self.base.Trial("loans_server.py", **{"team": "IT", **more})

    def command(self, *words):
        return subprocess.run([sys.executable, "-B", str(self.path / "loans_server.py"), *words], capture_output=True, text=True, encoding="utf-8", timeout=30)

    def test_the_test_of_the_example_passes(self):
        done = subprocess.run([sys.executable, "-B", "-m", "unittest", "test_loans.py"], cwd=self.path, capture_output=True, text=True, timeout=120)
        self.assertEqual(done.returncode, 0, done.stderr)

    def test_people_and_what_they_may_do(self):
        with self.trial() as t:
            kim = t.person("Kim", team="Sales")
            self.assertEqual(kim.get("state")[1]["me"]["team"], "Sales")
            self.assertNotIn("people", kim.get("state")[1])
            self.assertEqual(kim.get("loans.csv")[0], 403)
            stranger = t.Person(t.port)
            self.assertEqual(stranger.post("things/1/borrow")[0], 401)
            self.assertEqual(stranger.post("join", name="kim", team="X")[1]["field"], "name")
            self.assertEqual(stranger.post("join", name="Lee")[1]["field"], "team")
            code = kim.post("code")[1]["code"]
            self.assertEqual(stranger.post("link", code="AAAA-AAAA")[0], 400)
            self.assertEqual(stranger.post("link", code=code.lower())[0], 200)
            self.assertEqual(stranger.get("state")[1]["me"]["name"], "Kim")
            self.assertEqual(t.Person(t.port).post("link", code=code)[0], 400)
            number = kim.get("state")[1]["me"]["id"]
            self.assertEqual(kim.post(f"people/{number}", role="keeper")[0], 403)
            self.assertEqual(t.organiser.post(f"people/{number}", role="keeper")[0], 200)
            self.assertEqual(kim.post("things", name="Camera", stock=1)[0], 200)
            self.assertEqual(t.organiser.post(f"people/{number}", state="off")[0], 200)
            self.assertEqual(kim.post("things", name="Lens", stock=1)[0], 401)
            self.assertEqual(t.organiser.post("people/1", state="off")[0], 409)
            self.assertEqual(t.organiser.post("people/1", organiser=False)[0], 409)

    def test_a_password_confirms_the_person_and_guessing_ends(self):
        with self.trial() as t:
            kim = t.person("Kim", team="Sales")
            self.assertEqual(kim.post("password", password="short")[0], 400)
            self.assertEqual(kim.post("password", password="long enough")[0], 200)
            self.assertTrue(kim.get("state")[1]["me"]["signed"])
            other = t.Person(t.port)
            other.post("link", code=kim.post("code")[1]["code"])
            self.assertFalse(other.get("state")[1]["me"]["signed"])
            self.assertEqual(other.post("password", password="taken over")[0], 403)
            self.assertEqual(other.post("login", password="long enough")[0], 200)
            for _ in range(10):
                other.post("login", password="wrong guess")
            self.assertEqual(other.post("login", password="long enough")[0], 429)
            self.assertEqual(t.organiser.post("things", name="Tripod", stock=1)[0], 200)

    def test_what_is_sent_is_checked(self):
        with self.trial() as t:
            for sent, field in (({"name": "", "stock": 1}, "name"), ({"name": "x" * 81, "stock": 1}, "name"), ({"name": "A\ud800", "stock": 1}, "name"),
                                ({"name": "A", "stock": "many"}, "stock"), ({"name": "A", "stock": 0}, "stock"), ({"name": "A", "stock": True}, "stock"),
                                ({"name": ["A"], "stock": 1}, "name"), ({"name": "A", "stock": 1, "photo": "data:image/png;base64,AAAA"}, "photo")):
                status, got = t.organiser.post("things", **sent)
                self.assertEqual((status, got["field"]), (400, field), sent)
            picture = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
            self.assertEqual(t.organiser.post("things", name="=1+1", stock="2", photo=picture)[0], 200)
            self.assertEqual(t.organiser.get("photo/1")[1][:4], b"\x89PNG")
            self.assertEqual(t.Person(t.port).get("photo/1")[0], 401)
            t.organiser.post("things/1/borrow")
            self.assertIn("'=1+1", t.organiser.get("loans.csv")[1].decode("utf-8-sig"))
            for path, wanted in (("/healthz", 200), ("/", 200), ("/app-base.js", 200), ("/app_base.py", 404), ("/loans_server.py", 404),
                                 ("/../loans_server.py", 404), ("/api/none", 404), ("/data/loans.db", 404)):
                self.assertEqual(t.organiser.get(path)[0], wanted, path)
            ask = t.organiser.ask
            self.assertEqual(ask("POST", "things", {"name": "B", "stock": 1}, Origin="http://example.com")[0], 403)
            self.assertEqual(ask("POST", "things", {"name": "B", "stock": 1}, **{"Content-Type": "text/plain"})[0], 403)
            self.assertEqual(ask("POST", "things/1/borrow", {"x": "y" * 70000})[0], 413)
            self.assertEqual(t.organiser.get("state")[0], 200)

    def test_a_body_that_cannot_be_read_gets_an_answer(self):
        with self.trial() as t:
            for body in (b"{", b"[]", b"\xff\xfe", b"", b"[" * 50000):
                link = http.client.HTTPConnection("127.0.0.1", t.port, timeout=10)
                link.request("POST", "/api/things/1/borrow", body, {"Content-Type": "application/json", "Cookie": t.organiser.cookie})
                self.assertEqual(link.getresponse().status, 400, body[:4])
                link.close()

    def test_a_new_name_waits_for_the_organiser_where_that_is_asked(self):
        source = (self.path / "loans_server.py").read_text(encoding="utf-8")
        (self.path / "strict_server.py").write_text(source.replace("confirm=False", "confirm=True"), encoding="utf-8")
        with self.base.Trial("strict_server.py", team="IT") as t:
            t.organiser.post("things", name="Camera", stock=1)
            kim = t.person("Kim", team="Sales")
            self.assertEqual(kim.get("state")[1]["me"]["state"], "new")
            self.assertNotIn("things", kim.get("state")[1])
            self.assertEqual(kim.post("things/1/borrow")[0], 403)
            self.assertEqual(t.organiser.post(f"people/{kim.get('state')[1]['me']['id']}", state="ok")[0], 200)
            self.assertEqual(kim.post("things/1/borrow")[0], 200)

    def test_the_address_to_share_is_the_one_of_this_computer(self):
        app = self.base.App("share", "loans.html")
        server = self.base.Server(("0.0.0.0", 0), app)
        try:
            self.assertIn(self.base.lan_address(), server.share)
            self.assertIn("127.0.0.1", server.local)
        finally:
            server.server_close()

    def test_behind_a_proxy_each_visitor_has_a_limit_of_their_own(self):
        visitor = self.base.Handler.__new__(self.base.Handler)
        visitor.client_address, visitor.headers = ("127.0.0.1", 1), {"X-Forwarded-For": "6.6.6.6, 10.0.0.9"}
        for https, address in ((True, "10.0.0.9"), (False, "127.0.0.1")):
            visitor.server = types.SimpleNamespace(https=https)
            self.assertEqual(visitor.visitor(), address)

    def test_backup_restore_new_key_and_remove(self):
        with self.trial() as t:
            t.organiser.post("things", name="Camera", stock=1)
            t.organiser.post("things/1/borrow")
            data, copy = t.folder.name, str(Path(t.folder.name) / "copy.db")
            self.assertEqual(self.command("--data", data, "--backup", copy).returncode, 0)
            self.assertNotEqual(self.command("--data", data, "--backup", copy).returncode, 0)
            self.assertEqual(self.command("--data", data, "--remove", "1").returncode, 0)
            self.assertNotEqual(self.command("--data", data, "--remove", "1").returncode, 0)
            self.assertEqual(t.organiser.get("state")[1]["loans"], [])
            self.assertNotEqual(self.command("--data", data, "--restore", str(self.path / "loans.html")).returncode, 0)
            key = re.search(r"#key=(\S+)", self.command("--data", data, "--new-key").stdout)[1]
            kim = t.person("Kim", team="Sales")
            self.assertEqual(kim.post("claim", key=t.key)[0], 403)
            self.assertEqual(kim.post("claim", key=key)[0], 200)
            t.stop()
            done = self.command("--data", data, "--restore", copy)
            self.assertEqual(done.returncode, 0, done.stderr)
            t.start()
            self.assertEqual(len(t.organiser.get("state")[1]["loans"]), 1)
            self.assertEqual(len(list(Path(data).glob("loans-before-*.db"))), 1)

    def test_working_hours(self):
        at = lambda *when: int(time.mktime((*when, 0, 0, 0, 0, -1)))
        friday = at(2027, 1, 8, 17)
        self.assertEqual(self.base.work_due(friday, 4), at(2027, 1, 11, 12))
        self.assertEqual(self.base.work_due(friday, 4, holidays=("2027-01-11",)), at(2027, 1, 12, 12))
        self.assertEqual(self.base.work_due(at(2027, 1, 9, 3), 9), at(2027, 1, 11, 18))

    @unittest.skipIf(not browser.find_browser(), "no browser here")
    def test_the_page_of_the_example_in_a_browser(self):
        got = browser.look(self.path / "loans_server.py", serve=True, steps='await fill("Name", "Kim"); await fill("Team", "Sales"); await click("Start"); await see("Equipment loans");')
        if not got["ran"]:
            self.skipTest(got["why"])
        self.assertEqual((got["errors"], got["looks"], got["stopped"]), ([], [], None))


class CopyTests(unittest.TestCase):
    def built(self, folder, *more):
        page = Path(folder) / "list.html"
        page.write_text(example("base-page.md", "html"), encoding="utf-8")
        return subprocess.run([sys.executable, "-B", str(SKILL / "scripts" / "policy.py"), "built", *more, str(page)], capture_output=True, text=True,
                              encoding="utf-8", env=dict(os.environ, PYTHONUTF8="1")).stdout

    def test_the_base_is_copied_beside_the_page_and_never_over_a_file(self):
        with tempfile.TemporaryDirectory() as folder:
            said = self.built(folder, "--copy", "app-base.js,app-base.css")
            self.assertIn("Product check passed", said)
            self.assertIn("copied", said)
            self.assertEqual((Path(folder) / "app-base.js").read_bytes(), (BASE / "app-base.js").read_bytes())
            self.assertIn("app-base.js is there already", self.built(folder, "--copy", "app-base.js"))
            (Path(folder) / "app-base.js").write_text("// mine\n", encoding="utf-8")
            self.assertIn("another file has this name", self.built(folder, "--copy", "app-base.js"))
            self.assertEqual((Path(folder) / "app-base.js").read_text(encoding="utf-8"), "// mine\n")
            self.assertIn("not a file of the base", self.built(folder, "--copy", "../scripts/policy.py"))
            self.assertEqual(sorted(p.name for p in Path(folder).iterdir()), ["app-base.css", "app-base.js", "list.html"])


class PageBaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.path = Path(folder.name)
        for name in ("app-base.js", "app-base.css"):
            shutil.copy(BASE / name, cls.path)
        (cls.path / "lending.html").write_text(example("base-page.md", "html"), encoding="utf-8")

    def look(self, steps):
        if not browser.find_browser() or os.name == "nt":
            self.skipTest("no browser here")
        got = browser.look(self.path / "lending.html", steps=steps)
        if not got["ran"]:
            self.skipTest(got["why"])
        return got

    def test_the_page_of_the_example_in_a_browser(self):
        got = self.look('await click("Add the first thing"); await fill("Thing", "Drill"); await fill("Place", "Shelf"); await fill("Back on", "2020-01-02"); '
                        'await click("Save"); await see("Drill saved."); await see("Late since"); await click("Edit"); await fill("Thing", "Big drill"); await click("Save"); '
                        'await see("Big drill saved."); await click("Undo"); await see("Change undone."); await click("Delete"); await see("Drill deleted."); '
                        'await click("Settings"); await see("There is no backup yet.");')
        self.assertEqual((got["errors"], got["looks"], got["stopped"]), ([], [], None))

    def test_what_the_base_styles_can_be_read(self):
        got = self.look('document.querySelector("main").replaceChildren(button("Chosen 1", null, "main", {"aria-pressed": "true"}),'
                        'el("div", {class: "tile"}, el("span", {class: "mute"}, "Total"), el("b", {}, "$3,050"), el("span", {class: "mute"}, "1 without a price")),'
                        'el("div", {class: "scroll"}, el("table", {}, el("tr", {}, ["Television", "SAMPLE-TV-001", "Tue, Oct 15, 2024", "Refrigerator"].map(t => el("td", {}, t))))));'
                        'const kids = [...document.querySelector(".tile").children].map(e => e.getBoundingClientRect());'
                        'if (kids[1].top < kids[0].bottom || kids[2].top < kids[1].bottom) throw new Error("the tile runs together");'
                        'const cell = document.querySelector("td"), one = document.createRange(); one.selectNodeContents(cell);'
                        'if (one.getClientRects().length !== 1) throw new Error("a word is broken in the table");')
        self.assertEqual((got["errors"], got["looks"], got["stopped"]), ([], [], None))

    def test_a_full_storage_refuses_the_change_and_says_so(self):
        got = self.look('await click("Add the first thing"); await fill("Thing", "Drill"); await fill("Place", "Shelf"); await click("Save"); await see("Drill saved.");'
                        'Storage.prototype.setItem = () => { throw new Error("full"); };'
                        'await click("Add"); await fill("Thing", "Ladder"); await fill("Place", "Shelf"); await click("Save"); await see("storage is full");'
                        'if (!document.querySelector("dialog[open]")) throw new Error("the form closed");'
                        'if (s.v.items.length !== 1) throw new Error("shown as saved");')
        self.assertIsNone(got["stopped"])


if __name__ == "__main__":
    unittest.main()
