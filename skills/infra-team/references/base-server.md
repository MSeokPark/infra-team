# The base for a server

`app_base.py` is a tested file that the check copies next to the product's server file, with `app-base.js`, `app-base.css` and `app-team.js` for the page and `start.command` and `start.bat`, which start the one `*_server.py` of their folder with a double click and open the browser, and `host.sh`, which runs it on a Linux server with HTTPS; the server file imports it and holds only its tables, its rules and its routes, and this text says all that is needed to use it, so never open or search it.

It already has, so write none of it and describe it in one line: the page with its headers, `/healthz`, the addresses it prints, an organiser's link with a key shown once, and a new one that opens by itself at each start with a double click, so that a lost one needs no terminal, an invitation address and its QR code without which nobody new joins, names with a cookie that scripts cannot read, a second device that comes in with a one-time code or when the organiser allows it, confirmation of new names, roles, passwords with scrypt, limits on writes and guesses, requests from other sites refused, body limits, one write transaction for each POST, history, settings, pictures, a copy of the data every day, kept for 14 days, which the organiser downloads or goes back to in the page, new columns added to older data at the start, and the commands `--host --port --data --open --https --new-key --backup --restore --remove --daily`.

## Server file

```python
"""Loans of the team's equipment. Start: python3 loans_server.py"""
from app_base import App, Refused, csv_file, now, today

app = App(
    "loans", "loans.html", lang="en", port=8420,
    settings={"name": "Equipment loans", "days": 14},
    roles={"member": "Member", "keeper": "Keeper"},     # the first is what a new name gets
    fields=[("team", "Team", 40, True)],                # asked with the name: key, label, longest, needed
    confirm=False,                                      # True: a new name waits for the organiser
    schema="""
CREATE TABLE IF NOT EXISTS things(id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, stock INTEGER NOT NULL, photo INTEGER);
CREATE TABLE IF NOT EXISTS loans(id INTEGER PRIMARY KEY AUTOINCREMENT, thing INTEGER NOT NULL REFERENCES things(id),
  person INTEGER NOT NULL REFERENCES people(id), who TEXT NOT NULL, at INTEGER NOT NULL, due TEXT NOT NULL, back INTEGER);
CREATE INDEX IF NOT EXISTS loans_open ON loans(thing, back);
""")


@app.get("state")                                       # joined with me, app, roles, share, now, people (organiser only)
def state(c):
    return {"things": c.rows("SELECT t.*, t.stock - (SELECT count(*) FROM loans WHERE thing=t.id AND back IS NULL) AS free FROM things t ORDER BY name"),
            "loans": c.rows("SELECT * FROM loans WHERE back IS NULL ORDER BY at")}


@app.post("things", who=("organiser", "keeper"), body=5_000_000)
def add_thing(c):
    c.db.execute("INSERT INTO things(name, stock, photo) VALUES(?,?,?)",
                 (c.text("name", "Name", 80), c.number("stock", "Pieces", 1, 999), c.picture("photo", "Photo")))


@app.get("photo/#")
def photo(c):
    return c.send_file(c.row("things", c.args[0])["photo"])


@app.post("things/#/borrow")
def borrow(c):
    thing = c.row("things", c.args[0])
    if c.db.execute("SELECT count(*) FROM loans WHERE thing=? AND back IS NULL", (thing["id"],)).fetchone()[0] >= thing["stock"]:
        raise Refused(f"{thing['name']}: none left.", status=409)
    c.db.execute("INSERT INTO loans(thing, person, who, at, due) VALUES(?,?,?,?,?)", (thing["id"], c.me["id"], c.me["name"], now(), today(c.settings["days"])))
    c.note(f"thing {thing['id']}", "borrowed")
    c.tell(f"{c.me['name']} borrowed {thing['name']}.")             # to the team's chat room, when the organiser connected one


@app.post("loans/#/return")
def give_back(c):
    loan = c.row("loans", c.args[0])
    c.allow(loan["person"] == c.me["id"] or c.me["organiser"])
    c.db.execute("UPDATE loans SET back=? WHERE id=? AND back IS NULL", (now(), loan["id"]))


@app.post("settings", who="organiser")
def settings(c):
    c.save_settings(name=c.text("name", "Name", 60), days=c.number("days", "Days", 1, 365))


@app.get("loans.csv", who="organiser")
def export(c):
    return csv_file("loans.csv", ["Thing", "Who"], [(r["name"], r["who"]) for r in c.rows(
        "SELECT t.name, l.who FROM loans l JOIN things t ON t.id=l.thing ORDER BY l.at")])


@app.daily("09:00")                                     # once a day; no c.me here
def remind(c):
    for loan in c.rows("SELECT l.who, t.name FROM loans l JOIN things t ON t.id=l.thing WHERE l.back IS NULL AND l.due=?", today()):
        c.tell(f"{loan['who']}: {loan['name']} is due back today.")


@app.remove
def remove(db, number):
    return db.execute("DELETE FROM loans WHERE id=?", (number,)).rowcount


if __name__ == "__main__":
    app.run()
```

