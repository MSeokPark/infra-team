import base64
import contextlib
import http.client
import importlib.util
import os
import re
import shutil
import signal
import socket
import sqlite3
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
        for name in ("app_base.py", "app-base.js", "app-base.css", "app-team.js", "start.command", "start.bat"):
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
            self.assertEqual(kim.post("me", team="Finance")[0], 200)
            self.assertEqual(kim.get("state")[1]["me"]["team"], "Finance")
            stranger = t.Person(t.port)
            self.assertEqual(stranger.post("things/1/borrow")[0], 401)
            invite = t.organiser.get("state")[1]["invite"]
            self.assertEqual(stranger.post("join", name="kim", team="X", invite=invite)[1]["field"], "name")
            self.assertEqual(stranger.post("join", name="Lee", invite=invite)[1]["field"], "team")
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

    def test_nobody_takes_a_colleagues_name(self):
        # 4.4.0: a parcel app tied entries to names, and a member who renamed themselves saw a colleague's parcels.
        with self.trial() as t:
            kim = t.person("Kim", team="Sales")
            refused = kim.post("me", name="Lee", team="Sales")
            self.assertEqual((refused[0], refused[1]["field"]), (403, "name"))
            self.assertEqual(kim.post("me", name="Kim", team="Sales")[0], 200)
            me = kim.get("state")[1]["me"]
            self.assertEqual(me["name"], "Kim")
            self.assertEqual(kim.post(f"people/{me['id']}", name="Lee")[0], 403)
            self.assertEqual(t.organiser.post(f"people/{me['id']}", name="Kim Min")[0], 200)
            self.assertEqual(kim.get("state")[1]["me"]["name"], "Kim Min")
            own = t.organiser.get("state")[1]["me"]
            self.assertEqual(t.organiser.post(f"people/{own['id']}", name="kimmin")[0], 409)
            self.assertEqual(t.organiser.post("me", name="Head", team="IT")[0], 200)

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
                                ({"name": "A", "stock": float("inf")}, "stock"), ({"name": "A", "stock": float("nan")}, "stock"),
                                ({"name": ["A"], "stock": 1}, "name"), ({"name": "A", "stock": 1, "photo": "data:image/png;base64,AAAA"}, "photo")):
                status, got = t.organiser.post("things", **sent)
                self.assertEqual((status, got["field"]), (400, field), sent)
            picture = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
            self.assertEqual(t.organiser.post("things", name="=1+1", stock="2", photo=picture)[0], 200)
            self.assertEqual(t.organiser.get("photo/1")[1][:4], b"\x89PNG")
            self.assertEqual(t.Person(t.port).get("photo/1")[0], 401)
            t.organiser.post("things/1/borrow")
            self.assertIn("'=1+1", t.organiser.get("loans.csv")[1].decode("utf-8-sig"))
            for path, wanted in (("/healthz", 200), ("/", 200), ("/app-base.js", 200), ("/app-team.js", 200), ("/app_base.py", 404), ("/loans_server.py", 404),
                                 ("/../loans_server.py", 404), ("/api/none", 404), ("/data/loans.db", 404)):
                self.assertEqual(t.organiser.get(path)[0], wanted, path)
            ask = t.organiser.ask
            self.assertEqual(ask("POST", "things", {"name": "B", "stock": 1}, Origin="http://example.com")[0], 403)
            self.assertEqual(ask("POST", "things", {"name": "B", "stock": 1}, **{"Content-Type": "text/plain"})[0], 403)
            self.assertEqual(ask("POST", "things/1/borrow", {"x": "y" * 70000})[0], 413)
            self.assertEqual(t.organiser.get("state")[0], 200)

    def test_a_file_is_kept_and_handed_out_safely(self):
        source = (self.path / "loans_server.py").read_text(encoding="utf-8").replace('c.picture("photo", "Photo")', 'c.file("photo", "Photo")')
        (self.path / "files_server.py").write_text(source, encoding="utf-8")
        data = lambda raw: "data:text/html;base64," + base64.b64encode(raw).decode()
        with self.base.Trial("files_server.py", team="IT") as t:
            for number, name in enumerate(("report 1분기.pdf", "../notes.txt"), 1):
                self.assertEqual(t.organiser.post("things", name=f"T{number}", stock=1, photo={"name": name, "data": data(b"<script>alert(1)</script>")})[0], 200)
                link = http.client.HTTPConnection("127.0.0.1", t.port, timeout=10)
                link.request("GET", f"/api/photo/{number}", headers={"Cookie": t.organiser.cookie})
                got = link.getresponse()
                self.assertEqual((got.status, got.getheader("Content-Type"), got.getheader("X-Content-Type-Options")), (200, "application/octet-stream", "nosniff"))
                self.assertTrue(got.getheader("Content-Disposition").startswith("attachment;"))
                self.assertNotIn("/", got.getheader("Content-Disposition"))
                link.close()
            for bad in ({"name": "page.html", "data": data(b"<p>")}, {"name": "fake.png", "data": data(b"<p>")}, {"name": "big.pdf", "data": data(b"x" * (5 * 1024 * 1024 + 1))},
                        {"name": "x.pdf"}, {"name": 7, "data": data(b"x")}, "x.pdf", {"name": "x.pdf", "data": "%%%"}):
                status, got = t.organiser.post("things", name="Bad", stock=1, photo=bad)
                self.assertIn(status, (400, 413), str(bad)[:60])

    def test_a_name_that_only_looks_different_is_taken(self):
        with self.trial() as t:
            t.person("Kim Hana", team="Sales")
            invite = t.organiser.get("state")[1]["invite"]
            self.assertEqual(t.Person(t.port).post("join", name="kimhana", team="Sales", invite=invite)[1]["field"], "name")

    def test_an_office_behind_one_address_is_not_one_person(self):
        app = self.base.App("limits", "loans.html")
        server = self.base.Server(("127.0.0.1", 0), app)
        try:
            for _ in range(600):
                server.writes.add(1)
            self.assertTrue(server.writes.full(1))
            self.assertFalse(server.writes.full(2))
        finally:
            server.server_close()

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

    def test_a_mistake_in_the_product_is_named_where_it_stands(self):
        source = (self.path / "loans_server.py").read_text(encoding="utf-8")
        asked = "SELECT * FROM loans WHERE back IS NULL ORDER BY at"
        self.assertEqual(source.count(asked), 1)
        broken = source.replace(asked, "SELECT * FROM lones")
        (self.path / "broken_server.py").write_text(broken, encoding="utf-8")
        line = 1 + broken[:broken.index("FROM lones")].count("\n")
        with self.base.Trial("broken_server.py", team="IT") as t:
            with self.assertRaisesRegex(RuntimeError, "(?s)the server failed.*no such table: lones"):
                t.organiser.get("state")
        got = browser.look(self.path / "broken_server.py", serve=True, steps='await fill("Name", "Kim"); await fill("Team", "Sales"); await click("Start"); await wait(300);')
        if got["ran"]:
            self.assertIn(f"the server failed at broken_server.py line {line}: sqlite3.OperationalError: no such table: lones", got["errors"])

    def test_rows_takes_its_values_one_by_one_or_together(self):
        with contextlib.closing(sqlite3.connect(":memory:")) as db:
            db.row_factory = sqlite3.Row
            c = self.base.Call(None, db, None)
            self.assertEqual(c.rows("SELECT ? AS a, ? AS b", 1, 2), c.rows("SELECT ? AS a, ? AS b", (1, 2)))

    def test_only_the_address_the_organiser_sends_lets_a_new_person_in(self):
        with self.trial() as t:
            kim = t.person("Kim", team="Sales")
            self.assertIs(kim.get("state")[1]["invite"], True)
            old = t.organiser.get("state")[1]["invite"]
            for wrong in ({}, {"invite": "AAAAAAAA"}, {"invite": None}, {"invite": ["x"]}):
                status, got = t.Person(t.port).post("join", name="Lee", team="X", **wrong)
                self.assertEqual((status, got["field"]), (403, "invite"))
            self.assertEqual(kim.post("invite")[0], 403)
            self.assertEqual(t.organiser.post("invite")[0], 200)
            self.assertEqual(t.Person(t.port).post("join", name="Lee", team="X", invite=old)[0], 403)
            self.assertEqual(kim.get("state")[0], 200)
            self.assertEqual(t.person("Lee", team="X").get("state")[1]["me"]["name"], "Lee")
            new = t.organiser.get("state")[1]["invite"]
            t.restart()
            self.assertEqual(t.organiser.get("state")[1]["invite"], new)

    def test_the_settings_are_for_those_who_joined(self):
        # Until 5.0.0 whoever reached the address read every setting, such as the bank account of a group purchase.
        source = (self.path / "loans_server.py").read_text(encoding="utf-8")
        for name, change, stranger_sees in (("closed_server.py", ("confirm=False", "confirm=True"), False),
                                            ("public_server.py", ('@app.get("state")', '@app.get("state", who="anyone")'), True)):
            self.assertIn(change[0], source)
            (self.path / name).write_text(source.replace(*change), encoding="utf-8")
            with self.base.Trial(name, team="IT") as t:
                whole = t.organiser.get("state")[1]["app"]
                self.assertEqual(whole, {"name": "Equipment loans", "days": 14})
                self.assertEqual(t.Person(t.port).get("state")[1]["app"], whole if stranger_sees else {"name": "Equipment loans"})
                if not stranger_sees:   # nor while the organiser has not let them in
                    self.assertEqual(t.person("Kim", team="Sales").get("state")[1]["app"], {"name": "Equipment loans"})

    def test_an_app_for_anyone_asks_for_no_invitation(self):
        source = (self.path / "loans_server.py").read_text(encoding="utf-8")
        (self.path / "open_server.py").write_text(source.replace("confirm=False", "invite=False"), encoding="utf-8")
        with self.base.Trial("open_server.py", team="IT") as t:
            self.assertEqual(t.Person(t.port).post("join", name="Lee", team="X")[0], 200)
            self.assertIs(t.organiser.get("state")[1]["invite"], False)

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
            running = self.command("--data", data, "--restore", copy)
            self.assertNotEqual(running.returncode, 0, "a restore under a running server is refused")
            self.assertEqual(list(Path(data).glob("loans-before-*.db")), [])
            t.stop()
            done = self.command("--data", data, "--restore", copy)
            self.assertEqual(done.returncode, 0, done.stderr)
            t.start()
            self.assertEqual(len(t.organiser.get("state")[1]["loans"]), 1)
            self.assertEqual(len(list(Path(data).glob("loans-before-*.db"))), 1)

    def server(self, name, old="", new=""):
        """The example's server under another name, with a part of it changed."""
        body = example("base-server.md", "python")
        self.assertIn(old, body)
        (self.path / name).write_text(body.replace(old, new, 1), encoding="utf-8")
        return self.base.Trial(name, team="IT")

    def test_a_copy_is_kept_each_day_and_the_organiser_brings_one_back(self):
        with self.trial() as t:
            t.daily()
            kept = t.organiser.get("state")[1]["backups"]
            self.assertEqual([b["name"] for b in kept], [f"loans-{self.base.today()}.db"])
            t.organiser.post("things", name="Camera", stock=2)
            self.assertEqual(t.organiser.get("backup")[1][:15], b"SQLite format 3")
            before = {p.name for p in Path(t.folder.name).iterdir()}
            self.assertFalse([n for n in before if n.startswith("tmp")], "the copy that was sent stays behind")
            t.daily()
            t.organiser.post("things", name="Tripod", stock=1)
            boss = t.person("Second boss", key=t.key, team="IT")
            kim = t.person("Kim", team="Sales")
            self.assertNotIn("backups", kim.get("state")[1])
            self.assertEqual(kim.get("backup")[0], 403)
            self.assertEqual(kim.post("bring-back", name=kept[0]["name"])[0], 403)
            self.assertEqual(t.organiser.post("bring-back", name="../loans.db")[0], 400)
            self.assertEqual(boss.post("bring-back", name=kept[0]["name"])[0], 200)
            self.assertTrue(boss.get("state")[1]["me"]["organiser"], "who goes back to a copy of before their time is shut out")
            state = t.organiser.get("state")[1]
            self.assertEqual([x["name"] for x in state["things"]], ["Camera"])
            self.assertIsNone(kim.get("state")[1]["me"], "someone who joined after the backup is not somebody else now")
            self.assertEqual(t.person("Lee", team="IT").post("things/1/borrow")[0], 200)
            undo = [b["name"] for b in state["backups"] if "-before-" in b["name"]]
            self.assertEqual(len(undo), 1)
            self.assertEqual(t.organiser.post("bring-back", name=undo[0])[0], 200)
            self.assertEqual(len(t.organiser.get("state")[1]["things"]), 2)
            self.assertEqual(kim.get("state")[1]["me"], None)
            for _ in range(7):
                last = [b["name"] for b in t.organiser.get("state")[1]["backups"] if "-before-" in b["name"]][-1]
                self.assertEqual(t.organiser.post("bring-back", name=last)[0], 200, "the oldest copy is removed before it is used")
            self.assertLessEqual(len(t.organiser.get("state")[1]["backups"]), 7)
            t.organiser.post("things", name="Lens", stock=1)
            t.restart()
            self.assertIn("Lens", [x["name"] for x in t.organiser.get("state")[1]["things"]])

    def test_a_password_guards_the_whole_data(self):
        with self.trial() as t:
            t.organiser.post("password", password="long enough")
            self.assertEqual(t.organiser.get("backup")[0], 200)
            with contextlib.closing(sqlite3.connect(Path(t.folder.name) / "loans.db")) as db:
                db.execute("UPDATE devices SET signed=0")
                db.commit()
            self.assertEqual(t.organiser.get("backup")[1]["field"], "password")
            self.assertEqual(t.organiser.post("bring-back", name="x")[0], 403)

    def test_another_device_comes_in_when_the_organiser_lets_it(self):
        with self.trial() as t:
            kim = t.person("Kim Min", team="Sales")
            invite = t.organiser.get("state")[1]["invite"]
            phone, other = t.Person(t.port), t.Person(t.port)
            self.assertEqual(phone.post("ask", name="Kim Min", invite="WRONG")[1]["field"], "invite")
            self.assertEqual(phone.post("ask", name="Nobody", invite=invite)[1]["field"], "name")
            self.assertEqual(phone.post("ask", name="kimmin", invite=invite)[0], 200)
            asked = phone.get("state")[1]
            self.assertEqual((asked["me"], asked["asked"]["name"]), (None, "Kim Min"))
            self.assertIsNone(other.get("state")[1].get("asked"))
            self.assertEqual(phone.post("things/1/borrow")[0], 401)
            wait = t.organiser.get("state")[1]["asks"]
            self.assertEqual([(a["name"], a["number"]) for a in wait], [("Kim Min", asked["asked"]["number"])])
            self.assertNotIn("asks", kim.get("state")[1])
            self.assertEqual(kim.post(f"asks/{wait[0]['id']}", ok=True)[0], 403)
            self.assertEqual(t.organiser.post(f"asks/{wait[0]['id']}", ok=True)[0], 200)
            self.assertEqual(phone.get("state")[1]["me"]["name"], "Kim Min")
            self.assertEqual(kim.get("state")[1]["me"]["id"], phone.get("state")[1]["me"]["id"])
            self.assertEqual(other.post("ask", name="Kim Min", invite=invite)[0], 200)
            refused = t.organiser.get("state")[1]["asks"][0]["id"]
            self.assertEqual(t.organiser.post(f"asks/{refused}", ok=False)[0], 200)
            self.assertEqual((other.get("state")[1]["me"], other.get("state")[1]["asked"]), (None, None))
            for _ in range(3):
                self.assertEqual(t.Person(t.port).post("ask", name="Kim Min", invite=invite)[0], 200)
            self.assertEqual(t.Person(t.port).post("ask", name="Kim Min", invite=invite)[0], 429)

    def test_the_work_of_the_day_is_done_once_and_a_failure_ends_nothing(self):
        # The example has a `remind` of its own at 09:00: one name for two would leave one of them out, by the hour.
        work = """@app.daily("00:00")
def greet(c):
    c.note("day", "reminded " + today())
    c.tell("late: <!channel> @all")


@app.daily("00:00")
def broken(c):
    c.note("day", "half")
    raise ValueError("no")


if __name__ == "__main__":"""
        with self.server("daily_server.py", 'if __name__ == "__main__":', "from app_base import today\n\n\n" + work) as t:
            def said():
                with contextlib.closing(sqlite3.connect(Path(t.folder.name) / "loans.db")) as db:
                    return [r[0] for r in db.execute("SELECT what FROM history WHERE item='day'")]
            for _ in range(100):
                if said():
                    break
                time.sleep(0.1)
            time.sleep(0.3)
            self.assertEqual(said(), ["reminded " + self.base.today()])
            t.restart()
            time.sleep(1)
            self.assertEqual(len(said()), 1, "a restart does the day's work again")
            t.daily()
            self.assertEqual(len(said()), 2)

    def test_two_kinds_of_daily_work_with_one_name_are_refused(self):
        app = self.base.App("twice", "twice.html", lang="en")
        app.daily("00:00")(lambda c: None)
        with self.assertRaisesRegex(ValueError, "one of them would never run"):
            app.daily("09:00")(lambda c: None)

    def test_the_time_is_that_of_the_people(self):
        source = 'lang="en"', 'lang="ko"'
        at = """@app.post("at")
def at(c):
    c.note("at", str(c.moment("at", "At")) + " " + clock().strftime("%z"))


if __name__ == "__main__":"""
        body = example("base-server.md", "python").replace(*source).replace('if __name__ == "__main__":', "from app_base import clock\n\n\n" + at, 1)
        (self.path / "zone_server.py").write_text(body, encoding="utf-8")
        with self.base.Trial("zone_server.py", team="IT") as t:
            self.assertEqual(t.organiser.post("at", at="2027-01-05T21:00")[0], 200)
            for wrong in ("2027-01-05", "20270-01-05T10:00", "2027-13-05T10:00", 5, None, "0027-01-05T10:00"):
                self.assertEqual(t.organiser.post("at", at=wrong)[1]["field"], "at", wrong)
            with contextlib.closing(sqlite3.connect(Path(t.folder.name) / "loans.db")) as db:
                self.assertEqual(db.execute("SELECT what FROM history WHERE item='at'").fetchone()[0], "1799150400 +0900")

    def test_a_line_goes_to_the_chat_room_in_the_form_it_takes(self):
        sent = []

        class Opened:
            def __enter__(self):
                return self

            def __exit__(self, *_):
                return False

            def read(self, _):
                return b"ok"

        opener = types.SimpleNamespace(open=lambda request, timeout: sent.append((request.full_url, self.base.json.loads(request.data), dict(request.header_items()))) or Opened())
        real, self.base.urllib.request.build_opener = self.base.urllib.request.build_opener, lambda *_: opener
        try:
            for host in ("hooks.slack.com", "discord.com", "wh.jandi.com", "x.webhook.office.com"):
                self.base._to_chat(f"https://{host}/a", "Kim <!channel> @here")
        finally:
            self.base.urllib.request.build_opener = real
        safe = "Kim \u2039!channel\u203a @\u200bhere"
        self.assertEqual(sent[0][1], {"text": safe})
        self.assertEqual((sent[1][1]["content"], sent[1][1]["allowed_mentions"]), (safe, {"parse": []}))
        self.assertEqual((sent[2][1], sent[2][2]["Accept"]), ({"body": safe}, "application/vnd.tosslab.jandi-v2+json"))
        self.assertEqual(sent[3][1]["attachments"][0]["content"]["body"][0]["text"], safe)

    def test_a_chat_room_that_does_not_answer_is_not_connected(self):
        with self.trial() as t:
            for wrong in ("http://hooks.example.com/x", "file:///etc/passwd", "https://", "https://me@x.example/"):
                self.assertEqual(t.organiser.post("chat", address=wrong)[1]["field"], "address", wrong)
            self.assertEqual(t.organiser.post("chat", address="https://127.0.0.1:9/x")[1]["field"], "address")
            self.assertEqual(t.organiser.get("state")[1]["chat"], "")
            kim = t.person("Kim", team="Sales")
            self.assertNotIn("chat", kim.get("state")[1])
            self.assertEqual(kim.post("chat", address="")[0], 403)

    def test_data_of_an_earlier_version_gets_the_new_columns(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.trial() as t:
                t.organiser.post("things", name="Camera", stock=2)
                self.assertEqual(self.command("--data", t.folder.name, "--backup", str(Path(folder) / "old.db")).returncode, 0)
            grown = example("base-server.md", "python").replace("photo INTEGER);", "photo INTEGER, place TEXT NOT NULL, price REAL NOT NULL DEFAULT 5, note TEXT);\nCREATE INDEX IF NOT EXISTS places ON things(place);", 1)
            (self.path / "grown_server.py").write_text(grown, encoding="utf-8")
            data = Path(folder) / "data"
            data.mkdir()
            shutil.copy(Path(folder) / "old.db", data / "loans.db")
            for _ in range(2):
                done = subprocess.run([sys.executable, "-B", str(self.path / "grown_server.py"), "--data", str(data), "--new-key"], capture_output=True, text=True, encoding="utf-8", timeout=30)
                self.assertEqual(done.returncode, 0, done.stderr)
            with contextlib.closing(sqlite3.connect(data / "loans.db")) as db:
                self.assertEqual(db.execute("SELECT name, stock, place, price, note FROM things").fetchall(), [("Camera", 2, "", 5.0, None)])
            self.assertEqual(len(list((data / "backups").glob("loans-*-before-*.db"))), 1, "one copy before the change, none after")

    def test_a_double_click_starts_it_and_opens_the_browser(self):
        # The starters of the base run the one server file beside them; BROWSER names what stands in for the browser.
        starter = ["cmd", "/c", str(self.path / "start.bat")] if os.name == "nt" else ["sh", str(self.path / "start.command")]
        with tempfile.TemporaryDirectory() as folder, socket.socket() as other:
            other.bind(("127.0.0.1", 0))
            other.listen()
            taken = other.getsockname()[1]
            seen = Path(folder) / "seen.txt"
            catch = Path(folder) / "catch.py"
            catch.write_text(f"import sys\nopen({str(seen)!r}, 'a').write(sys.argv[1] + chr(10))\n", encoding="utf-8")
            env = dict(os.environ, BROWSER=f'"{sys.executable}" "{catch}" %s', PYTHONUNBUFFERED="1")
            words = ["--host", "127.0.0.1", "--port", str(taken), "--data", str(Path(folder) / "data")]

            def opened(count):
                for _ in range(100):
                    lines = seen.read_text(encoding="utf-8").split() if seen.exists() else []
                    if len(lines) >= count:
                        return lines
                    time.sleep(0.1)
                return lines

            def stop(process):
                if process.poll() is None:
                    if os.name == "nt":
                        subprocess.run(["taskkill", "/F", "/T", "/PID", str(process.pid)], capture_output=True)
                    else:
                        os.killpg(process.pid, signal.SIGTERM)
                process.communicate(timeout=20)

            first = subprocess.Popen([*starter, *words], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env, start_new_session=True)
            try:
                lines = opened(1)
                self.assertEqual(len(lines), 1, "no browser was opened")
                self.assertRegex(lines[0], rf"^http://127\.0\.0\.1:{taken + 1}/#key=\S+$", "the organiser's page on the next free port")
                again = subprocess.run([*starter, *words[:3], str(taken + 1), *words[4:]], stdin=subprocess.DEVNULL, capture_output=True, env=env, timeout=30)
                self.assertEqual(again.returncode, 0, again.stdout + again.stderr)
                self.assertEqual(opened(2)[1], f"http://127.0.0.1:{taken + 1}/", "a second double click shows the one that runs")
                stop(first)
                first = subprocess.Popen([*starter, *words], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env, start_new_session=True)
                later = opened(3)[2]
                self.assertRegex(later, r"#key=\S+$", "who closed the window before giving a name is still the organiser")
                self.assertNotEqual(later, lines[0])
            finally:
                stop(first)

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

    @unittest.skipIf(not browser.find_browser(), "no browser here")
    def test_the_organiser_prepares_what_a_colleague_then_finds(self):
        got = browser.look(self.path / "loans_server.py", serve=True,
            first='await fill("Name", "Boss"); await fill("Team", "IT"); await click("Start"); await click("Manage"); '
                  'await fill("form [name=name]", "Camera"); await fill("Pieces", "2"); await click("form button"); await see("Camera added");',
            steps='await fill("Name", "Kim"); await fill("Team", "Sales"); await click("Start"); await see("2 of 2 free"); await click("Borrow"); await see("1 of 2 free"); '
                  'if ((await api("state")).me.organiser) throw new Error("the colleague is the organiser"); await click("Me"); '
                  'if (document.querySelector("#main input[name=name], main input[name=name]")) throw new Error("a colleague can change the name");')
        if not got["ran"]:
            self.skipTest(got["why"])
        self.assertEqual((got["errors"], got["stopped"]), ([], None))
        lost = browser.look(self.path / "loans_server.py", serve=True, first='await click("Nowhere")')
        self.assertIn("as the organiser, ", lost["stopped"])

    @unittest.skipIf(not browser.find_browser(), "no browser here")
    def test_the_organiser_goes_back_a_day_and_a_known_name_asks_to_come_in(self):
        got = browser.look(self.path / "loans_server.py", serve=True,
            first='await fill("Name", "Boss"); await fill("Team", "IT"); await click("Start"); await click("Manage"); for (let i = 0; i < 60 && !s.v.backups.length; i++) { await wait(250); await s.load(); }'
                  'await fill("form [name=name]", "Camera"); await fill("Pieces", "2"); await click("form button"); await see("Camera added");'
                  'if (!document.querySelector("img.qr") && !/127/.test(s.v.share)) throw new Error("no QR code of the address");'
                  'await see("Last copy"); await see("Messages to a chat room"); await click("Go back to an earlier day"); await click("dialog button[data-k=\\"Go back\\"]"); await see("leaves the screen"); await click("dialog button.bad"); await see("Went back.");'
                  'if (s.v.things.length) throw new Error("the entry made after the copy is still there");'
                  's.v.asks = [{id: 5, name: "Kim", number: 47, at: 0}]; page.draw(); await see("their number is 47"); await see("Let in"); s.v.asks = []; page.draw();',
            steps='await fill("Name", "boss"); await fill("Team", "Sales"); await click("Start"); await see("This name is in use"); const door = document.querySelector(".door details"); if (!door.open || door.querySelector("[name=name]").value !== "boss") throw new Error("the way in for a known name is not shown");'
                  'await click("Ask the organiser"); await see("Tell the organiser the number"); if (!/number \\d\\d\\./.test(document.body.innerText)) throw new Error("no number"); await click("Cancel"); await fill("Name", "Kim"); await fill("Team", "Sales"); await click("Start"); await see("Things");')
        if not got["ran"]:
            self.skipTest(got["why"])
        self.assertEqual(([e for e in got["errors"] if "409" not in e], got["stopped"]), ([], None))

    def test_the_qr_codes_are_those_another_reader_read(self):
        # The four codes of these hashes were read back by the QR reader of macOS, with 20 more of every size, when this was written.
        got = browser.look(self.path / "loans_server.py", serve=True, steps=
            'const long = n => { let t = "https://a.example/".slice(0, 17); while (t.length < n) t += "abcdefghij0123456789KLMNOPQRST-_"[(t.length * 7 + n) % 32]; return t; };'
            'for (const [text, want] of [["http://192.168.0.12:8420/#join=ABCDEFGH", "bfdd8cefa9429547"], ["\uac00\ub098\ub2e4 \ud55c\uae00 \uc8fc\uc18c", "f2421d0ac19ec6a1"], [long(107), "3c452be1f9526aee"], [long(271), "a3d953914c51e1be"]]) {'
            'const rows = qr(text).map(r => r.join("")).join("\\n"), d = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(rows)), hex = [...new Uint8Array(d)].map(b => b.toString(16).padStart(2, "0")).join("").slice(0, 16);'
            'if (hex !== want) throw new Error(text.length + ": " + hex); } if (qr("y".repeat(272)) !== null) throw new Error("too long");')
        if not got["ran"]:
            self.skipTest(got["why"])
        self.assertEqual((got["errors"], got["stopped"]), ([], None))

    def test_an_organiser_whose_browser_forgot_them_comes_back_with_the_link(self):
        with self.trial() as t:
            again = t.Person(t.port)
            self.assertEqual(again.post("join", name=" organiser", key=t.key)[0], 200)
            self.assertEqual(again.get("state")[1]["me"]["id"], t.organiser.get("state")[1]["me"]["id"])
            kim = t.person("Kim", team="Sales")
            self.assertEqual(t.Person(t.port).post("join", name="Kim", team="IT", key=t.key)[0], 409)
            self.assertFalse(kim.get("state")[1]["me"]["organiser"])

    def test_the_page_lets_in_who_opens_the_invitation(self):
        got = browser.look(self.path / "loans_server.py", serve=True, steps=
            'if (location.hash) throw new Error("the code stays in the address"); if (document.querySelector(".door [name=invite]")) throw new Error("asks for what the address has");'
            'await fill("Name", "Kim"); await fill("Team", "Sales"); await click("Start"); await see("Me"); const code = printed.match(/#join=(\\w+)/)[1], key = printed.match(/#key=([\\w-]+)/)[1];'
            'await s.send("claim", {key}); await click("Manage"); if (![...document.querySelectorAll("code")].some(c => c.textContent.endsWith("#join=" + code))) throw new Error("the address to send has no invitation");'
            'await api("logout", {}); sessionStorage.clear(); await remote({fields: [{name: "team", label: "Team", need: true}], draw() {}, every: 999}).start();'
            'await fill("Name", "Lee"); await fill("Team", "IT"); await fill("Invitation code", "WRONGONE"); await click("Start"); await see("Only the address the organiser sends");'
            'await fill("Invitation code", code.toLowerCase()); await click("Start"); await wait(300); if ((await api("state")).me.name !== "Lee") throw new Error("not in");')
        if not got["ran"]:
            self.skipTest(got["why"])
        self.assertEqual(([e for e in got["errors"] if "403" not in e], got["stopped"]), ([], None))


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

    def test_an_app_gets_the_lines_that_start_share_and_keep_it(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertNotIn("Start:", self.built(folder, "--copy", "app-base.js,app-base.css"))
            server = Path(folder) / "loans_server.py"
            server.write_text(example("base-server.md", "python"), encoding="utf-8")
            files = "app-base.js,app-base.css,app-team.js,app_base.py,start.command,start.bat,host.sh"
            said = self.built(folder, "--lang", "ko", "--copy", files, str(server))
            self.assertIn("Give these lines in the answer as they are", said)
            here = {"darwin": "`start.command`를 두 번 클릭", "win32": "`start.bat`을 두 번 클릭"}.get(sys.platform, "`sh start.command`")
            for words in (here, "QR 코드", "`data`에 저장하고 매일 백업", str(Path(folder).resolve())):
                self.assertIn(words, said)
            self.assertIn("Share: send the address or the QR code", self.built(folder, "--lang", "en", "--copy", files, str(server)))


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
                        'await see("Big drill saved."); await click("Undo"); await see("Change undone."); await click("Edit"); await click("Delete"); await see("Drill deleted."); '
                        'await click("Settings"); await see("There is no backup yet.");')
        self.assertEqual((got["errors"], got["looks"], got["stopped"]), ([], [], None))

    def test_what_the_base_styles_can_be_read(self):
        got = self.look('document.querySelector("main").replaceChildren(button("Chosen 1", null, "main", {"aria-pressed": "true"}),'
                        'el("div", {class: "tile"}, el("span", {class: "mute"}, "Total"), el("b", {}, "$3,050"), el("span", {class: "note"}, "1 without a price")),'
                        'el("div", {class: "scroll"}, el("table", {}, el("tr", {}, ["Television", "SAMPLE-TV-001", "Tue, Oct 15, 2024", "Refrigerator"].map(t => el("td", {}, t))))));'
                        'const kids = [...document.querySelector(".tile").children].map(e => e.getBoundingClientRect());'
                        'if (kids[1].top < kids[0].bottom || kids[2].top < kids[1].bottom) throw new Error("the tile runs together");'
                        'const cell = document.querySelector("td"), one = document.createRange(); one.selectNodeContents(cell);'
                        'if (one.getClientRects().length !== 1) throw new Error("a word is broken in the table");'
                        'if (getComputedStyle(document.querySelector(".tile .note")).backgroundColor !== "rgba(0, 0, 0, 0)") throw new Error("a tile shouts its note");')
        self.assertEqual((got["errors"], got["looks"], got["stopped"]), ([], [], None))

    def test_search_filters_and_folds_away_on_a_phone(self):
        got = self.look('for (const [n, p] of [["Red drill", "Shelf"], ["Blue box", "Garage"], ["Red box", "Garage"]]) s.change(v => { if (!v.places.includes(p)) v.places.push(p); v.items.push({id: Math.random(), name: n, place: p}); return v; });'
                        'const names = () => [...document.querySelectorAll("li h2")].map(e => e.textContent).join();'
                        'await fill("#s-list", "box red"); if (names() !== "Red box") throw new Error("search: " + names());'
                        'const place = document.getElementById("s-listplace"); if (place.getClientRects().length) throw new Error("the filters fill the phone");'
                        'await click("Filters"); if (!place.getClientRects().length) throw new Error("the filters do not open");'
                        'await click("Clear filters"); place.value = "Garage"; place.dispatchEvent(new Event("change")); if (names() !== "Blue box,Red box") throw new Error("filter: " + names());'
                        'await click("Edit Red box"); await fill("Thing", "Red crate"); await click("Save"); await see("Red crate saved.");'
                        'if (names() !== "Blue box,Red crate") throw new Error("the filter is lost: " + names());')
        self.assertEqual((got["errors"], got["looks"], got["stopped"]), ([], [], None))

    def page(self, name, script):
        """A small page on the base with a script of its own."""
        (self.path / name).write_text('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Door</title>'
                                      '<link rel="icon" href="data:,"><link rel="stylesheet" href="app-base.css"></head><body><script src="app-base.js"></script><script>' + script + '</script></body></html>', encoding="utf-8")
        return self.path / name

    DOOR = ('const s = local({key: "door", fresh: () => ({list: []}), clean: v => Array.isArray(v.list) ? v : null, draw: () => page.draw()});'
            'const page = frame({title: "Door", guest: ["join", s], actions: () => s.buttons(), notes: () => s.note(), tabs: ['
            '{id: "join", label: "Join", draw: () => [el("h2", {}, "Waiting: " + s.v.list.length), form({fields: [{name: "who", label: "Your name", need: true}], label: "Take a number", submit: v => { s.change(x => { x.list.push(v.who); return x; }, "You are on the list."); }})]},'
            '{id: "list", label: "List", draw: () => el("ul", {class: "list"}, s.v.list.map(n => el("li", {}, n)))}, {id: "set", label: "Settings", draw: () => s.lock()}]}); page.draw();')

    def test_a_guest_screen_shows_and_undoes_nothing_of_the_staff(self):
        target = self.page("door.html", self.DOOR)
        if not browser.find_browser() or os.name == "nt":
            self.skipTest("no browser here")
        gone = 'const hidden = w => { if ([...document.querySelectorAll("button")].some(b => b.textContent === w && b.getClientRects().length)) throw new Error(w + " shows to guests"); };'
        got = browser.look(target, steps=gone + 'hidden("List"); hidden("Undo"); await fill("Your name", "Kim"); await click("Take a number"); await see("You are on the list."); await see("Waiting: 1"); hidden("Undo");'
                           'document.body.dispatchEvent(new KeyboardEvent("keydown", {key: "z", ctrlKey: true, bubbles: true})); await wait(80); if (s.v.list.length !== 1) throw new Error("a guest undid an entry");'
                           'await click("Staff"); await see("Guests can open the staff screens too."); await click("Settings"); await fill("New staff number", "12"); await click("Save"); await see("Please enter 4 to 12 digits.");'
                           'await fill("New staff number", "4711"); await click("Save"); await see("Staff number set."); await click("Join"); hidden("Settings"); if (document.querySelector(".say").getClientRects().length) throw new Error("a staff message stays");'
                           'await click("Staff"); await fill("Staff number", "0000"); await click("dialog button.main"); await see("That is not the number."); await fill("Staff number", "4711"); await click("dialog button.main"); await see("Kim");')
        if not got["ran"]:
            self.skipTest(got["why"])
        self.assertEqual((got["errors"], got["looks"], got["stopped"]), ([], [], None))

    def test_an_entry_of_another_window_is_kept_and_nothing_is_drawn_over_what_is_typed(self):
        target = self.page("door2.html", self.DOOR)
        if not browser.find_browser() or os.name == "nt":
            self.skipTest("no browser here")
        got = browser.look(target, steps='localStorage.setItem("door", JSON.stringify({list: ["Lee"]})); await fill("Your name", "Kim"); await click("Take a number"); await see("Waiting: 2");'
                           'if (s.v.list.join() !== "Lee,Kim") throw new Error("an entry is lost: " + s.v.list);'
                           'await fill("Your name", "Park"); const v = JSON.stringify({list: ["Lee", "Kim", "Choi"]}); localStorage.setItem("door", v); dispatchEvent(new StorageEvent("storage", {key: "door", newValue: v})); await wait(100);'
                           'if (document.querySelector("input[name=who]").value !== "Park") throw new Error("what is typed is wiped"); if (s.v.list.length !== 3) throw new Error("the other window is not heard");'
                           'await click("Take a number"); await see("Waiting: 4");')
        if not got["ran"]:
            self.skipTest(got["why"])
        self.assertEqual((got["errors"], got["looks"], got["stopped"]), ([], [], None))

    def test_a_page_left_open_goes_on_to_the_new_day(self):
        got = self.look('const real = Date; const m = document.querySelector("main"); let drawn = 0; new MutationObserver(() => { drawn++; }).observe(m, {childList: true});'
                        'Date = class extends real { constructor(...a) { super(...(a.length ? a : [real.now() + 864e5])); } static now() { return real.now() + 864e5; } };'
                        'document.dispatchEvent(new Event("visibilitychange")); await wait(60); Date = real; if (!drawn) throw new Error("the page stays on yesterday");')
        self.assertEqual((got["errors"], got["stopped"]), ([], None))

    def test_days_and_amounts_out_of_their_bounds_are_refused(self):
        got = self.look('let sent = null; const f = form({value: {old: "2020-01-01"}, fields: [{name: "d", label: "Day", type: "date", max: today()}, {name: "old", label: "Old day", type: "date", min: today()}, {name: "m", label: "Sum", type: "money"}, {name: "u", label: "Unit price", type: "money", step: 0.0001}], submit: v => { sent = v; }});'
                        'document.querySelector("main").replaceChildren(f); await fill("Day", today(3)); await fill("Sum", "3.333"); await fill("Unit price", "0.0125"); await click("Save"); await see("or earlier."); await see("at most two decimals"); if (sent) throw new Error("sent anyway");'
                        'await fill("Day", today()); await fill("Sum", "3,50"); await click("Save"); await wait(60); if (!sent || sent.m !== 3.5 || sent.u !== 0.0125 || sent.old !== "2020-01-01") throw new Error("not sent as typed: " + JSON.stringify(sent));')
        self.assertEqual((got["errors"], got["stopped"]), ([], None))

    def test_ticks_stay_on_the_printed_sheet_and_the_check_sees_when_they_do_not(self):
        chart = ('document.body.append(el("main", {}, el("h1", {}, "Chores of this week"), el("table", {}, el("tr", {}, el("td", {}, "Dishes, every evening"), el("td", {}, el("button", {type: "button", class: "tick", "aria-pressed": "true", "aria-label": "Dishes, Mon"}, "\u2713")))),'
                 'button("Print", () => window.print())));')
        if not browser.find_browser() or os.name == "nt":
            self.skipTest("no browser here")
        good, bad = browser.look(self.page("chart.html", chart)), browser.look(self.page("chart2.html", 'document.head.append(el("style", {}, "@media print{.tick{display:none!important}}"));' + chart))
        if not good["ran"]:
            self.skipTest(good["why"])
        self.assertEqual((good["errors"], good["looks"]), ([], []))
        self.assertTrue(any("printed, the page loses 1 of its 1 boxes to tick" in line and "Dishes, Mon" in line for line in bad["looks"]), bad)

    def test_a_calendar_shows_the_month_and_the_chosen_day(self):
        got = self.look('const near = "2027-02-10"; let added = ""; const items = [{n: "Kim off", from: "2027-02-09", to: "2027-02-11"}, {n: "Visit", from: near}, {n: "Call", from: near}, {n: "Fair", from: near}];'
                        'const month = calendar({items, key: "t", day: x => x.to ? [x.from, x.to] : x.from, label: x => x.n, show: x => el("h3", {}, x.n), add: d => { added = d; }, addLabel: "New"});'
                        'document.querySelector("main").replaceChildren(month); const cell = d => month.querySelector(`[data-k="${d}"]`), shown = () => [...month.querySelectorAll("li h3")].map(e => e.textContent).join();'
                        'while (!cell(near)) { await click(new Date() < new Date(2027, 1, 1) ? "Next month" : "Previous month"); }'
                        'cell(near).click(); if (shown() !== "Kim off,Visit,Call,Fair") throw new Error("the day: " + shown());'
                        'if (cell(near).querySelectorAll(".what").length !== 3 || !cell(near).textContent.includes("+2 more")) throw new Error("the cell: " + cell(near).textContent);'
                        'if (document.activeElement !== cell(near)) { cell(near).focus(); }'
                        'await key("ArrowLeft"); if (shown() !== "Kim off" || document.activeElement !== cell("2027-02-09")) throw new Error("arrow: " + shown());'
                        'await key("ArrowUp"); await key("ArrowUp"); if (!cell("2027-01-26")) throw new Error("the arrows stop at the month");'
                        'if (month.querySelectorAll("tr").length !== 7 || cell("2027-01-01").parentElement.cellIndex !== 5) throw new Error("January 2027 begins on a Friday");'
                        'if (month.querySelectorAll("td button[tabindex=\\"0\\"]").length !== 1) throw new Error("more than one tab stop");'
                        'await click("New"); if (added !== "2027-01-26") throw new Error("new on " + added);')
        self.assertEqual((got["errors"], got["looks"], got["stopped"]), ([], [], None))

    def test_a_text_is_copied_also_where_the_browser_offers_no_clipboard(self):
        got = self.look('Object.defineProperty(navigator, "clipboard", {value: undefined, configurable: true}); let taken = ""; const real = document.execCommand;'
                        'document.execCommand = () => { taken = document.activeElement.value; return true; };'
                        'dialog("Send", () => copy(() => "Order by 21:00\\nhttp://10.0.0.5:8420/#join=AB", "Copy the notice")); await click("Copy the notice"); await see("Copied");'
                        'if (taken !== "Order by 21:00\\nhttp://10.0.0.5:8420/#join=AB") throw new Error("copied: " + taken);'
                        'if (document.activeElement.textContent !== "Copy the notice" || document.querySelector("textarea.sr")) throw new Error("the keyboard or the helper stayed behind");'
                        'document.execCommand = () => false; await click("Copy the notice"); await see("Select the text below");'
                        'if (![...document.querySelectorAll("dialog textarea")].some(t => t.value.startsWith("Order by"))) throw new Error("nothing to select");')
        self.assertEqual((got["errors"], got["stopped"]), ([], None))

    def test_a_list_pasted_from_a_spreadsheet_becomes_rows(self):
        got = self.look(r'''const same = (text, want, ...more) => { const got = JSON.stringify(table(text, ...more)); if (got !== JSON.stringify(want)) throw new Error(got); };
            same("Name\tPhone\r\nKim\t010-1\r\n\r\nLee \t 010-2\n", [["Kim", "010-1"], ["Lee", "010-2"]], ["name"]);
            same('"Kim, Ann","say ""hi""",3\nLee,,4', [["Kim, Ann", 'say "hi"', "3"], ["Lee", "", "4"]]);
            same('"two\nlines"\tx', [["two\nlines", "x"]]); same("Kim\nLee", [["Kim"], ["Lee"]]); same("5' 11\" tall;x", [["5' 11\" tall", "x"]]); same("  \n", []);
            same(csv([["Name", "Note"], ["Kim", 'a, "b"']]), [["Kim", 'a, "b"']], ["Name"]);''')
        self.assertEqual((got["errors"], got["stopped"]), ([], None))

    def test_bars_are_as_long_as_their_values(self):
        got = self.look('const b = bars([["This week", 40], ["Last week", 20, "20 h"], ["Before", 0]]); document.querySelector("main").replaceChildren(b);'
                        'const w = [...b.querySelectorAll("i")].map(i => i.style.getPropertyValue("--w")).join(); if (w !== "100%,50%,0%" || !b.textContent.includes("20 h")) throw new Error(w);'
                        'if (bars([]).children.length || bars([["a", 0]]).querySelector("i").style.getPropertyValue("--w") !== "0%") throw new Error("nothing to show");')
        self.assertEqual((got["errors"], got["looks"], got["stopped"]), ([], [], None))

    def test_a_date_and_time_are_one_field_and_an_absurd_year_is_refused(self):
        got = self.look('let sent = null; const at = Math.floor(new Date(2027, 0, 5, 21, 30).getTime() / 1000);'
                        'const f = form({fields: [{name: "at", label: "Closes", type: "moment", need: true}, {name: "day", label: "Day", type: "date"}], value: {at}, submit: v => { sent = v; }});'
                        'document.querySelector("main").replaceChildren(f); await click("Save"); if (!sent || sent.at !== "2027-01-05T21:30") throw new Error(JSON.stringify(sent));'
                        'sent = null; const day = f.querySelector("[name=day]"); day.value = "20270-01-05"; if (!day.value) day.type = "text", day.value = "0027-01-05"; await click("Save"); if (sent) throw new Error("the year 27 is taken");'
                        'day.value = "2027-01-05"; f.querySelector("[name=at]").value = ""; await click("Save"); if (sent) throw new Error("an empty time is taken");')
        self.assertEqual((got["errors"], got["looks"], got["stopped"]), ([], [], None))

    def test_the_keyboard_follows_an_entry_that_moves(self):
        got = self.look('const place = document.createElement("section"); document.querySelector("main").append(place); let order = ["a", "b", "c"];'
                        'const show = () => draw(place, el("h2", null, "Stages"), ...order.map(x => button("Next", () => { order = [...order.filter(y => y !== x), x]; show(); }, "", {"aria-label": "Next " + x})));'
                        'show(); const b = place.querySelector("button"); b.focus(); b.click(); await wait(50); const now = document.activeElement.getAttribute("aria-label"); if (now !== "Next a") throw new Error("the keyboard is on " + now);')
        self.assertEqual((got["errors"], got["stopped"]), ([], None))

    def test_the_keyboard_comes_back_to_the_entry_it_opened(self):
        got = self.look('for (const n of ["One", "Two"]) s.change(v => { v.items.push({id: Math.random(), name: n, place: "Shelf"}); return v; });'
                        'const second = [...document.querySelectorAll("li button")].filter(b => b.textContent === "Edit")[1]; second.focus(); second.click();'
                        'await fill("Thing", "Second"); await click("Save"); await see("Second saved."); await wait(100);'
                        'const at = document.activeElement; if (at.getAttribute("aria-label") !== "Edit Second") throw new Error("focus is on " + at.outerHTML.slice(0, 80));')
        self.assertEqual((got["errors"], got["stopped"]), ([], None))

    def test_the_keyboard_stays_in_the_list_when_its_last_entry_goes(self):
        # 5.0.0: with no like button left to go to, a removal sent the keyboard back to the top of the page.
        got = self.look('const at = () => document.activeElement.tagName; const place = document.createElement("section"); document.querySelector("main").append(place);'
                        'let left = ["a", "b"]; const show = () => draw(place, el("h2", null, "Things"), ...left.map(x => button("Remove", () => { left = left.filter(y => y !== x); show(); }, "", {"aria-label": "Remove " + x})));'
                        'show(); const press = async () => { const b = place.querySelector("button"); b.focus(); b.click(); await wait(50); };'
                        'await press(); if (document.activeElement.getAttribute("aria-label") !== "Remove b") throw new Error("after one: " + at());'
                        'await press(); if (at() !== "H2") throw new Error("after the last: " + at());'
                        'left = ["c"]; show(); const b = place.querySelector("button"); b.focus(); const d = dialog("Gone", d => [button("Do it", () => { left = []; show(); d.close(); })]);'
                        'await wait(50); await click("Do it"); await wait(100); if (!/^H/.test(at())) throw new Error("after the dialog: " + at());')
        self.assertEqual((got["errors"], got["stopped"]), ([], None))

    def test_a_long_label_never_widens_the_page(self):
        # 5.1.0: a next step of an ordinary sentence, shown as a label that could not wrap, made a phone page 476 px wide.
        got = self.look('const box = document.createElement("div"); box.style.width = "300px"; document.querySelector("main").append(box);'
                        'const words = ["Phone call with HR about the salary and the start date: Friday", "x".repeat(120), "Late"];'
                        'for (const inner of [box, box.appendChild(el("div", {class: "row"}))]) for (const w of words) { const t = el("span", {class: "tag"}, w); inner.append(t);'
                        ' if (t.getBoundingClientRect().right > box.getBoundingClientRect().right + 1) throw new Error("too wide: " + w.slice(0, 20)); }'
                        'if (box.querySelector(".tag:last-of-type").getClientRects().length !== 1) throw new Error("a short label breaks");')
        self.assertEqual((got["errors"], got["stopped"]), ([], None))

    def test_a_cleared_form_drops_its_picture_too_and_a_draft_keeps_an_added_choice(self):
        got = self.look('const dot = document.createElement("canvas"); dot.width = dot.height = 4; const png = await new Promise(r => dot.toBlob(r));'
                        'const sent = []; const f = form({clear: true, draft: "t", fields: [{name: "a", label: "A", need: true}, {name: "p", label: "P", type: "picture"}, {name: "d", label: "D", type: "file"},'
                        '{name: "c", label: "C", type: "check"}, {name: "r", label: "R", type: "select", options: ["x"], add: true}], submit: v => { sent.push(v); }});'
                        'document.querySelector("main").replaceChildren(f); const give = (q, file) => { const t = new DataTransfer(); t.items.add(file); const i = f.querySelector(`[name=${q}]`); i.files = t.files; i.dispatchEvent(new Event("change")); }; const come = async n => { for (let k = 0; sent.length < n && k < 100; k++) await wait(100); };'
                        'give("p", new File([png], "a.png", {type: "image/png"})); give("d", new File(["hello"], "a.txt", {type: "text/plain"}));'
                        'await fill("A", "one"); f.querySelector("[name=c]").checked = true; const r = f.querySelector("[name=r]"); r.value = "\u0001"; r.dispatchEvent(new Event("change"));'
                        'const extra = r.nextElementSibling; extra.value = "new"; extra.dispatchEvent(new Event("input", {bubbles: true}));'
                        'if (JSON.parse(sessionStorage.getItem("draft-t")).r !== "new") throw new Error("the added choice is not kept");'
                        'f.requestSubmit(); await come(1); await wait(100); await fill("A", "two"); f.requestSubmit(); await come(2);'
                        'if (!sent[0].p.startsWith("data:image/jpeg") || sent[0].d.name !== "a.txt" || !sent[0].c || sent[0].r !== "new") throw new Error("first: " + JSON.stringify(sent[0]).slice(0, 200));'
                        'if (sent[1].p || sent[1].d || sent[1].c || sent[1].r) throw new Error("second: " + JSON.stringify(sent[1]).slice(0, 200));')
        self.assertEqual((got["errors"], got["stopped"]), ([], None))

    def test_saving_waits_for_a_picture_still_being_read(self):
        got = self.look(
            'const dot = document.createElement("canvas"); dot.width = dot.height = 4; const png = await new Promise(r => dot.toBlob(r)); '
            'const real = window.createImageBitmap; window.createImageBitmap = async f => { await wait(700); return real(f); }; '
            'const sent = []; const f = form({clear: true, fields: [{name: "a", label: "A"}, {name: "p", label: "P", type: "picture"}, '
            '{name: "d", label: "D", type: "file"}], submit: v => { sent.push(v); }}); document.querySelector("main").replaceChildren(f); '
            'const give = (q, file) => { const t = new DataTransfer(); t.items.add(file); const i = f.querySelector(`[name=${q}]`); i.files = t.files; i.dispatchEvent(new Event("change")); }; '
            'const come = async n => { for (let k = 0; sent.length < n && k < 100; k++) await wait(100); }; '
            'const send = () => { f.requestSubmit(); f.requestSubmit(); }; const must = (ok, words) => { if (!ok) throw new Error(words + JSON.stringify(sent).slice(0, 200)); }; '
            'const picture = () => new File([png], "a.png", {type: "image/png"}); '
            'give("p", picture()); send(); await come(1); await wait(300); '
            'must(sent.length === 1 && sent[0].p.startsWith("data:image/jpeg"), "sent without its picture, or twice: "); '
            'send(); await come(2); await wait(900); must(sent.length === 2 && !sent[1].p && !f.values().p, "the picture came back: "); '
            'give("d", picture()); give("d", new File(["late"], "b.txt", {type: "text/plain"})); await wait(900); '
            'must(f.values().d.name === "b.txt", "an earlier file won: "); '
            'give("p", new File(["no picture"], "c.png", {type: "image/png"})); send(); await wait(1200); '
            'must(sent.length === 2 && f.querySelector("[name=p]").getAttribute("aria-invalid") === "true", "sent though it could not be read: "); '
            'send(); await come(3); must(sent.length === 3 && sent[2].d.name === "b.txt", "stuck: ");')
        self.assertEqual((got["errors"], got["stopped"]), ([], None))

    def test_a_month_typed_without_a_picker_is_put_in_order_or_refused(self):
        # Safari and Firefox have no picker for a month; '2026-9' was saved, and the page then took its own data for damaged.
        got = self.look('const sent = []; const make = type => { const real = document.createElement.bind(document); document.createElement = (...a) => { const n = real(...a); if (a[0] === "input") { const set = n.setAttribute.bind(n); n.setAttribute = (k, v) => set(k, k === "type" && v === type ? "text" : v); } return n; };'
                        'const f = form({clear: true, fields: [{name: "m", label: "When", type}], submit: v => { sent.push(v.m); }}); document.createElement = real; document.querySelector("main").replaceChildren(f); return f; };'
                        'const give = async (f, typed) => { const i = f.querySelector("[name=m]"); if (i.type !== "text") throw new Error("it has a picker: " + i.type); i.value = typed; f.requestSubmit(); await wait(60); return f.querySelector(".err:not([hidden])"); };'
                        'for (const [type, typed, saved] of [["month", "2026-9", "2026-09"], ["month", "2026년 9월", "2026-09"], ["month", "9/2026", "2026-09"], ["month", "202612", "2026-12"], ["date", "2026. 9. 5.", "2026-09-05"], ["time", "9:05", "09:05"]]) {'
                        ' const f = make(type); if (!f.querySelector("[name=m]").placeholder) throw new Error("no example for " + type); if (await give(f, typed) || sent.at(-1) !== saved) throw new Error(type + " " + typed + " became " + sent.at(-1)); }'
                        'const before = sent.length; for (const [type, typed] of [["month", "2026-13"], ["month", "Sept"], ["date", "2026-02-31"], ["date", "9/5/2026"], ["time", "오후 3:30"], ["time", "25:00"]]) {'
                        ' const err = await give(make(type), typed); if (!err || sent.length !== before) throw new Error(type + " took " + typed); }')
        self.assertEqual((got["errors"], got["stopped"]), ([], None))

    def test_a_unit_price_keeps_the_digits_it_was_typed_with(self):
        got = self.look(
            'const plain = s => s.replace(/[^0-9.,]/g, ""); '
            'const said = [money(33.335, "USD", 6), money(33.5, "USD", 6), money(33, "USD", 6), money(0.1 + 0.2, "USD", 6), money(33.335, "USD"), '
            'num(0.125, 6), num(0.125)].map(plain).join(" "); '
            'if (said !== "33.335 33.50 33 0.30 33.34 0.125 0.13") throw new Error(said);')
        self.assertEqual((got["errors"], got["stopped"]), ([], None))
        self.assertIn("`money(n, 'EUR', 6)`", (SKILL / "references" / "base-page.md").read_text(encoding="utf-8"))

    def test_a_choice_with_its_own_all_gets_no_dash(self):
        got = self.look(
            'const f = form({submit: () => {}, fields: [{name: "a", label: "A", type: "select", options: [["", "All"], ["x", "X"]]}, '
            '{name: "b", label: "B", type: "select", options: ["x"]}, {name: "c", label: "C", type: "select", options: ["x"], need: true}]}); '
            'const said = [...f.querySelectorAll("select")].map(s => [...s.options].map(o => o.text).join("/")).join(" "); '
            'if (said !== "All/X –/x –/x") throw new Error(said);')
        self.assertEqual((got["errors"], got["stopped"]), ([], None))

    def test_a_form_drawn_again_while_it_is_sent_comes_back_empty(self):
        got = self.look('let sent = 0, fail = false; const d = dialog("Entry", d => form({draft: "again", clear: true, value: {to: "keep"}, fields: [{name: "words", label: "Words", need: true}, {name: "to", label: "To", type: "select", options: ["keep", "done"]}],'
                        'submit: async v => { await wait(20); if (fail) throw {message: "No line."}; sent++; d.redraw(); }}));'
                        'await fill("Words", "Hello"); document.querySelector("dialog [name=to]").value = "done"; document.querySelector("dialog form").requestSubmit(); await wait(200);'
                        'if (sent !== 1 || document.querySelector("dialog [name=words]").value || document.querySelector("dialog [name=to]").value !== "keep") throw new Error("the old words are back");'
                        'fail = true; await fill("Words", "Second"); document.querySelector("dialog form").requestSubmit(); await see("No line.");'
                        'd.redraw(); if (document.querySelector("dialog [name=words]").value !== "Second") throw new Error("what was not sent is lost");')
        self.assertEqual((got["errors"], got["stopped"]), ([], None))

    def test_leaving_an_edit_asks_before_what_was_typed_is_lost(self):
        got = self.look('s.change(v => { v.items.push({id: 1, name: "Drill", place: "Shelf"}); return v; });'
                        'await click("Edit"); await click("Close"); await wait(50); if (document.querySelector("dialog")) throw new Error("asks for nothing");'
                        'await click("Edit"); await fill("Thing", "Saw"); await click("Close"); await see("Discard what you typed?"); await click("Cancel"); await wait(50);'
                        'if (document.querySelector("dialog [name=name]").value !== "Saw") throw new Error("lost");'
                        'await click("Close"); await click("Discard"); await wait(50); if (document.querySelector("dialog")) throw new Error("still open");')
        self.assertEqual((got["errors"], got["stopped"]), ([], None))

    def test_two_lists_do_not_share_a_search(self):
        got = self.look('const add = (id, sorts) => ({id, label: id, draw: () => search({sorts, show: v => [el("p", {}, "by " + v.sort)]})});'
                        'document.querySelector("#top").remove(); document.querySelector("main").remove();'
                        'const f = frame({title: "T", tabs: [add("one", [["due", "Due"], ["new", "New"]]), add("two", [["old", "Old"], ["new", "New"]])]}); f.draw();'
                        'await fill("#s-one", "abc"); f.go("two"); await see("by old"); if (document.getElementById("s-two").value) throw new Error("shared");'
                        'f.go("one"); if (document.getElementById("s-one").value !== "abc") throw new Error("forgotten");'
                        'if (!csv([[30.299999999999997]]).endsWith("30.3")) throw new Error(csv([[30.299999999999997]]));')
        self.assertEqual((got["errors"], got["stopped"]), ([], None))

    def test_pictures_have_room_of_their_own_and_come_back(self):
        got = self.look('const noise = () => { const c = document.createElement("canvas"), x = c.getContext("2d"); c.width = c.height = 420; const d = x.createImageData(420, 420); for (let i = 0; i < d.data.length; i += 65536) crypto.getRandomValues(d.data.subarray(i, i + 65536)); x.putImageData(d, 0, 0); return c.toDataURL(); };'
                        'const keep = fields => form({fields: [{name: "p", label: "P", type: "picture"}], submit() {}}); let first;'
                        'for (let n = 0; n < 12; n++) { const f = keep(); const blob = await (await fetch(noise())).blob(); const t = new DataTransfer(); t.items.add(new File([blob], "a.png", {type: "image/png"})); const i = f.querySelector("input"); i.files = t.files; i.dispatchEvent(new Event("change"));'
                        'for (let k = 0; k < 40 && !f.values().p; k++) await wait(50); const p = f.values().p; first = first || p; if (!s.change(v => { v.items.push({id: n, name: "T" + n, place: "Shelf", p}); return v; })) throw new Error("full at " + n); }'
                        'const raw = localStorage.getItem("lending"); if (raw.includes("data:image") || raw.length > 5000) throw new Error("the pictures are in the text: " + raw.length);'
                        'let drawn = 0; const again = local({key: "lending", fresh, clean, draw: () => { drawn++; }}); for (let k = 0; k < 40 && !drawn; k++) await wait(50);'
                        'if (again.v.items.length !== 12 || again.v.items[0].p !== first) throw new Error("they do not come back");'
                        'const db = await new Promise((ok, no) => { const r = indexedDB.open("lending-pictures"); r.onsuccess = () => ok(r.result); r.onerror = no; }); db.close();')
        self.assertEqual((got["errors"], got["stopped"]), ([], None))

    def test_pictures_that_cannot_be_read_are_never_saved_over(self):
        got = self.look('localStorage.setItem("lending", JSON.stringify({v: 1, places: ["Shelf"], items: [{id: 1, name: "Drill", place: "Shelf", p: "idb:x-1"}]}));'
                        'indexedDB.open = () => { throw new Error("refused"); }; let drawn = 0; const again = local({key: "lending", fresh, clean, draw: () => { drawn++; }}); for (let k = 0; k < 40 && !drawn; k++) await wait(50);'
                        'if (again.v.items.length !== 1) throw new Error("the entries are gone"); if (again.change(v => { v.items = []; return v; })) throw new Error("saved over the pictures");'
                        'if (!localStorage.getItem("lending").includes("idb:x-1")) throw new Error("the picture is forgotten"); await see("could not be loaded");')
        self.assertEqual((got["errors"], got["stopped"]), ([], None))

    def test_a_backup_is_offered_after_many_changes_until_one_is_saved(self):
        got = self.look('const add = n => { for (let i = 0; i < n; i++) s.change(v => { v.items.push({id: Math.random(), name: "Thing " + i, place: "Shelf"}); return v; }); };'
                        'const line = () => document.body.textContent.includes("not in a backup yet");'
                        'add(19); if (line()) throw new Error("asked too early");'
                        'add(1); if (!line()) throw new Error("never asked");'
                        'await click("Later"); add(19); if (line()) throw new Error("asked again at once");'
                        'add(1); if (!line()) throw new Error("later means never");'
                        's.backup(); add(30); if (line()) throw new Error("asked right after a backup");'
                        'if (!showDay(today(), true).includes(today().slice(0, 4))) throw new Error("no year");')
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
