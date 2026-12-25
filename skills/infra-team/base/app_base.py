"""Shared base of a small app for a team: page, sign-in, safety, history, pictures, backup, daily work, chat messages.

The product's own server file imports this one; both stay in the same folder. Standard library only, Python 3.9 or later.
"""
import argparse
import base64
import csv
import hashlib
import http.client
import io
import json
import os
import re
import secrets
import shutil
import signal
import socket
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import traceback
import urllib.request
import webbrowser
from contextlib import closing
from datetime import date, datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

HERE = Path(__file__).resolve().parent
CODE_CHARS = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
SIGNED_SECONDS = 12 * 3600
KEEP_DAYS = 14
WORDS = {
    "en": {
        "form": "{0}: this value cannot be used.", "need": "{0}: please fill this in.", "long": "{0}: at most {1} characters.",
        "pick": "{0}: please choose from the list.", "whole": "{0}: please enter a whole number.", "number": "{0}: please enter a number.",
        "range": "{0}: from {1} to {2}.", "day": "{0}: please enter a date.", "picture": "{0}: a JPG, PNG or WebP picture up to {1} MB.", "file": "{0}: a picture, PDF, text, CSV or office file up to {1} MB.",
        "name": "Please give your name first.", "wait": "The organiser has not confirmed your name yet.", "off": "This name is switched off. Ask the organiser.",
        "right": "You are not allowed to do this.", "sign": "Please enter your password first.", "gone": "This no longer exists.",
        "key": "The organiser link is wrong or was replaced by a new one.", "joined": "This device already has a name.",
        "invite": "Only the address the organiser sends lets you in, and it may have been replaced. Ask for it.",
        "taken": "This name is in use. If it is you, open “I already use this on another device” below; if not, add something to tell you apart.",
        "code": "The code is wrong or too old. Ask for a new one.", "password": "The password is wrong.", "short": "Password: at least 8 characters.",
        "last": "At least one organiser has to stay.", "busy": "The data is busy. Please try again in a moment.", "broke": "Something went wrong on the server.",
        "many": "Too many requests in a short time. Please try again in 10 minutes.", "length": "The request has no length.", "big": "This is too large to send.",
        "read": "The request could not be read.", "site": "Requests from another site are refused.", "address": "There is no such address.",
        "renamed": "Only the organiser changes a name, since others go by it.",
        "label_name": "Name", "about": "Small shared app", "h_host": "127.0.0.1 keeps it to this computer", "h_data": "folder of the data",
        "h_open": "open it in the browser too", "h_https": "a proxy serves this over HTTPS", "h_key": "make a new organiser link and end the old one", "h_backup": "copy the data safely, also while it runs",
        "h_restore": "put a backup back; stop the server first", "h_remove": "remove one entry by its number", "exists": "This file is there already. Choose another name.",
        "saved": "Backup saved: {0}", "bad": "This file is not a backup of this app.", "restored": "Restored. The data before it is kept at {0}", "running": "Stop the server first.",
        "none": "There is no entry {0}.", "removed": "Entry {0} was removed.", "newkey": "New organiser link: {0}", "port": "Port {0} cannot be used ({1}). Choose another with --port.",
        "here": "Open on this computer: {0}", "share": "Address for the others: {0}", "organiser": "Organiser link, shown only once: {0}",
        "given": "The organiser link was given at the first start. If it is lost, make a new one with --new-key.", "data": "Data folder: {0}", "stop": "Press Ctrl+C to stop.", "window": "It runs as long as this window is open. Close the window to stop it.",
        "already": "It is running already. Opening it in the browser.",
        "unknown": "Nobody goes by this name yet. Check the spelling, or start with it as a new person.", "asked": "Too many devices have asked for this name. Ask the organiser.",
        "moment": "{0}: please enter a date and a time.", "chat": "Address of the chat room", "chat_bad": "The address starts with https:// and comes from the chat program.",
        "chat_no": "The chat room did not take the message ({0}). Nothing was changed.", "chat_yes": "{0} is connected.", "nospace": "No daily backup: the disk is nearly full.",
        "h_daily": "do the work of the day now",
    },
    "ko": {
        "form": "{0}: 쓸 수 없는 값입니다.", "need": "{0}: 입력해 주세요.", "long": "{0}: {1}자까지 쓸 수 있습니다.",
        "pick": "{0}: 목록에서 골라 주세요.", "whole": "{0}: 정수를 입력해 주세요.", "number": "{0}: 숫자를 입력해 주세요.",
        "range": "{0}: {1}부터 {2}까지입니다.", "day": "{0}: 날짜를 입력해 주세요.", "picture": "{0}: {1}MB 이하의 JPG, PNG, WebP 사진만 됩니다.", "file": "{0}: {1}MB 이하의 사진, PDF, 텍스트, CSV, 문서 파일만 됩니다.",
        "name": "이름을 먼저 입력해 주세요.", "wait": "운영자가 아직 이름을 확인하지 않았습니다.", "off": "사용이 중지된 이름입니다. 운영자에게 문의해 주세요.",
        "right": "이 일을 할 권한이 없습니다.", "sign": "비밀번호를 먼저 입력해 주세요.", "gone": "이미 없어진 항목입니다.",
        "key": "운영자 링크가 틀렸거나 새 링크로 바뀌었습니다.", "joined": "이 기기에는 이미 등록된 이름이 있습니다.",
        "invite": "운영자가 보낸 초대 주소로만 들어올 수 있습니다. 주소가 바뀌었을 수 있으니 운영자에게 다시 받아 주세요.",
        "taken": "이미 쓰고 있는 이름입니다. 본인이면 아래 ‘다른 기기에서 이미 쓰고 있어요’를 누르고, 아니면 구분할 말을 붙여 주세요.",
        "code": "연결 코드가 틀렸거나 시간이 지났습니다. 새 코드를 받아 주세요.", "password": "비밀번호가 틀렸습니다.", "short": "비밀번호: 8자 이상이어야 합니다.",
        "last": "운영자가 한 명은 있어야 합니다.", "busy": "저장소가 바쁩니다. 잠시 뒤 다시 해 주세요.", "broke": "서버에 문제가 생겼습니다.",
        "many": "짧은 시간에 요청이 너무 많습니다. 10분 뒤 다시 해 주세요.", "length": "보낸 내용의 길이를 알 수 없습니다.", "big": "보낸 내용이 너무 큽니다.",
        "read": "보낸 내용을 읽을 수 없습니다.", "site": "다른 사이트에서 보낸 요청은 받지 않습니다.", "address": "없는 주소입니다.",
        "renamed": "이름은 다른 사람이 보고 확인하는 정보라 운영자만 바꿀 수 있습니다.",
        "label_name": "이름", "about": "함께 쓰는 작은 앱", "h_host": "127.0.0.1이면 이 컴퓨터에서만 열립니다", "h_data": "저장 폴더",
        "h_open": "브라우저도 함께 엽니다", "h_https": "앞단 프록시가 HTTPS로 제공합니다", "h_key": "운영자 링크를 새로 만들고 이전 링크를 끝냅니다", "h_backup": "실행 중에도 안전하게 백업합니다",
        "h_restore": "백업을 되돌립니다. 서버를 먼저 끄세요", "h_remove": "번호로 항목 하나를 지웁니다", "exists": "같은 이름의 파일이 이미 있습니다. 다른 이름을 적어 주세요.",
        "saved": "백업했습니다: {0}", "bad": "이 앱의 백업 파일이 아닙니다.", "restored": "되돌렸습니다. 이전 데이터는 여기에 남겨 두었습니다: {0}", "running": "서버를 먼저 끄세요.",
        "none": "{0}번 항목이 없습니다.", "removed": "{0}번 항목을 지웠습니다.", "newkey": "새 운영자 링크: {0}", "port": "{0}번 포트를 쓸 수 없습니다({1}). --port로 다른 번호를 적어 주세요.",
        "here": "이 컴퓨터에서 열기: {0}", "share": "함께 쓸 사람에게 보낼 주소: {0}", "organiser": "운영자 링크(이번 한 번만 표시): {0}",
        "given": "운영자 링크는 처음 시작할 때 드렸습니다. 잃어버렸다면 --new-key로 새로 만드세요.", "data": "저장 폴더: {0}", "stop": "끝내려면 Ctrl+C를 누르세요.", "window": "이 창이 열려 있는 동안 켜져 있습니다. 끄려면 이 창을 닫으세요.",
        "already": "이미 켜져 있어 브라우저로 엽니다.",
        "unknown": "아직 이 이름을 쓰는 사람이 없습니다. 이름을 확인하거나, 처음이면 이 이름으로 시작해 주세요.", "asked": "이 이름으로 요청한 기기가 너무 많습니다. 운영자에게 문의해 주세요.",
        "moment": "{0}: 날짜와 시각을 입력해 주세요.", "chat": "채팅방 주소", "chat_bad": "https://로 시작하는, 채팅 프로그램이 만들어 준 주소를 넣어 주세요.",
        "chat_no": "채팅방이 메시지를 받지 않았습니다({0}). 바뀐 것은 없습니다.", "chat_yes": "{0} 알림이 연결되었습니다.", "nospace": "디스크가 거의 차서 자동 백업을 하지 못했습니다.",
        "h_daily": "하루 한 번 하는 일을 지금 합니다",
    },
}
TABLES = """
CREATE TABLE IF NOT EXISTS people(id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, info TEXT NOT NULL DEFAULT '{}',
  role TEXT NOT NULL DEFAULT '', organiser INTEGER NOT NULL DEFAULT 0, state TEXT NOT NULL DEFAULT 'ok', password TEXT, created INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS devices(token TEXT PRIMARY KEY, person INTEGER NOT NULL REFERENCES people(id), signed INTEGER NOT NULL DEFAULT 0, created INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS asks(id INTEGER PRIMARY KEY AUTOINCREMENT, token TEXT NOT NULL UNIQUE, person INTEGER NOT NULL REFERENCES people(id), number INTEGER NOT NULL, created INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS codes(code TEXT PRIMARY KEY, person INTEGER NOT NULL REFERENCES people(id), expires INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS history(id INTEGER PRIMARY KEY AUTOINCREMENT, item TEXT NOT NULL, person INTEGER, who TEXT NOT NULL, what TEXT NOT NULL, at INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS history_item ON history(item);
CREATE TABLE IF NOT EXISTS files(id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, kind TEXT NOT NULL, bytes BLOB NOT NULL, person INTEGER, created INTEGER NOT NULL);
"""