- `who` is `"person"` (anyone with a name, the default), `"organiser"`, a role, several of them, `"anyone"`, or `"signed"`, which also needs the password entered within 12 hours, for decisions and money.
- The call `c` has `c.me` (`id name role organiser signed` and the fields), `c.args` (the numbers for each `#`), `c.query`, `c.db`, `c.settings`, and the checks `c.text(key, label, longest, need, lines)`, `c.number(key, label, low, high, need, whole)`, `c.choice(key, label, allowed)`, `c.day(key, label, need)`, `c.moment(key, label, need)` for a date and time as seconds, `c.picture(key, label)`, and `c.file(key, label)` for a picture or a document, both of which give a number for `c.send_file(number)` and need `body=7_000_000`; `c.row(table, id)` refuses what is gone, `c.rows(sql, ...)` gives dicts, `c.note(item, words)` keeps who did what and when, and `c.history(item)` gives it as a list of `{at, who, what}`, the oldest first.
- A name is only what someone typed, and once in, only the organiser changes it: never show or hand a person an entry because a name matches theirs; whoever enters it picks the person, and links an entry for somebody who joined later.
- `App(first=work)` fills the first start with `work(c)`; by default the app opens to every device on the same network, and `shared=False` keeps it to this computer; `invite=False` lets anyone who can open the address give a name, where by default only the invitation address does, which the start prints and the organiser can replace; `static=("rules.js",)` serves another file.
- Whoever has not joined gets the name of the app and no other setting, unless `state` is for `"anyone"`, which sends every setting to everyone, so an account number or a phone number never goes there.
- `today(add)`, `clock(seconds)`, which gives a `datetime`, `c.moment`, `work_due` and `@app.daily` go by the time zone of the app's people, `App(zone=9)` in hours or `zone="Europe/Berlin"`, which is Korea's when `lang="ko"`; never use the server's own, which is often UTC.
- What people wait for, such as a new request, an approval or what is due tomorrow, goes to the chat room with `c.tell`, since nobody watches a page all day; to grow the app later, add a column to its table with `NOT NULL DEFAULT` or without `NOT NULL`, and data already there gets it.
- Where names, homes or phone numbers are kept, the organiser can delete a finished round with them in the page, and a text made to be sent to others, such as a notice for a chat room, holds the address, `s.v.share` in the page, on a `copy` button.
- `work_due(start, hours, opens=9, closes=18, days=(0, 1, 2, 3, 4), holidays=())` gives the second when that many working hours have passed, with Monday as day 0 and holidays as `YYYY-MM-DD`.
- Its own tables, for a join: `people(id, name, role, organiser, state, created)` with `state` `ok`, `new` or `off` and the asked fields as JSON in `info`, `settings`, `history` and `files(id, name, kind)`; times are whole seconds.

## Page

`remote` takes the place of `local`, and the two scripts load as here, without an `onerror`, since this server allows no handler written into a tag; the rest is as in `base-page.md`:

```html
<script src="app-base.js"></script>
<script src="app-team.js"></script>
<script>
const s = remote({fields: [{name: 'team', label: 'Team', need: true, max: 40}], draw: () => page.draw(), waits: v => v.loans.length});
const page = s.frame = frame({
  title: () => s.v.app.name, notes: s.note, actions: () => s.alerts(),
  tabs: [{id: 'things', label: 'Things', draw: () => el('ul', {class: 'list'}, s.v.things.map(t => el('li', {},
      t.photo && photo('/api/photo/' + t.id, t.name), el('div', {class: 'grow'}, el('h2', {}, t.name), el('p', {class: 'mute'}, `${t.free} of ${t.stock} free`)),
      button('Borrow', () => s.send(`things/${t.id}/borrow`, {}, `${t.name} is yours.`), 'main', {disabled: !t.free}))))},
    {id: 'manage', label: 'Manage', when: () => s.v.me.organiser, draw: () => [el('section', {class: 'card stack'}, el('h2', {}, 'New thing'),
      form({fields: [{name: 'name', label: 'Name', need: true, max: 80}, {name: 'stock', label: 'Pieces', type: 'number', need: true, min: 1, max: 999}, {name: 'photo', label: 'Photo', type: 'picture', full: true}],
        submit: v => s.send('things', v, `${v.name} added.`)})), s.people(), s.care({chat: true}), el('a', {class: 'button', href: '/api/loans.csv'}, 'Spreadsheet')]},
    {id: 'me', label: 'Me', draw: () => s.mine()}],
});
s.start();
</script>
```

- `s.v` is the answer of `state`, loaded again when anyone changes something; `s.send(path, data, words)` writes, loads and draws; `api(path)` reads anything else, such as one entry for a dialog.
- `waits(v)` counts what waits for this person, which the tab's title shows and `s.alerts()` offers as a notification, which a browser allows only on the same computer or over HTTPS.
- A form field of the `type` `file` sends a picture or a document for `c.file`, and `attached(src, name)` shows it, large or as a download.
- `remote({look: v => nodes})` shows visitors something before they give a name, such as what is on sale, from a `state` for `"anyone"`.
- `s.people()` is the organiser's card with the address to share and its QR code, confirming, roles, codes and switching off, and `s.care({chat: true})` the one with the daily copies and, where the server calls `c.tell`, the chat room; `s.mine({password: true})` is a person's own; `s.signed(() => s.send(...))` asks for the password first.

## Test

```python
"""Run: python3 -m unittest test_loans.py"""
import unittest
from concurrent.futures import ThreadPoolExecutor
from app_base import Trial


class Loans(unittest.TestCase):
    def test_the_last_one_goes_to_one_person(self):
        with Trial("loans_server.py", team="IT") as t:
            self.assertEqual(t.organiser.post("things", name="Camera", stock=1)[0], 200)
            people = [t.person(f"P{n}", team="Sales") for n in range(20)]
            with ThreadPoolExecutor(20) as pool:
                got = sorted(status for status, _ in pool.map(lambda p: p.post("things/1/borrow"), people))
            self.assertEqual(got, [200] + [409] * 19)
            self.assertEqual(people[0].post("things", name="X", stock=1)[0], 403)
            t.restart()
            self.assertEqual(t.organiser.get("state")[1]["things"][0]["free"], 0)


if __name__ == "__main__":
    unittest.main()
```

`Trial` starts the real server on a free port with data in a temporary folder; test the product's own rules, not the base.