class Refused(Exception):
    """A request the product says no to: the page shows the message, at the field when one is named."""

    def __init__(self, message, field=None, status=400):
        super().__init__(message)
        self.message, self.field, self.status = message, field, status


class Reply:
    """An answer that is not JSON, such as a file; a path as its body is sent from the disk and then removed."""

    def __init__(self, body, kind, filename=None):
        self.body, self.kind, self.filename = body, kind, filename


class Later:
    """What a route leaves until its change is saved, such as asking another server: `work()` gives the answer."""

    def __init__(self, work):
        self.work = work


def now():
    return int(time.time())


_zone = None  # where the app's people live; None is this computer's own time


def _find_zone(zone):
    """A number of hours from UTC, or a name such as "Europe/Berlin"; a computer that knows no names has its own time."""
    if zone is None or isinstance(zone, (int, float)):
        return None if zone is None else timezone(timedelta(hours=zone))
    try:
        from zoneinfo import ZoneInfo
        return ZoneInfo(zone)
    except (ImportError, KeyError, ValueError, OSError):
        return None


def clock(at=None):
    """The date and time where the app's people live, now or at `at` seconds."""
    return datetime.fromtimestamp(now() if at is None else at, _zone)


def today(add=0):
    return (clock().date() + timedelta(days=add)).isoformat()


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *_):
        return None


def _to_chat(address, words):
    """Send a line to the incoming webhook of a chat program, in the form each one documents."""
    host, more = (urlsplit(address).hostname or "").lower(), {}
    words = words.replace("<", "\u2039").replace(">", "\u203a").replace("@", "@\u200b")  # a name never calls everyone in the room
    body = {"text": words}
    if host.endswith(("discord.com", "discordapp.com")):
        body = {"content": words, "allowed_mentions": {"parse": []}}
    elif host.endswith("jandi.com"):
        body, more = {"body": words}, {"Accept": "application/vnd.tosslab.jandi-v2+json"}
    elif host.endswith((".office.com", ".azure.com", ".powerplatform.com")):
        body = {"type": "message", "attachments": [{"contentType": "application/vnd.microsoft.card.adaptive", "content": {
            "type": "AdaptiveCard", "version": "1.4", "body": [{"type": "TextBlock", "text": words, "wrap": True}]}}]}
    request = urllib.request.Request(address, json.dumps(body).encode(), {"Content-Type": "application/json", "User-Agent": "small-app", **more})
    with urllib.request.build_opener(_NoRedirect).open(request, timeout=10) as got:
        got.read(1000)


def digest(secret):
    return hashlib.sha256(secret.encode("utf-8", "replace")).hexdigest()


def csv_file(filename, head, rows):
    """A CSV a spreadsheet opens with its letters intact and never runs as a formula."""
    def cell(value):
        value = "" if value is None else round(value, 6) if isinstance(value, float) else value
        return "'" + value if isinstance(value, str) and value[:1] in tuple("=+-@\t\r") else value
    out = io.StringIO()
    csv.writer(out).writerows([[cell(v) for v in row] for row in [head, *rows]])
    return Reply(("\ufeff" + out.getvalue()).encode("utf-8", "replace"), "text/csv; charset=utf-8", filename)


def work_due(start, hours, opens=9, closes=18, days=(0, 1, 2, 3, 4), holidays=()):
    """The moment `hours` working hours after `start` (seconds), skipping nights, free days and `holidays` (YYYY-MM-DD)."""
    at, left = clock(start), timedelta(hours=hours)
    for _ in range(4000):
        first, last = (at.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(hours=h) for h in (opens, closes))
        if at.weekday() in days and at.date().isoformat() not in holidays and at < last:
            at = max(at, first)
            if at + left <= last:
                return int((at + left).timestamp())
            left -= last - at
        at = first + timedelta(days=1)
    return int(at.timestamp())


def _hash_password(password):
    salt = secrets.token_bytes(16)
    if hasattr(hashlib, "scrypt"):
        return "scrypt$" + salt.hex() + "$" + hashlib.scrypt(password.encode("utf-8", "replace"), salt=salt, n=2 ** 14, r=8, p=1).hex()
    return "pbkdf2$" + salt.hex() + "$" + hashlib.pbkdf2_hmac("sha256", password.encode("utf-8", "replace"), salt, 600000).hex()


def _password_ok(password, stored):
    kind, salt, known = stored.split("$")
    raw, salt = password.encode("utf-8", "replace"), bytes.fromhex(salt)
    got = hashlib.scrypt(raw, salt=salt, n=2 ** 14, r=8, p=1) if kind == "scrypt" else hashlib.pbkdf2_hmac("sha256", raw, salt, 600000)
    return secrets.compare_digest(got.hex(), known)


def lan_address():
    """This computer's address on its network; nothing is sent."""
    with closing(socket.socket(socket.AF_INET, socket.SOCK_DGRAM)) as probe:
        try:
            probe.connect(("192.0.2.1", 9))
            return probe.getsockname()[0]
        except OSError:
            return "127.0.0.1"


PICTURES = {"jpeg": b"\xff\xd8\xff", "png": b"\x89PNG\r\n\x1a\n", "webp": b"RIFF"}
DOCUMENTS = ("pdf", "txt", "log", "csv", "docx", "xlsx", "pptx", "hwp", "hwpx", "odt", "ods")


class _Limit:
    """How often one key did something in the last ten minutes."""

    def __init__(self, most):
        self.most, self.seen, self.lock = most, {}, threading.Lock()

    def full(self, key):
        with self.lock:
            old = time.monotonic() - 600
            self.seen = {k: v for k, v in ((k, [t for t in v if t > old]) for k, v in self.seen.items()) if v}
            return len(self.seen.get(key, ())) >= self.most

    def add(self, key):
        with self.lock:
            self.seen.setdefault(key, []).append(time.monotonic())


class Call:
    """One request: `db`, `me` (or None), `data` or `query`, `args` (the numbers in the path), and checks of what was sent."""

    def __init__(self, app, db, me, data=None, query=None, args=()):
        self.app, self.db, self.me, self.data, self.query, self.args = app, db, me, data or {}, query or {}, args
        self.cookie, self._settings, self.token, self.out = None, None, "", []

    def refuse(self, key, *values, field=None, status=400):
        return Refused(self.app.say(key, *values), field, status)

    def text(self, key, label, most=200, need=True, lines=False):
        value = self.data.get(key)
        value = "" if value is None else value
        if not isinstance(value, str):
            raise self.refuse("form", label, field=key)
        value = value.replace("\r\n", "\n")
        value = re.sub(r"[\x00-\x09\x0b-\x1f\x7f]" if lines else r"[\x00-\x1f\x7f]", " ", value).strip()
        try:
            value.encode("utf-8")
        except UnicodeError:
            raise self.refuse("form", label, field=key)
        if need and not value:
            raise self.refuse("need", label, field=key)
        if len(value) > most:
            raise self.refuse("long", label, most, field=key)
        return value

    def number(self, key, label, low=0, high=10 ** 9, need=True, whole=True):
        value = self.data.get(key)
        if value is None or value == "":
            if need:
                raise self.refuse("need", label, field=key)
            return None
        if isinstance(value, str):
            try:
                value = float(value.replace(",", "")) if "." in value or not whole else int(value.replace(",", ""))
            except ValueError:
                raise self.refuse("whole" if whole else "number", label, field=key)
        if isinstance(value, bool) or not isinstance(value, (int, float)) or value != value or abs(value) == float("inf") or (whole and value != int(value)):
            raise self.refuse("whole" if whole else "number", label, field=key)
        if not low <= value <= high:
            raise self.refuse("range", label, low, high, field=key)
        return int(value) if whole else value

    def choice(self, key, label, allowed, need=True):
        value = self.data.get(key)
        if not need and value in (None, ""):
            return ""
        if not isinstance(value, (str, int)) or isinstance(value, bool) or value not in allowed:
            raise self.refuse("pick", label, field=key)
        return value

    def day(self, key, label, need=True):
        value = self.data.get(key)
        if not need and value in (None, ""):
            return ""
        try:
            if not re.fullmatch(r"(19|20|21)\d\d-\d\d-\d\d", value):
                raise ValueError
            return date.fromisoformat(value).isoformat()
        except (TypeError, ValueError):
            raise self.refuse("day", label, field=key)

    def moment(self, key, label, need=True):
        """A date and time typed as YYYY-MM-DDTHH:MM where the app's people live, as whole seconds, or None."""
        value = self.data.get(key)
        if not need and value in (None, ""):
            return None
        try:
            if not re.fullmatch(r"(19|20|21)\d\d-\d\d-\d\dT\d\d:\d\d(:\d\d)?", value):
                raise ValueError
            return int(datetime.fromisoformat(value).replace(tzinfo=_zone).timestamp())
        except (TypeError, ValueError, OverflowError, OSError):
            raise self.refuse("moment", label, field=key)

    def picture(self, key, label, need=False, most_mb=3):
        """Keep a picture the page sent (its form shrinks it) and return its number, or None; the route needs a larger `body`."""
        value = self.data.get(key)
        if not value and not need:
            return None
        found = re.fullmatch(r"data:image/(jpeg|png|webp);base64,([A-Za-z0-9+/=]+)", value) if isinstance(value, str) else None
        try:
            raw = base64.b64decode(found[2], validate=True) if found else b""
        except ValueError:
            raw = b""
        if not raw or len(raw) > most_mb * 1024 * 1024 or not raw.startswith(PICTURES[found[1]]):
            raise self.refuse("picture", label, most_mb, field=key)
        return self._keep(key + "." + found[1].replace("jpeg", "jpg"), "image/" + found[1], raw)

    def file(self, key, label, need=False, most_mb=5):
        """Keep a picture or a document the page sent as {name, data} and return its number, or None."""
        value = self.data.get(key)
        if not value and not need:
            return None
        try:
            name = re.sub(r"[\x00-\x1f\x7f/\\]", "", value["name"].encode("utf-8", "ignore").decode("utf-8")).strip()[-120:]
            raw = base64.b64decode(value["data"].partition(";base64,")[2], validate=True)
        except (TypeError, KeyError, AttributeError, ValueError):
            name, raw = "", b""
        kind = next((f"image/{k}" for k, start in PICTURES.items() if raw.startswith(start)), "application/octet-stream")
        ending = name.rpartition(".")[2].lower()
        if not raw or len(raw) > most_mb * 1024 * 1024 or ending not in DOCUMENTS and (ending not in ("jpg", *PICTURES) or kind[:5] != "image"):
            raise self.refuse("file", label, most_mb, field=key)
        return self._keep(name, "application/octet-stream" if ending in DOCUMENTS else kind, raw)

    def _keep(self, name, kind, raw):
        return self.db.execute("INSERT INTO files(name, kind, bytes, person, created) VALUES(?,?,?,?,?)",
                               (name, kind, raw, self.me and self.me["id"], now())).lastrowid

    def send_file(self, number):
        """Answer with a kept file; the route has checked that this person may see the entry it belongs to."""
        row = self.db.execute("SELECT name, kind, bytes FROM files WHERE id=?", (number,)).fetchone()
        return Reply(row["bytes"], row["kind"], None if row["kind"].startswith("image/") else row["name"]) if row else self.missing()

    def row(self, table, number):
        """One row as a dict, or the answer that it no longer exists."""
        found = self.db.execute(f"SELECT * FROM {table} WHERE id=?", (number,)).fetchone()
        return dict(found) if found else self.missing()

    def rows(self, sql, *values):
        if len(values) == 1 and isinstance(values[0], (tuple, list)):
            values = values[0]
        return [dict(row) for row in self.db.execute(sql, values)]

    def missing(self):
        raise self.refuse("gone", status=404)

    def allow(self, yes):
        if not yes:
            raise self.refuse("right", status=403)

    def note(self, item, what):
        """Add a line to the history of an entry, such as `note("ticket 12", "...")`."""
        self.db.execute("INSERT INTO history(item, person, who, what, at) VALUES(?,?,?,?,?)",
                        (str(item), self.me and self.me["id"], self.me["name"] if self.me else "-", what, now()))

    def history(self, item):
        return self.rows("SELECT who, what, at FROM history WHERE item=? ORDER BY id", str(item))

    def tell(self, words):
        """Send a line to the chat room the organiser connected, once this change is saved; nothing happens without one."""
        self.out.append(" ".join(str(words).split())[:1500])

    @property
    def settings(self):
        if self._settings is None:
            self._settings = self.app.read_settings(self.db)
        return self._settings

    def save_settings(self, **values):
        for key, value in values.items():
            self.app.put(self.db, key, value)
        self._settings = None

    def sign_in(self, person, signed=False):
        token = secrets.token_urlsafe(32)
        self.db.execute("INSERT INTO devices VALUES(?,?,?,?)", (digest(token), person, now() + SIGNED_SECONDS if signed else 0, now()))
        self.cookie = token


class App:
    """The product: its tables, settings and routes."""

    def __init__(self, name, page, lang="en", port=8420, schema="", settings=None, roles=None, fields=(), confirm=False,
                 static=(), shared=True, first=None, invite=True, zone=None):
        self.name, self.page, self.lang, self.port = name, HERE / page, lang if lang in WORDS else "en", port
        self.schema, self.defaults, self.roles = schema, settings or {}, roles or {}
        self.fields, self.confirm, self.static, self.shared, self.first = tuple(fields), confirm, tuple(static), shared, first
        global _zone
        self.invite, _zone = invite, _find_zone(9 if zone is None and self.lang == "ko" else zone)
        self.routes, self.remover, self.version, self.data, self.jobs, self.backup_trouble = [], None, now(), None, [], ""
        self.post("join", "anyone", guess=True)(self._join)
        self.post("invite", "organiser")(lambda c: self.new_invite(c.db))
        self.post("claim", "person", guess=True)(self._claim)
        self.post("link", "anyone", guess=True)(self._link)
        self.post("code", "person")(self._code)
        self.post("me", "person")(self._me)
        self.post("password", "person", guess=True)(self._password)
        self.post("login", "person", guess=True)(self._login)
        self.post("logout", "anyone")(self._logout)
        self.post("people/#", "organiser")(self._people)
        self.post("ask", "anyone", guess=True)(self._ask)
        self.post("asks/#", "organiser")(self._asked)
        self.post("chat", "organiser")(self._chat)
        self.get("backup", "organiser")(self._download)
        self.post("bring-back", "organiser")(self._bring_back)

    def say(self, key, *values):
        return WORDS[self.lang][key].format(*values)

    # ----- what the product adds -----
    def get(self, path, who="person"):
        return lambda work: self._route("GET", path, who, 0, False, work)

    def post(self, path, who="person", body=64 * 1024, guess=False):
        return lambda work: self._route("POST", path, who, body, guess, work)

    def daily(self, at="09:00"):
        """`work(c)` runs once a day at that time, or when the server starts later that day; `c.me` is None."""
        def keep(work):
            if any(work.__name__ == name for name, _, _ in self.jobs):
                raise ValueError(f"two kinds of daily work are called {work.__name__}: one of them would never run")
            self.jobs.append((work.__name__, at, work))
            return work
        return keep

    def remove(self, work):
        """`work(db, number)` removes one entry for the command --remove and returns whether it was there."""
        self.remover = work
        return work

    def _route(self, method, path, who, body, guess, work):
        pattern = re.compile("/api/" + re.escape(path).replace(re.escape("#"), "([0-9]{1,12})"))
        self.routes.insert(0, (method, pattern, who, body, guess, work))
        return work

    # ----- data -----
    @property
    def file(self):
        return self.data / f"{self.name}.db"

    def open(self):
        db = sqlite3.connect(self.file, timeout=20, isolation_level=None)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        return db

    def prepare(self, folder):
        self.data = Path(folder).resolve()
        self.data.mkdir(parents=True, exist_ok=True)
        with closing(self.open()) as db:
            db.execute("PRAGMA journal_mode=WAL")
            self._shape(db)
            if not self.get_value(db, "invite_code"):
                self.new_invite(db)
            if self.first and not self.get_value(db, "first_done"):
                db.execute("BEGIN IMMEDIATE")
                self.first(Call(self, db, None))
                self.put(db, "first_done", True)
                db.execute("COMMIT")
        try:
            os.chmod(self.file, 0o600)
        except OSError:
            pass

    def _shape(self, db, keep=True):
        """Create the tables, and give data of an earlier version the columns it lacks, after a copy of it."""
        lacking = []
        with closing(sqlite3.connect(":memory:")) as fresh:
            fresh.executescript(TABLES + self.schema)
            for (table,) in fresh.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'").fetchall():
                there = {row[1] for row in db.execute(f'PRAGMA table_info("{table}")')}
                for _, name, kind, needed, value, _ in fresh.execute(f'PRAGMA table_info("{table}")').fetchall():
                    if there and name not in there:
                        empty = value if value is not None else "0" if re.search("INT|REAL|NUM", kind.upper()) else "''"
                        fixed = value is None or not re.search(r"[(A-Z]", value)  # such as CURRENT_TIMESTAMP, which cannot be added later
                        lacking.append(f'ALTER TABLE "{table}" ADD COLUMN "{name}" {kind}' + (f" NOT NULL DEFAULT {empty if fixed else 0}" if needed else f" DEFAULT {value}" if value is not None and fixed else ""))
        if lacking and keep:
            self._backup(before=True)
        for change in lacking:
            db.execute(change)
        db.executescript(TABLES + self.schema)

    def get_value(self, db, key):
        row = db.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return json.loads(row["value"]) if row else None

    def put(self, db, key, value):
        db.execute("INSERT INTO settings VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                   (key, json.dumps(value, ensure_ascii=False)))

    def read_settings(self, db):
        out = json.loads(json.dumps(self.defaults))
        out.update({r["key"]: json.loads(r["value"]) for r in db.execute("SELECT key, value FROM settings") if r["key"] in out})
        return out

    def new_key(self, db):
        key = secrets.token_urlsafe(32)
        self.put(db, "key_hash", digest(key))
        return key

    def new_invite(self, db):
        """The end of the address that lets new people in; those who are in already stay when it changes."""
        self.put(db, "invite_code", "".join(secrets.choice(CODE_CHARS) for _ in range(8)))

    # ----- backup and the work of each day -----
    def _copy_to(self, target):
        """One whole file that opens anywhere, also while others write; it has its name only once it is complete."""
        part = target.with_name(target.name + ".part")
        with closing(self.open()) as db, closing(sqlite3.connect(part)) as copy:
            os.chmod(part, 0o600)
            db.backup(copy)
        with closing(sqlite3.connect(part)) as copy:
            copy.execute("PRAGMA journal_mode=DELETE")
        for beside in ("-shm", "-wal"):
            Path(str(part) + beside).unlink(missing_ok=True)
        os.replace(part, target)

    def backups(self):
        found = sorted((self.data / "backups").glob(f"{self.name}-*.db"), key=lambda p: p.stat().st_mtime, reverse=True)
        return [{"name": p.name, "at": int(p.stat().st_mtime), "size": p.stat().st_size} for p in found]

    def _backup(self, before=False, spare=""):
        """The copy of the day, or one `before` a change; the oldest go, but never the `spare` one, which is about to be used."""
        folder = self.data / "backups"
        folder.mkdir(mode=0o700, exist_ok=True)
        size = sum(p.stat().st_size for p in self.data.glob(self.name + ".db*"))
        if shutil.disk_usage(folder).free < 3 * size + 50 * 1024 * 1024:
            raise OSError(self.say("nospace"))
        target, turn = folder / f"{self.name}-{today()}.db", 1
        while before and (turn == 1 or target.exists()):
            target, turn = folder / f"{self.name}-{today()}-before-{clock():%H%M%S}-{turn}.db", turn + 1
        self._copy_to(target)
        for old in [b for b in self.backups() if ("-before-" in b["name"]) == before][5 if before else KEEP_DAYS:]:
            if old["name"] != spare:
                (folder / old["name"]).unlink()

    def _day(self, force=False):
        """The backup and the daily work that are due, each once a day, also after one of them failed."""
        moment = clock()
        day = moment.date().isoformat()
        for name, at, work in [("-backup", "00:00", None), *self.jobs]:
            with closing(self.open()) as db:
                if not force and (moment.strftime("%H:%M") < at or self.get_value(db, "ran_" + name) == day):
                    continue
                if not work:
                    if not db.execute("SELECT 1 FROM people").fetchone():
                        continue  # nobody has used it yet
                    try:
                        self._backup()
                        self.backup_trouble = ""
                    except (OSError, sqlite3.Error) as error:
                        if str(error) != self.backup_trouble:
                            self.backup_trouble = str(error)
                            self.version += 1  # the organiser's page says so
                            print(self.backup_trouble, file=sys.stderr, flush=True)
                        continue  # tried again with the next round
                db.execute("BEGIN IMMEDIATE")
                c = Call(self, db, None)
                try:
                    if work:
                        work(c)
                except Exception:
                    traceback.print_exc()
                    db.execute("ROLLBACK")
                    db.execute("BEGIN IMMEDIATE")
                    c.out = []
                self.put(db, "ran_" + name, day)
                db.execute("COMMIT")
                self.version += 1
                self.send_out(c.out, wait=force)

    def _clockwork(self):
        while True:
            try:
                self._day()
            except sqlite3.Error as error:
                print(error, file=sys.stderr, flush=True)
            time.sleep(10)

    def send_out(self, lines, wait=False):
        """Hand the lines to the connected chat room, without making the person who caused them wait."""
        if not lines:
            return
        with closing(self.open()) as db:
            address = self.get_value(db, "chat")

        def send():
            for words in lines:
                try:
                    _to_chat(address, words)
                except (OSError, ValueError, http.client.HTTPException) as error:
                    print(self.say("chat_no", error), file=sys.stderr, flush=True)
        if address:
            work = threading.Thread(target=send, daemon=True)
            work.start()
            if wait:
                work.join()

    def _chat(self, c):
        address = c.text("address", self.say("chat"), 500, need=False)
        if not address:
            self.put(c.db, "chat", "")
            return None
        parts = urlsplit(address)
        if parts.scheme != "https" or not parts.hostname or parts.username:
            raise c.refuse("chat_bad", field="address")
        name = c.settings.get("name") or self.name

        def connect():
            try:
                _to_chat(address, self.say("chat_yes", name))
            except (OSError, ValueError, http.client.HTTPException) as error:
                raise Refused(self.say("chat_no", error), "address")
            with closing(self.open()) as db:
                self.put(db, "chat", address)
        return Later(connect)

    def _may_handle_data(self, c):
        if c.me["has_password"] and not c.me["signed"]:
            raise c.refuse("sign", field="password", status=403)

    def _download(self, c):
        self._may_handle_data(c)
        handle, path = tempfile.mkstemp(suffix=".db", dir=self.data)
        os.close(handle)
        self._copy_to(Path(path))
        return Reply(Path(path), "application/octet-stream", f"{self.name}-{today()}.db")

    def _bring_back(self, c):
        self._may_handle_data(c)
        name = c.choice("name", self.say("label_name"), [b["name"] for b in self.backups()])
        return Later(lambda: self._replace(self.data / "backups" / name, c.me))

    def _replace(self, source, who):
        """Put a backup in place of the live data while the server runs; who is in stays in, and what was there is kept."""
        self._backup(before=True, spare=source.name)
        with closing(self.open()) as db:
            devices = [tuple(r) for r in db.execute("SELECT d.token, d.signed, d.created, d.person, p.created FROM devices d JOIN people p ON p.id=d.person")]
            links = [(key, self.get_value(db, key)) for key in ("key_hash", "invite_code", "chat", "ran_-backup")]
            mine = tuple(db.execute("SELECT name, info, role, password, created FROM people WHERE id=?", (who["id"],)).fetchone())
            with closing(sqlite3.connect(f"{source.as_uri()}?immutable=1", uri=True)) as old:
                old.backup(db)
            self._shape(db, keep=False)
            db.execute("BEGIN IMMEDIATE")
            db.execute("DELETE FROM devices")
            db.execute("DELETE FROM asks")
            # the one who does this stays in as the organiser, also when they joined after the copy
            if not db.execute("UPDATE people SET organiser=1, state='ok' WHERE id=? AND created=?", (who["id"], mine[-1])).rowcount:
                new = db.execute("INSERT INTO people(name, info, role, password, created, organiser) VALUES(?,?,?,?,?,1)", mine).lastrowid
                db.executemany("INSERT INTO devices VALUES(?,?,?,?)", [(d[0], new, d[1], d[2]) for d in devices if d[3] == who["id"]])
                devices = [d for d in devices if d[3] != who["id"]]
            db.executemany("INSERT INTO devices SELECT ?,id,?,? FROM people WHERE id=? AND created=?", devices)
            for key, value in links:
                self.put(db, key, value)
            note = Call(self, db, None)
            note.me = {"id": None, "name": who["name"]}
            note.note("backup", source.name)
            db.execute("COMMIT")
            db.execute("PRAGMA journal_mode=WAL")

    # ----- people -----
    def person(self, row):
        return row and {"id": row["id"], "name": row["name"], **json.loads(row["info"]), "role": row["role"],
                        "organiser": bool(row["organiser"]), "state": row["state"], "has_password": bool(row["password"])}

    def who(self, db, token):
        row = token and db.execute("SELECT p.*, d.signed AS until FROM devices d JOIN people p ON p.id=d.person WHERE d.token=?",
                                   (digest(token),)).fetchone()
        me = self.person(row) if row else None
        if me:
            me["signed"], me["token"] = row["until"] > now(), digest(token)
        return me

    def check(self, me, who):
        if who == "anyone":
            return
        if not me:
            raise Refused(self.say("name"), status=401)
        if me["state"] != "ok":
            raise Refused(self.say("wait" if me["state"] == "new" else "off"), status=403)
        roles = (who,) if isinstance(who, str) else tuple(who)
        if "person" not in roles and not (me["organiser"] and "organiser" in roles) and me["role"] not in roles and "signed" not in roles:
            raise Refused(self.say("right"), status=403)
        if "signed" in roles and not me["signed"]:
            raise Refused(self.say("sign"), "password", 403)

    def _key(self, c):
        key = c.data.get("key")
        if not isinstance(key, str) or not secrets.compare_digest(digest(key), self.get_value(c.db, "key_hash") or ""):
            raise Refused(self.say("key"), status=403)

    def _name(self, c, mine=0):
        name = c.text("name", self.say("label_name"), 40)
        for row in c.db.execute("SELECT id, name FROM people WHERE state<>'off' AND id<>?", (mine,)):
            if "".join(row["name"].split()).casefold() == "".join(name.split()).casefold():
                raise Refused(self.say("taken"), "name", 409)
        return name

    def _info(self, c):
        return json.dumps({key: c.text(key, label, most, need) for key, label, most, need in self.fields}, ensure_ascii=False)

    def _invited(self, c):
        if self.invite and not secrets.compare_digest(digest(str(c.data.get("invite")).strip().upper()), digest(self.get_value(c.db, "invite_code"))):
            raise c.refuse("invite", field="invite", status=403)

    def _known(self, c, only=""):
        """The person of the name that was sent, however it is spaced and written."""
        name = "".join(c.text("name", self.say("label_name"), 40).split()).casefold()
        return next((r["id"] for r in c.db.execute("SELECT id, name FROM people WHERE state='ok' " + only) if "".join(r["name"].split()).casefold() == name), None)

    def _ask(self, c):
        """Another device of someone who is in: the organiser lets it in after comparing the number it shows."""
        if c.me:
            raise c.refuse("joined", status=409)
        self._invited(c)
        person = self._known(c)
        if not person:
            raise c.refuse("unknown", field="name")
        c.db.execute("DELETE FROM asks WHERE created<? OR token=?", (now() - 86400, digest(c.token)))
        if c.db.execute("SELECT count(*) FROM asks WHERE person=?", (person,)).fetchone()[0] >= 3:
            raise c.refuse("asked", field="name", status=429)
        c.cookie = secrets.token_urlsafe(32)
        c.db.execute("INSERT INTO asks(token, person, number, created) VALUES(?,?,?,?)", (digest(c.cookie), person, 10 + secrets.randbelow(90), now()))

    def _asked(self, c):
        ask = c.row("asks", c.args[0])
        c.db.execute("DELETE FROM asks WHERE id=?", (ask["id"],))
        if c.data.get("ok") is True and ask["created"] > now() - 86400:
            person = c.row("people", ask["person"])
            c.allow(person["state"] == "ok")
            c.db.execute("INSERT INTO devices VALUES(?,?,0,?)", (ask["token"], person["id"], now()))
            c.note("people", f"{person['name']}: +1 device")

    def _join(self, c):
        if c.me:
            raise c.refuse("joined", status=409)
        c.db.execute("DELETE FROM asks WHERE token=?", (digest(c.token),))
        organiser = bool(c.data.get("key"))
        if organiser:
            self._key(c)
            mine = self._known(c, "AND organiser=1")
            if mine:  # an organiser whose browser forgot them comes back with the link instead of being told the name is taken
                return c.sign_in(mine)
        else:
            self._invited(c)
        name, info = self._name(c), self._info(c)
        state = "new" if self.confirm and not organiser else "ok"
        role = next(iter(self.roles), "")
        c.sign_in(c.db.execute("INSERT INTO people(name, info, role, organiser, state, created) VALUES(?,?,?,?,?,?)",
                               (name, info, role, organiser, state, now())).lastrowid)

    def _claim(self, c):
        self._key(c)
        c.db.execute("UPDATE people SET organiser=1 WHERE id=?", (c.me["id"],))

    def _code(self, c):
        person = c.me["id"]
        if c.data.get("person") not in (None, person):
            c.allow(c.me["organiser"])
            person = c.row("people", c.number("person", "ID"))["id"]
        code = "".join(secrets.choice(CODE_CHARS) for _ in range(8))
        c.db.execute("DELETE FROM codes WHERE person=? OR expires<?", (person, now()))
        c.db.execute("INSERT INTO codes VALUES(?,?,?)", (digest(code), person, now() + 1800))
        return {"code": code[:4] + "-" + code[4:]}

    def _link(self, c):
        code = re.sub(r"[\s-]", "", c.text("code", "Code", 20)).upper()
        row = c.db.execute("SELECT person FROM codes WHERE code=? AND expires>=?", (digest(code), now())).fetchone()
        if not row:
            raise c.refuse("code", field="code")
        c.db.execute("DELETE FROM codes WHERE code=?", (digest(code),))
        if c.me:
            c.db.execute("DELETE FROM devices WHERE token=?", (c.me["token"],))
        c.sign_in(row["person"])

    def _me(self, c):
        # A name nobody checks again must not turn into a colleague's: whoever could change it would be taken for them.
        name = self._name(c, c.me["id"]) if "name" in c.data else c.me["name"]
        if name != c.me["name"]:
            if not c.me["organiser"]:
                raise c.refuse("renamed", field="name", status=403)
            c.note("people", f"{c.me['name']} -> {name}")
        c.db.execute("UPDATE people SET name=?, info=? WHERE id=?", (name, self._info(c), c.me["id"]))

    def _logout(self, c):
        c.db.execute("DELETE FROM devices WHERE token=?", (digest(c.token),))
        c.db.execute("DELETE FROM asks WHERE token=?", (digest(c.token),))
        c.cookie = ""

    def _sign(self, c):
        c.db.execute("UPDATE devices SET signed=? WHERE token=?", (now() + SIGNED_SECONDS, c.me["token"]))

    def _login(self, c):
        stored = c.db.execute("SELECT password FROM people WHERE id=?", (c.me["id"],)).fetchone()["password"]
        password = c.data.get("password")
        if not stored or not isinstance(password, str) or not _password_ok(password[:200], stored):
            raise c.refuse("password", field="password", status=403)
        self._sign(c)

    def _password(self, c):
        password = c.data.get("password")
        if c.me["has_password"] and not c.me["signed"]:
            raise c.refuse("sign", field="password", status=403)
        if not isinstance(password, str) or not 8 <= len(password) <= 200:
            raise c.refuse("short", field="password")
        c.db.execute("UPDATE people SET password=? WHERE id=?", (_hash_password(password), c.me["id"]))
        c.db.execute("UPDATE devices SET signed=0 WHERE person=?", (c.me["id"],))
        self._sign(c)

    def _people(self, c):
        row = c.row("people", c.args[0])
        put = {}
        if "name" in c.data:
            put["name"] = self._name(c, row["id"])
        if "state" in c.data:
            put["state"] = c.choice("state", self.say("label_name"), ("ok", "off"))
        if "role" in c.data:
            put["role"] = c.choice("role", self.say("label_name"), self.roles)
        if "organiser" in c.data:
            put["organiser"] = int(c.data["organiser"] is True)
        if c.data.get("reset") is True:
            put["password"] = None
        for key, value in put.items():
            c.db.execute(f"UPDATE people SET {key}=? WHERE id=?", (value, row["id"]))
        if put.get("state") == "off":
            c.db.execute("DELETE FROM devices WHERE person=?", (row["id"],))
            c.db.execute("DELETE FROM asks WHERE person=?", (row["id"],))
        if "password" in put:
            c.db.execute("UPDATE devices SET signed=0 WHERE person=?", (row["id"],))
        if row["organiser"] and not c.db.execute("SELECT 1 FROM people WHERE organiser=1 AND state='ok'").fetchone():
            raise c.refuse("last", status=409)
        c.note("people", f"{row['name']}: " + ", ".join(f"{k}={'-' if k == 'password' else v}" for k, v in put.items()))

    def state(self, c, server, everyone=False):
        """What every page gets. Before someone has joined that is the app's name and no other setting, such as a bank account."""
        me = c.me and {k: v for k, v in c.me.items() if k != "token"}
        known = everyone or me and me["state"] == "ok"
        out = {"me": me, "app": c.settings if known else {"name": c.settings.get("name", "")}, "roles": self.roles, "share": server.share, "now": now(), "version": self.version, "invite": self.invite}
        if me and me["organiser"] and me["state"] == "ok":
            if self.invite:
                out["invite"] = self.get_value(c.db, "invite_code")
            out["people"] = [self.person(r) for r in c.db.execute("SELECT * FROM people ORDER BY state='new' DESC, name")]
            out["asks"] = c.rows("SELECT a.id, a.number, a.created AS at, p.name FROM asks a JOIN people p ON p.id=a.person WHERE a.created>? ORDER BY a.id", now() - 86400)
            out["backups"], out["backup_trouble"] = self.backups(), self.backup_trouble
            out["chat"] = urlsplit(self.get_value(c.db, "chat") or "").hostname or ""
        if not me and c.token:
            ask = c.rows("SELECT a.number, p.name FROM asks a JOIN people p ON p.id=a.person WHERE a.token=? AND a.created>?", digest(c.token), now() - 86400)
            out["asked"] = ask[0] if ask else None
        return out

    # ----- running it -----
    def run(self, argv=None):
        say = self.say
        for stream in (sys.stdout, sys.stderr):
            if hasattr(stream, "reconfigure"):
                stream.reconfigure(encoding="utf-8", errors="replace")
        p = argparse.ArgumentParser(description=say("about"))
        p.add_argument("--host", default="0.0.0.0" if self.shared else "127.0.0.1", help=say("h_host"))
        p.add_argument("--port", type=int, default=self.port)
        p.add_argument("--data", default=str(HERE / "data"), help=say("h_data"))
        p.add_argument("--open", action="store_true", help=say("h_open"))
        p.add_argument("--https", action="store_true", help=say("h_https"))
        p.add_argument("--new-key", action="store_true", help=say("h_key"))
        p.add_argument("--backup", metavar="FILE", help=say("h_backup"))
        p.add_argument("--restore", metavar="FILE", help=say("h_restore"))
        p.add_argument("--daily", action="store_true", help=say("h_daily"))
        if self.remover:
            p.add_argument("--remove", metavar="N", type=int, help=say("h_remove"))
        a = p.parse_args(argv)
        if a.restore:
            return self._restore(Path(a.restore), Path(a.data))
        self.prepare(a.data)
        if a.daily:
            return self._day(force=True)
        everyone = a.host in ("", "0.0.0.0")
        local = f"http://{'127.0.0.1' if everyone else a.host}:{a.port}/"
        with closing(self.open()) as db:
            if a.backup:
                if Path(a.backup).exists():
                    sys.exit(say("exists"))
                with closing(sqlite3.connect(a.backup)) as copy:
                    db.backup(copy)
                os.chmod(a.backup, 0o600)
                return print(say("saved", a.backup))
            if a.new_key:
                return print(say("newkey", f"{local}#key={self.new_key(db)}"))
            if self.remover and a.remove is not None:
                db.execute("BEGIN IMMEDIATE")
                gone = 0 < a.remove < 10 ** 12 and self.remover(db, a.remove)
                db.execute("COMMIT")
                return print(say("removed", a.remove)) if gone else sys.exit(say("none", a.remove))
        for port in range(a.port, a.port + (20 if a.open else 1)):  # opened with a double click, it finds a free one
            try:
                server = Server((a.host, port), self, a.https)
                break
            except OSError as error:
                why, there = error.strerror, f"http://{'127.0.0.1' if everyone else a.host}:{port}/"
                if a.open and self._runs(there):  # opened twice: show the one that runs
                    webbrowser.open(there)
                    return print(say("already"))
        else:
            sys.exit(say("port", a.port, why))
        with closing(self.open()) as db:
            invited = f"#join={self.get_value(db, 'invite_code')}" if self.invite else ""
            print(say("here", server.local + invited))
            # opened with a double click it is the owner of the data who starts it, so a lost link never needs a terminal
            first = "" if self.get_value(db, "key_hash") and not a.open else f"{server.local}#key={self.new_key(db)}"
            print(say("organiser", first) if first else say("given"))
            if everyone:
                print(say("share", server.share + invited))
        print(say("data", self.data))
        print(say("window" if a.open else "stop"), flush=True)
        if a.open:  # the port is bound, so the browser waits until the server answers
            threading.Timer(0.3, webbrowser.open, [first or server.local]).start()
        held = self.open()  # stays open while the server runs, so that --restore sees that it does
        try:
            held.execute("SELECT count(*) FROM settings").fetchone()
            signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
            threading.Thread(target=self._clockwork, daemon=True).start()
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            held.close()
            server.server_close()

    def _runs(self, address):
        try:
            with urllib.request.urlopen(address + "healthz", timeout=2) as got:
                return json.loads(got.read(1000)).get("app") == self.name
        except (OSError, ValueError, AttributeError, http.client.HTTPException):
            return False

    def _restore(self, source, folder):
        self.data = folder.resolve()
        try:
            with closing(sqlite3.connect(f"{source.resolve().as_uri()}?immutable=1", uri=True)) as db:
                sound = db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
                sound = sound and {"people", "settings"} <= {r[0] for r in db.execute("SELECT name FROM sqlite_master")}
        except sqlite3.Error:
            sound = False
        if not sound:
            sys.exit(self.say("bad"))
        self.data.mkdir(parents=True, exist_ok=True)
        kept = self.data / f"{self.name}-before-{datetime.now():%Y%m%d-%H%M%S}.db"
        if self.file.exists():
            try:
                with closing(self.open()) as db:  # leaves one whole file, and fails while a server holds it
                    db.execute("PRAGMA busy_timeout=500")
                    if db.execute("PRAGMA journal_mode=DELETE").fetchone()[0] != "delete":
                        sys.exit(self.say("running"))
            except sqlite3.OperationalError:
                sys.exit(self.say("running"))
            os.replace(self.file, kept)
        with closing(sqlite3.connect(source)) as db, closing(sqlite3.connect(self.file)) as copy:
            db.backup(copy)
        print(self.say("restored", kept) if kept.exists() else self.say("saved", self.file))


class Server(ThreadingHTTPServer):
    request_queue_size = 128
    daemon_threads = True
    allow_reuse_address = os.name != "nt"

    def __init__(self, address, app, https=False):
        self.app, self.https = app, https
        self.writes, self.misses, self.logins = _Limit(600), _Limit(50), _Limit(10)
        super().__init__(address, Handler)
        host, port = address[0], self.server_address[1]
        everyone = host in ("", "0.0.0.0")
        self.local = f"http://{'127.0.0.1' if everyone else host}:{port}/"
        self.share = f"http://{lan_address()}:{port}/" if everyone else self.local

    def server_bind(self):  # without the name lookup of http.server, which takes seconds where DNS is slow
        self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1 if self.allow_reuse_address else 0)
        self.socket.bind(self.server_address)
        self.server_address = self.socket.getsockname()
        self.server_name, self.server_port = self.server_address[:2]


class Handler(BaseHTTPRequestHandler):
    timeout = 20
    server_version, sys_version = "App", ""
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    def send(self, status, body, kind="application/json; charset=utf-8", extra=()):
        if not isinstance(body, bytes):
            body = json.dumps(body, ensure_ascii=False).encode("utf-8", "replace")
        self.send_response(status)
        for key, value in (("Content-Type", kind), ("Content-Length", str(len(body))), ("Cache-Control", "no-store"),
                           ("X-Content-Type-Options", "nosniff"), ("Referrer-Policy", "no-referrer"), ("X-Frame-Options", "DENY"), *extra):
            self.send_header(key, value)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def answer(self, got, cookie=None):
        extra = []
        if cookie is not None:
            extra.append(("Set-Cookie", f"{self.server.app.name}={cookie}; Path=/; HttpOnly; SameSite=Strict; Max-Age={31536000 if cookie else 0}"
                          + ("; Secure" if self.server.https else "")))
        if isinstance(got, Reply):
            if got.filename:
                extra.append(("Content-Disposition", "attachment; filename*=UTF-8''" + "".join(
                    chr(b) if chr(b).isalnum() and b < 128 or b in b"-_." else f"%{b:02X}" for b in got.filename.encode("utf-8"))))
            if isinstance(got.body, Path):
                return self.send_disk(got, extra)
            return self.send(200, got.body, got.kind, extra)
        self.send(200, {} if got is None else got, extra=extra)

    def send_disk(self, got, extra):
        try:
            with open(got.body, "rb") as source:
                self.send_response(200)
                for key, value in (("Content-Type", got.kind), ("Content-Length", str(os.fstat(source.fileno()).st_size)), ("Cache-Control", "no-store"), ("X-Content-Type-Options", "nosniff"), *extra):
                    self.send_header(key, value)
                self.end_headers()
                if self.command != "HEAD":
                    shutil.copyfileobj(source, self.wfile, 1024 * 1024)
        finally:
            got.body.unlink()

    def token(self):
        for part in self.headers.get("Cookie", "").split(";"):
            key, _, value = part.strip().partition("=")
            if key == self.server.app.name:
                return value
        return ""

    def guard(self, work):
        app = self.server.app
        try:
            work(app)
        except Refused as no:
            self.send(no.status, {"error": no.message, "field": no.field})
        except (ConnectionError, TimeoutError, socket.timeout):
            self.close_connection = True
        except Exception as error:
            traceback.print_exc()
            busy = isinstance(error, sqlite3.OperationalError) and ("locked" in str(error) or "busy" in str(error))
            self.send(503 if busy else 500, {"error": app.say("busy" if busy else "broke")})

    def do_GET(self):
        self.guard(self.read)

    do_HEAD = do_GET

    def do_POST(self):
        self.guard(self.write)

    def find(self, app, method, path):
        for wanted, pattern, who, body, guess, work in app.routes:
            found = wanted == method and pattern.fullmatch(path)
            if found:
                return who, body, guess, work, tuple(int(n) for n in found.groups())
        return None

    def page(self, app):
        text = app.page.read_text(encoding="utf-8")
        hashes = " ".join("'sha256-" + base64.b64encode(hashlib.sha256(s.encode()).digest()).decode() + "'"
                          for s in re.findall(r"<script(?![^>]*\ssrc=)[^>]*>(.*?)</script>", text, re.S))
        policy = (f"default-src 'none'; script-src 'self' {hashes}; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; "
                  "connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
        self.send(200, text.encode(), "text/html; charset=utf-8", [("Content-Security-Policy", policy)])

    def read(self, app):
        path, _, raw = self.path.partition("?")
        if path == "/":
            return self.page(app)
        kinds = {".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8", ".svg": "image/svg+xml", ".png": "image/png"}
        if path[1:] in ("app-base.js", "app-base.css", "app-team.js", *app.static) and Path(path).suffix in kinds:
            return self.send(200, (HERE / path[1:]).read_bytes(), kinds[Path(path).suffix])
        if path == "/api/version":
            return self.send(200, {"version": app.version})
        with closing(app.open()) as db:
            if path == "/healthz":
                db.execute("SELECT 1 FROM settings").fetchone()
                return self.send(200, {"ok": True, "app": app.name})
            try:
                query = {k: v[0] for k, v in parse_qs(raw, max_num_fields=30).items()}
            except ValueError:
                raise Refused(app.say("read"))
            db.execute("BEGIN")
            found, me = self.find(app, "GET", path), app.who(db, self.token())
            if path == "/api/state":
                c = Call(app, db, me, query=query)
                c.token = self.token()
                base = app.state(c, self.server, bool(found) and found[0] == "anyone")
                if found and me and me["state"] == "ok" or found and found[0] == "anyone":
                    base.update(found[3](c) or {})
                return self.send(200, base)
            if not found:
                raise Refused(app.say("address"), status=404)
            app.check(me, found[0])
            self.answer(found[3](Call(app, db, me, query=query, args=found[4])))

    def body(self, app, most):
        size = self.headers.get("Content-Length", "")
        if not re.fullmatch(r"[0-9]{1,12}", size):
            self.close_connection = True
            raise Refused(app.say("length"))
        size = int(size)
        if size > most:
            self.close_connection = True
            left = min(size, 8 * 1024 * 1024)
            while left > 0:
                part = self.rfile.read(min(left, 65536))
                if not part:
                    break
                left -= len(part)
            raise Refused(app.say("big"), status=413)
        try:
            data = json.loads(self.rfile.read(size).decode("utf-8"))
        except (ValueError, RecursionError):
            data = None
        if not isinstance(data, dict):
            raise Refused(app.say("read"))
        return data

    def visitor(self):
        """The visitor's address: behind the proxy that `--https` stands for, the last one it added."""
        named = self.headers.get("X-Forwarded-For", "").split(",")[-1].strip() if self.server.https else ""
        return named[:64] or self.client_address[0]

    def write(self, app):
        found = self.find(app, "POST", self.path.partition("?")[0])
        data = self.body(app, found[1] if found else 64 * 1024)
        origin = self.headers.get("Origin")
        try:
            same = origin is None or urlsplit(origin).netloc == self.headers.get("Host", "")
        except ValueError:
            same = False
        if not same or self.headers.get("Content-Type", "").split(";")[0].strip().lower() != "application/json":
            raise Refused(app.say("site"), status=403)
        if not found:
            raise Refused(app.say("address"), status=404)
        who, _, guess, work, args = found
        address, server = self.visitor(), self.server
        with closing(app.open()) as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                me = app.who(db, self.token())
                account = guess and me and me["id"]
                writer = me["id"] if me else address  # an office behind one address is many people
                if server.writes.full(writer) or guess and server.misses.full(address) or account and server.logins.full(account):
                    raise Refused(app.say("many"), status=429)
                app.check(me, who)
                c = Call(app, db, me, data=data, args=args)
                c.token = self.token()
                got = work(c)
                db.execute("COMMIT")
            except BaseException as no:
                db.execute("ROLLBACK")
                if guess and isinstance(no, Refused) and no.status in (400, 403) and no.field != "name":
                    server.misses.add(address)
                    if account:
                        server.logins.add(account)
                raise
        server.writes.add(writer)
        app.version += 1
        app.send_out(c.out)
        if isinstance(got, Later):
            got = got.work()
            app.version += 1
        self.answer(got, c.cookie)


class Trial:
    """For tests: the product's real server on a free port with its data in a temporary folder.

    `with Trial("desk_server.py") as t:` then `t.organiser`, `t.person("Kim", dept="Sales")` and on each `.get("state")`,
    `.post("tickets", title="...")`, both giving (status, data); `t.restart()` keeps the data.
    """

    class Person:
        def __init__(self, port, said=()):
            self.port, self.said, self.cookie = port, said, ""

        def ask(self, method, path, body=None, **headers):
            headers = {"Cookie": self.cookie, **headers}
            if body is not None:
                body = json.dumps(body).encode()
                headers.setdefault("Content-Type", "application/json")
            link = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)
            try:
                link.request(method, path if path.startswith("/") else "/api/" + path, body, headers)
                got = link.getresponse()
                raw, kind = got.read(), got.getheader("Content-Type", "")
                if got.getheader("Set-Cookie"):
                    self.cookie = got.getheader("Set-Cookie").split(";")[0]
                if got.status == 500:
                    raise RuntimeError(f"{method} {path}: the server failed\n" + self.why())
                return got.status, json.loads(raw) if kind.startswith("application/json") else raw
            finally:
                link.close()

        def why(self):
            """The server's own last traceback, which it prints a moment before it answers."""
            for _ in range(50):
                said = "".join(self.said)
                if "Traceback" in said and not said.splitlines()[-1].startswith(" "):
                    return said[said.rindex("Traceback"):]
                time.sleep(0.02)
            return "".join(self.said)

        def get(self, path):
            return self.ask("GET", path)

        def post(self, path, **data):
            return self.ask("POST", path, data)

    def __init__(self, server, **organiser):
        self.server, self.about = HERE / server, organiser
        self.folder = tempfile.TemporaryDirectory()

    def __enter__(self):
        with closing(socket.socket()) as probe:
            probe.bind(("127.0.0.1", 0))
            self.port = probe.getsockname()[1]
        self.start()
        self.organiser = self.person("Organiser", key=self.key, **self.about)
        return self

    def __exit__(self, *_):
        self.stop()
        self.folder.cleanup()

    def start(self):
        self.process = subprocess.Popen([sys.executable, "-B", str(self.server), "--host", "127.0.0.1", "--port", str(self.port), "--data", self.folder.name],
                                        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                                        env=dict(os.environ, PYTHONUNBUFFERED="1"))
        said = ""
        while "Ctrl+C" not in said:
            line = self.process.stdout.readline()
            if not line:
                raise RuntimeError("the server did not start: " + said)
            said += line
        found = re.search(r"#key=(\S+)", said)
        self.key = found[1] if found else getattr(self, "key", "")
        self.said = getattr(self, "said", [])
        self.said.clear()
        self.reader = threading.Thread(target=lambda: self.said.extend(self.process.stdout), daemon=True)
        self.reader.start()

    def stop(self):
        self.process.terminate()
        self.process.wait(timeout=10)
        self.reader.join(timeout=5)
        self.process.stdout.close()

    def restart(self):
        self.stop()
        self.start()

    def daily(self):
        """Do the work of the day now, as the server does by itself once a day."""
        subprocess.run([sys.executable, "-B", str(self.server), "--data", self.folder.name, "--daily"], check=True, timeout=60)

    def person(self, name, **data):
        someone = self.Person(self.port, self.said)
        if "key" not in data:
            data = {"invite": self.organiser.get("state")[1]["invite"], **data}
        status, got = someone.post("join", name=name, **data)
        if status != 200:
            raise RuntimeError(f"{name} could not join: {got}")
        return someone
