"""Open a page a build wrote in a throwaway, offline browser and say what went wrong and how it looks.

The browser is one already on the computer (Chrome, Chromium, Edge or Brave), started headless with a new
temporary profile, spoken to over a pipe, and stopped with its profile removed. Requests to any address but
this computer are refused and reported. A product with a server is started on a free port of 127.0.0.1 with a
temporary data folder and stopped afterwards. Python 3.9 or later, standard library only.
"""

import base64
import json
import os
import re
import select
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlsplit

PHONE, DESKTOP = (390, 1000), (1200, 1000)
NAMES = ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "microsoft-edge",
         "microsoft-edge-stable", "brave-browser", "chrome")
MAC_APPS = ("Google Chrome", "Chromium", "Microsoft Edge", "Brave Browser")
FLAGS = ("--headless=new", "--remote-debugging-pipe", "--no-first-run", "--no-default-browser-check",
         "--disable-extensions", "--disable-sync", "--disable-background-networking", "--disable-component-update",
         "--disable-default-apps", "--metrics-recording-only", "--mute-audio", "--hide-scrollbars",
         "--use-mock-keychain", "--password-store=basic", "--disable-gpu",
         "--host-resolver-rules=MAP * ~NOTFOUND , EXCLUDE 127.0.0.1 , EXCLUDE localhost")
# The browser reads commands on descriptor 3 and answers on 4; this puts our two pipe ends there.
_TRAMPOLINE = ("import fcntl,os,sys\n"
               "r,w=[fcntl.fcntl(int(n),fcntl.F_DUPFD,10) for n in sys.argv[1:3]]\n"
               "os.dup2(r,3);os.dup2(w,4)\n"
               "os.execv(sys.argv[3],sys.argv[3:])\n")

REFUSED = re.compile(r"NotAllowedError|AbortError|NotSupportedError|[Pp]ermission|user gesture|fullscreen")

MISTAKE = re.compile(r"(?:Uncaught )?(?:Type|Reference|Range|Syntax)Error\b(?!.*(?:fetch|network|Load failed))", re.IGNORECASE)

HELPERS = r"""
const wait = ms => new Promise(r => setTimeout(r, ms));
const __seen = e => !!e && e.getClientRects().length > 0 && getComputedStyle(e).visibility !== 'hidden';
const __text = e => (e.getAttribute('aria-label') || e.innerText || e.value || '').replace(/\s+/g, ' ').trim();
const __css = q => { try { return [...document.querySelectorAll(q)]; } catch (_) { return []; } };
const __pick = list => list.find(__seen);
const __until = async (get, what) => {
  for (let i = 0; i < 20; i++) { const got = get(); if (got) return got; await wait(100); }
  throw new Error(what);
};
const click = async q => {
  const e = await __until(() => {
    const all = __css('button,a,summary,label,[role=button],[role=tab],[role=link],input[type=submit],input[type=button],[onclick]');
    return __pick(__css(q)) || __pick(all.filter(x => __text(x) === q)) || __pick(all.filter(x => __text(x).includes(q)));
  }, 'nothing visible to click: ' + q);
  if (e.disabled) throw new Error('disabled: ' + q);
  e.scrollIntoView({block: 'center', behavior: 'instant'});
  const b = e.getBoundingClientRect(), top = document.elementFromPoint(b.x + b.width / 2, b.y + b.height / 2);
  if (top && !e.contains(top) && !top.contains(e) && !(e.labels && [...e.labels].some(l => l.contains(top))))
    throw new Error('covered by another element: ' + q);
  if (e.focus) e.focus();
  e.click(); await wait(150);
};
const fill = async (q, v) => {
  const e = await __until(() => {
    const all = __css('input,select,textarea').filter(__seen);
    return __pick(__css(q)) || all.find(x => [...(x.labels || [])].some(l => __text(l).includes(q)))
      || all.find(x => (x.placeholder || '').includes(q) || (x.getAttribute('aria-label') || '').includes(q));
  }, 'no visible field: ' + q);
  if (e.type === 'checkbox' || e.type === 'radio') { if (e.checked !== !!v) e.click(); await wait(50); return; }
  if (e.tagName === 'SELECT') {
    const o = [...e.options].find(o => o.value === String(v)) || [...e.options].find(o => o.text.includes(String(v)));
    if (!o) throw new Error('no choice ' + v + ' in ' + q);
    e.value = o.value;
  } else {
    const proto = e.tagName === 'TEXTAREA' ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
    e.focus(); Object.getOwnPropertyDescriptor(proto, 'value').set.call(e, String(v));
  }
  for (const t of ['input', 'change']) e.dispatchEvent(new Event(t, {bubbles: true}));
  await wait(50);
};
const see = async t => { await __until(() => document.body.innerText.includes(t), 'not shown on the page: ' + t); };
const key = async (k, times = 1) => {
  for (let i = 0; i < times; i++) {
    const o = {key: k, code: k === ' ' ? 'Space' : k.length === 1 ? 'Key' + k.toUpperCase() : k, bubbles: true, cancelable: true};
    const e = document.activeElement || document.body;
    e.dispatchEvent(new KeyboardEvent('keydown', o)); await wait(30); e.dispatchEvent(new KeyboardEvent('keyup', o));
  }
  await wait(50);
};
"""

# What a person would notice on the page as it stands: each line is one thing worth fixing.
LOOK = r"""
((phone, colours) => {
  const out = [], name = e => e.id ? '#' + e.id : e.tagName.toLowerCase() + (typeof e.className === 'string' && e.className.trim() ? '.' + e.className.trim().split(/\s+/)[0] : '');
  const shown = e => { const s = getComputedStyle(e), b = e.getBoundingClientRect(); return s.visibility !== 'hidden' && s.display !== 'none' && b.width > 1 && b.height > 1 && e.checkVisibility({checkOpacity: true, checkVisibilityCSS: true}); };
  const all = [...document.body.querySelectorAll('*')].slice(0, 6000);
  if (!colours) {
    const wide = document.documentElement.scrollWidth - phone;
    if (wide > 1) {
      const by = all.filter(e => shown(e) && e.getBoundingClientRect().right > phone + 1 && ![...e.children].some(c => c.getBoundingClientRect().right > phone + 1))[0];
      out.push(`wider than a phone screen by ${wide} px` + (by ? `, from ${name(by)}` : ''));
    }
    for (const e of all.filter(e => e.hidden && e.hidden !== 'until-found' && getComputedStyle(e).display !== 'none').slice(0, 3))
      out.push(`${name(e)} has the hidden attribute but its CSS shows it`);
    const bare = all.filter(e => e.matches('button,a[href],input:not([type=hidden]),select,textarea') && shown(e)
      && !(e.getAttribute('aria-label') || e.getAttribute('aria-labelledby') || e.title || (e.labels && e.labels.length) || (e.innerText || '').trim()
        || (e.matches('input[type=submit],input[type=button],input[type=reset]') && e.value) || e.querySelector('img[alt]:not([alt=""]),svg title')));
    if (bare.length) out.push(`${bare.length} control(s) with no name a screen reader can say, such as ${name(bare[0])}`);
  }
  // A mixed colour comes back as color(srgb ...) or oklch(...): a pixel painted with it says what it is.
  const dot = Object.assign(document.createElement('canvas'), {width: 1, height: 1}).getContext('2d', {willReadFrequently: true});
  const paint = c => { dot.clearRect(0, 0, 1, 1); dot.fillStyle = c; dot.fillRect(0, 0, 1, 1); const p = dot.getImageData(0, 0, 1, 1).data; return [p[0], p[1], p[2], p[3] / 255]; };
  const rgb = c => { const m = c.match(/^rgba?\(([^)]+)\)$/); if (!m) return dot ? paint(c) : null; const p = m[1].split(/[ ,\/]+/).map(Number); return p.length > 3 ? p : [...p, 1]; };
  const lum = c => { const f = c.slice(0, 3).map(v => { v /= 255; return v <= .03928 ? v / 12.92 : Math.pow((v + .055) / 1.055, 2.4); }); return .2126 * f[0] + .7152 * f[1] + .0722 * f[2]; };
  const over = (a, b) => [0, 1, 2].map(i => a[i] * a[3] + b[i] * (1 - a[3])).concat(1);
  const behind = e => { const layers = []; for (let n = e; n; n = n.parentElement) { const s = getComputedStyle(n), c = rgb(s.backgroundColor); if (s.backgroundImage !== 'none' || !c || +s.opacity < 1) return null; if (c[3] > 0) layers.push(c); if (c[3] === 1) break; }
    let base = matchMedia('(prefers-color-scheme: dark)').matches && getComputedStyle(document.documentElement).colorScheme.includes('dark') ? [18, 18, 18, 1] : [255, 255, 255, 1];
    for (const c of layers.reverse()) base = over(c, base); return base; };
  const pairs = new Map();
  for (const e of all) {
    if (![...e.childNodes].some(n => n.nodeType === 3 && n.data.trim()) || e.closest('[disabled],[aria-disabled=true],[aria-hidden=true],svg,option') || !shown(e)) continue;
    const s = getComputedStyle(e), fg = rgb(s.color), bg = behind(e); if (!fg || !bg) continue;
    const a = lum(over(fg, bg)), b = lum(bg), r = (Math.max(a, b) + .05) / (Math.min(a, b) + .05), px = parseFloat(s.fontSize);
    if (r < (px >= 24 || (px >= 18.66 && +s.fontWeight >= 700) ? 3 : 4.5) - .05) { const k = s.color + bg; if (!pairs.has(k)) pairs.set(k, `${name(e)} text is hard to read, contrast ${r.toFixed(1)}:1`); }
  }
  return out.concat([...pairs.values()].slice(0, 4));
})(PHONE, COLOURS)
"""


# Press the next control that was not pressed yet: its key and name, and any message only a programmer should meet.
# The button that sends a form is pressed three times: with the form as it stands, then filled in twice in a row, since
# a view that breaks on the second reply or the second item looks sound after the first.
PRESS = r"""
(async done => {
  const bad = /\b(undefined|NaN|Failed to (execute|fetch|load)|is not (a function|defined|iterable)|Cannot (read|set) propert|Unexpected token|Internal Server Error)\b|\[object \w+\]/;
  const lines = () => (document.body.innerText || '').split('\n').map(t => t.trim()).filter(t => bad.test(t));
  const text = e => (e.getAttribute('aria-label') || e.innerText || e.value || '').replace(/\s+/g, ' ').trim().slice(0, 60);
  const key = e => [e.tagName, text(e).replace(/\d+/g, '#') || e.id || e.className].join('|');
  const free = e => { if (e.disabled || !e.getClientRects().length || getComputedStyle(e).visibility === 'hidden') return false;
    e.scrollIntoView({block: 'center', behavior: 'instant'});
    const b = e.getBoundingClientRect(), top = document.elementFromPoint(b.x + b.width / 2, b.y + b.height / 2); return !!top && (e.contains(top) || top.contains(e)); };
  const times = e => done.filter(k => k === key(e)).length;
  const sample = x => x.type === 'number' || x.type === 'range' ? x.min || '1' : x.type === 'date' ? new Date().toISOString().slice(0, 10) : x.type === 'time' ? '09:00'
    : x.type === 'month' ? new Date().toISOString().slice(0, 7) : x.type === 'datetime-local' ? new Date().toISOString().slice(0, 16) : x.type === 'email' ? 'check@example.com'
    : x.type === 'url' ? 'https://example.com' : x.type === 'tel' ? '010-0000-0000' : x.type === 'password' ? 'Check-12345' : 'Check ' + (done.length + 1);
  const fillIn = f => { for (const x of f.elements) {
    if (x.disabled || x.readOnly || !x.getClientRects().length) continue;
    if (x.type === 'checkbox') { if (x.required && !x.checked) x.click(); continue; }
    if (x.type === 'radio') { if (x.name && ![...f.elements].some(y => y.name === x.name && y.checked)) x.click(); continue; }
    if (!x.matches('select,textarea,input:not([type=file]):not([type=button]):not([type=submit]):not([type=reset]):not([type=color]):not([type=image])') || x.value) continue;
    if (x.tagName === 'SELECT') { const o = [...x.options].find(o => o.value && !o.disabled); if (!o) continue; x.value = o.value; }
    else { const v = sample(x), n = x.maxLength > 0 ? x.maxLength : v.length;
      Object.getOwnPropertyDescriptor(x.tagName === 'TEXTAREA' ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype, 'value').set.call(x, v.slice(0, n)); }
    for (const t of ['input', 'change']) x.dispatchEvent(new Event(t, {bubbles: true}));
  } };
  const last = /delet|remov|clear|reset|cancel|sign ?out|log ?out|leave|삭제|지우|비우|초기화|취소|끊|로그아웃|나가기/i;
  // A page may send its form from a plain button, so every button of a form that has fields to fill counts.
  const sends = e => e.form && !last.test(text(e)) && [...e.form.elements].some(x => x.matches('input:not([type=hidden]),textarea,select') && x.getClientRects().length);
  const all = [...document.querySelectorAll('button,summary,[role=button],[role=tab],[role=menuitem],a[href^="#"],input[type=submit],input[type=button]')].filter(e => times(e) < (sends(e) ? 3 : 1));
  const again = all.find(e => sends(e) && key(e) === done[done.length - 1] && free(e));
  const e = again || all.filter(e => !last.test(text(e))).find(free) || all.find(free);
  if (!e) return null;
  const got = {key: key(e), name: text(e) || e.id || e.tagName.toLowerCase()}, before = lines(); window.__printed = false;
  if (times(e)) fillIn(e.form);
  e.click();
  for (let i = 0; i < 4; i++) { await new Promise(r => setTimeout(r, 60)); got.said = lines().find(t => !before.includes(t)); if (got.said) break; }
  for (let i = 0; i < 15 && e.isConnected && e.disabled; i++) await new Promise(r => setTimeout(r, 60));
  got.printed = window.__printed;
  return got;
})(DONE)
"""


# What stands on the sheet: marks a person ticked on the screen, such as a chart's boxes, that the print style takes away.
MARKS = r"""
(() => { window.__marks = [...document.querySelectorAll('[aria-pressed],[role=checkbox],[role=switch],input[type=checkbox],input[type=radio]')]
  .filter(e => !e.closest('.noprint,dialog,form,nav,header') && e.getClientRects().length); })()
"""
PRINTED = r"""
(() => { const out = [], lost = window.__marks.filter(e => e.isConnected && !e.getClientRects().length);
  if (lost.length) out.push(`printed, the page loses ${lost.length} of its ${window.__marks.length} boxes to tick, such as "${(lost[0].getAttribute('aria-label') || lost[0].innerText || lost[0].className || '').trim().slice(0, 50)}"`);
  if ((document.body.innerText || '').trim().length < 20 && !document.querySelector('canvas,svg,img')) out.push('printed, the page is empty');
  return out; })()
"""


# Runs before the page's own scripts: no print window opens here, and what the page does around printing still happens.
QUIET = "window.print = () => { window.__printed = true; for (const t of ['beforeprint', 'afterprint']) dispatchEvent(new Event(t)); }; window.__own = {}; for (const n of ['print', 'open', 'close', 'alert', 'confirm', 'prompt', 'scroll', 'find', 'stop', 'fetch']) window.__own[n] = window[n];"

# A function of the page that took the name of one of the browser's own, which the page still means to call.
TAKEN = r"""
(() => { const code = [...document.scripts].map(s => s.src ? '' : s.textContent).join('\n');
  return Object.keys(window.__own || {}).filter(n => window[n] !== window.__own[n] && new RegExp('\\b(?:window|self|globalThis)\\.' + n + '\\s*\\(').test(code)); })()
"""


class BrowserError(Exception):
    """The browser or the product's server could not be used: a reason, never a defect of the page."""


def find_browser():
    """The path of an installed browser, or None. INFRA_TEAM_BROWSER names one, and `off` turns this check off."""
    chosen = os.environ.get("INFRA_TEAM_BROWSER", "").strip()
    if chosen:
        return None if chosen.lower() == "off" else shutil.which(chosen)
    if sys.platform == "darwin":
        for folder in (Path("/Applications"), Path.home() / "Applications"):
            for app in MAC_APPS:
                path = folder / f"{app}.app" / "Contents" / "MacOS" / app
                if path.is_file():
                    return str(path)
    return next((found for found in map(shutil.which, NAMES) if found), None)


def _stop(process):
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except OSError:
        process.kill()
    process.wait()


class Browser:
    """One headless browser with one page, driven over the DevTools pipe."""

    def __init__(self, binary, profile, deadline):
        self.deadline, self.count, self.buffer, self.session = deadline, 0, b"", None
        self.errors, self.outside, self.loaded, self.origin = [], [], 0, None
        read_in, self.write = os.pipe()
        self.read, write_out = os.pipe()
        try:
            self.process = subprocess.Popen(
                [sys.executable, "-c", _TRAMPOLINE, str(read_in), str(write_out), binary, *FLAGS,
                 f"--user-data-dir={profile}", "about:blank"],
                pass_fds=(read_in, write_out), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL, start_new_session=True)
        finally:
            os.close(read_in)
            os.close(write_out)
        target = self.call("Target.createTarget", url="about:blank")["targetId"]
        self.session = self.call("Target.attachToTarget", targetId=target, flatten=True)["sessionId"]
        for method in ("Page.enable", "Runtime.enable", "Log.enable"):
            self.call(method)
        self.call("Fetch.enable", patterns=[{"urlPattern": "*"}])
        self.call("Page.addScriptToEvaluateOnNewDocument", source=QUIET)

    def close(self):
        _stop(self.process)
        os.close(self.write)
        os.close(self.read)

    def _send(self, method, **params):
        self.count += 1
        message = {"id": self.count, "method": method, "params": params}
        if self.session:
            message["sessionId"] = self.session
        try:
            os.write(self.write, json.dumps(message).encode("utf-8") + b"\0")
        except OSError:
            raise BrowserError("the browser stopped")
        return self.count

    def _next(self, until):
        """The next message, or None once `until` has passed."""
        while b"\0" not in self.buffer:
            left = min(until, self.deadline) - time.monotonic()
            if left <= 0 or not select.select([self.read], [], [], left)[0]:
                return None
            data = os.read(self.read, 1 << 20)
            if not data:
                raise BrowserError("the browser did not start")
            self.buffer += data
        line, self.buffer = self.buffer.split(b"\0", 1)
        return json.loads(line.decode("utf-8", "replace"))

    def _handle(self, message):
        method, params = message.get("method"), message.get("params", {})
        if method == "Fetch.requestPaused":
            url = params["request"]["url"]
            parts = urlsplit(url)
            local = parts.scheme in ("file", "data", "blob", "about") or parts.hostname in ("127.0.0.1", "localhost")
            if local:
                self._send("Fetch.continueRequest", requestId=params["requestId"])
            else:
                self.outside.append(parts.hostname or url[:60])
                self._send("Fetch.failRequest", requestId=params["requestId"], errorReason="InternetDisconnected")
        elif method == "Page.javascriptDialogOpening":
            self._send("Page.handleJavaScriptDialog", accept=True)
        elif method == "Page.loadEventFired":
            self.loaded += 1
        elif method == "Runtime.exceptionThrown":
            detail = params["exceptionDetails"]
            said = (detail.get("exception") or {}).get("description") or detail.get("text", "")
            self.errors.append(f"line {detail.get('lineNumber', 0) + 1}: {said.splitlines()[0] if said else 'script error'}")
        elif method == "Runtime.consoleAPICalled" and params.get("type") == "error":
            # A mistake in the page's code that the page itself catches and reports only to the console.
            for value in params.get("args", []):
                said = (value.get("description") or "").splitlines()
                if value.get("subtype") == "error" and said and MISTAKE.match(said[0]):
                    self.errors.append(said[0][:200])
        elif method == "Log.entryAdded":
            entry = params["entry"]
            if entry.get("level") == "error" and entry.get("source") in ("security", "javascript"):
                self.errors.append(entry.get("text", "")[:200])

    def call(self, method, **params):
        wanted = self._send(method, **params)
        while True:
            message = self._next(self.deadline)
            if message is None:
                raise BrowserError("the browser did not answer in time")
            if message.get("id") == wanted:
                if "error" in message:
                    raise BrowserError(message["error"].get("message", "the browser refused a command"))
                return message.get("result", {})
            self._handle(message)

    def rest(self, seconds):
        """Let the page run for a moment, answering what it asks."""
        until = time.monotonic() + seconds
        while time.monotonic() < until:
            message = self._next(until)
            if message is None:
                break
            self._handle(message)

    def size(self, shape, mobile):
        self.call("Emulation.setDeviceMetricsOverride", width=shape[0], height=shape[1], deviceScaleFactor=1, mobile=mobile)

    def colours(self, scheme):
        self.call("Emulation.setEmulatedMedia", features=[{"name": "prefers-color-scheme", "value": scheme}])

    def open(self, url):
        before = self.loaded
        failed = self.call("Page.navigate", url=url).get("errorText")
        if failed:
            raise BrowserError(f"the page did not open: {failed}")
        until = time.monotonic() + 15
        while self.loaded == before and time.monotonic() < until:
            self.rest(0.1)
        self.rest(0.6)

    def run(self, expression):
        """(value, error) of an expression in the page, waiting for a promise."""
        got = self.call("Runtime.evaluate", expression=expression, awaitPromise=True, returnByValue=True, userGesture=True)
        detail = got.get("exceptionDetails")
        if detail:
            said = (detail.get("exception") or {}).get("description") or detail.get("text", "")
            return None, (said.splitlines() or ["script error"])[0]
        return got.get("result", {}).get("value"), None

    def picture(self):
        return self.call("Page.captureScreenshot", format="png")["data"]

    def printed(self):
        """What the sheet of paper lacks that the screen shows."""
        self.run(MARKS)
        self.call("Emulation.setEmulatedMedia", media="print", features=[])
        lost = self.run(PRINTED)[0] or []
        self.call("Emulation.setEmulatedMedia", media="", features=[{"name": "prefers-color-scheme", "value": "light"}])
        return lost

    def press_everything(self, look_at, presses=80, seconds=24):
        """Press each control, what deletes last: (what broke, what the views behind them look like)."""
        self.call("Page.setInterceptFileChooserDialog", enabled=True)
        self.call("Browser.setDownloadBehavior", behavior="deny")
        done, broke, found, until = [], [], [], time.monotonic() + seconds
        while len(done) < presses and time.monotonic() < until:
            before = len(self.errors)
            got, gone = self.run(PRESS.replace("DONE", json.dumps(done)))
            self.rest(0.05)
            new, self.errors[before:] = self.errors[before:], []
            if gone:  # the press opened another document, such as a reload: go on there
                done.append(f"left {len(done)}")
                if sum(key.startswith("left ") for key in done) > 3:
                    break
                self.rest(0.5)
                continue
            if got is None:
                break
            done.append(got["key"])
            # What a browser refuses without a person, such as a copy or a full screen, is not the page's fault.
            new = [line for line in new if not REFUSED.search(line)]
            if new or got.get("said"):
                broke.append(f"pressing \"{got['name']}\" " + (f"fails: {new[0]}" if new else f"shows: {got['said'][:160]}"))
            found += [line for line in self.run(look_at)[0] or [] if "text is hard to read" not in line]
            if got.get("printed"):
                found += self.printed()
        return broke, found


START_SECONDS = 40


class Server:
    """A product's own server on a free port of 127.0.0.1 with its data in a temporary folder."""

    def __init__(self, path, data):
        runner = sys.executable if path.suffix.lower() == ".py" else shutil.which("node")
        if not runner:
            raise BrowserError("node is not installed")
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
        self.url, self.lines = f"http://127.0.0.1:{port}/", []
        command = [runner] + (["-B"] if path.suffix.lower() == ".py" else []) + [
            str(path), "--host", "127.0.0.1", "--port", str(port), "--data", str(data)]
        self.process = subprocess.Popen(
            command, cwd=str(path.parent), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, encoding="utf-8", errors="replace", start_new_session=True,
            env=dict(os.environ, PYTHONUNBUFFERED="1", PYTHONDONTWRITEBYTECODE="1"))
        self.reader = threading.Thread(target=lambda: self.lines.extend(self.process.stdout), daemon=True)
        self.reader.start()
        # http.server looks up its own name before it listens, which takes many seconds where DNS is slow.
        until = time.monotonic() + START_SECONDS
        direct = urllib.request.build_opener(urllib.request.ProxyHandler({}))  # never through a company proxy
        while time.monotonic() < until:
            if self.process.poll() is not None:
                self.close()  # waits for its last lines
                said = next((line.strip() for line in reversed(self.lines) if line.strip()), "it stopped at once")
                raise BrowserError(f"the server did not start with --host, --port and --data: {said[:200]}")
            try:
                direct.open(self.url, timeout=2).close()
                return
            except urllib.error.HTTPError:
                return
            except OSError:
                time.sleep(0.1)
        self.close()
        raise BrowserError(f"the server did not answer within {START_SECONDS} s of starting")

    def failures(self, name):
        """What went wrong inside a Python server, as the line of the product and the error itself."""
        found = []
        for block in "".join(self.lines).split("Traceback (most recent call last):\n")[1:]:
            places = re.findall(r'^  File "([^"]+)", line (\d+)', block, re.M)
            said = re.search(r"^\S.*", block, re.M)
            if places and said:
                own = [place for place in places if os.path.basename(place[0]) == name] or places
                found.append(f"the server failed at {os.path.basename(own[-1][0])} line {own[-1][1]}: {said.group(0)[:200]}")
        return list(dict.fromkeys(found))[:3]

    def close(self):
        if self.process.poll() is None:
            try:
                os.killpg(self.process.pid, signal.SIGTERM)
                self.process.wait(timeout=3)
            except (OSError, subprocess.TimeoutExpired):
                _stop(self.process)
        self.reader.join(timeout=2)
        if not self.reader.is_alive():
            self.process.stdout.close()


def _sheet(shots):
    """One page that shows the pictures side by side, and its size."""
    width, height = sum(shape[0] for _, shape in shots) + 12 * (len(shots) - 1), PHONE[1]
    images = "".join(f'<img src="data:image/png;base64,{data}" width="{shape[0]}" height="{shape[1]}">' for data, shape in shots)
    scale = min(1.0, 1560 / width)
    html = (f'<body style="margin:0;background:#888"><div style="display:flex;gap:12px;width:{width}px;'
            f'transform:scale({scale});transform-origin:0 0">{images}</div></body>')
    return html, (round(width * scale), round(height * scale))


def look(target, serve=False, steps="", picture=None, seconds=75, first=""):
    """Open a page, or the server file that serves it, carry out the steps, and report.

    With a server, `first` is carried out before them as the organiser, through the link the server prints.

    {"ran": False, "why"} when no browser can be used here; otherwise {"ran": True, "errors", "looks", "stopped",
    "picture"}: script errors, things a person would notice, why the steps stopped or None, and the picture's path.
    """
    if os.name == "nt":
        return {"ran": False, "why": "the browser check does not run on Windows"}
    binary = find_browser()
    if not binary:
        return {"ran": False, "why": "no Chrome, Chromium, Edge or Brave found"}
    target, server, browser = Path(target).resolve(), None, None
    folder = tempfile.mkdtemp(prefix="infra-team-look-")
    try:
        for name in ("profile", "data"):
            os.mkdir(os.path.join(folder, name))
        if serve:
            server = Server(target, os.path.join(folder, "data"))
        browser = Browser(binary, os.path.join(folder, "profile"), time.monotonic() + seconds)
        browser.size(PHONE, True)
        browser.colours("light")
        links = re.findall(r"https?://[^\s/]+(/[^\s?#]*[?#]\S*\w)", "".join(server.lines)) if server else []
        # A colleague comes in by the invitation, where the server prints one.
        invited = next((link for link in links if "#join=" in link), "")
        link = next((link for link in links if "#join=" not in link), None)
        look_at = LOOK.replace("PHONE", str(PHONE[0]))
        found, shots, stopped = [], [], None

        def go(words):
            printed = json.dumps("".join(server.lines) if server else "")
            why = browser.run(f"(async () => {{ {HELPERS}\nconst printed = {printed};\n{{\n{words}\n}}\n}})()")[1]
            browser.rest(0.4)
            found.extend(browser.run(look_at.replace("COLOURS", "false"))[0] or [])
            shots.append((browser.picture(), PHONE))
            return why

        if first and link:
            browser.open(server.url.rstrip("/") + link)
            stopped = go(first)
            stopped = stopped and f"as the organiser, {stopped}"
            # The steps after it are somebody else's, on another device.
            browser.run("sessionStorage.clear(); localStorage.clear()")
            browser.call("Network.clearBrowserCookies")
            browser.open("about:blank")
        elif first:
            stopped = "the steps of --first need a server that prints a link with a key for the organiser"
        browser.open(server.url.rstrip("/") + invited if invited else server.url if server else target.as_uri())
        for name in browser.run(TAKEN)[0] or []:
            browser.errors.append(f"the page's own {name}() takes the place of the browser's window.{name}(), which it also calls: give it another name")
        found += browser.run(look_at.replace("COLOURS", "false"))[0] or []
        shots.append((browser.picture(), PHONE))
        if steps and not stopped:
            stopped = go(steps)
        browser.colours("dark")
        browser.rest(0.2)
        found += [f"in dark mode, {line}" for line in browser.run(look_at.replace("COLOURS", "true"))[0] or []]
        browser.colours("light")
        browser.size(DESKTOP, False)
        browser.run("window.scrollTo(0, 0)")
        browser.rest(0.3)
        shots.append((browser.picture(), DESKTOP))
        errors = list(browser.errors)
        browser.size(PHONE, True)
        # The one who runs the product sees every control: go in by the link with a key that its server printed.
        if link:
            browser.open(server.url.rstrip("/") + link)
        broke, views = browser.press_everything(look_at.replace("COLOURS", "false"))
        found += views
        saved, errors, outside = None, list(dict.fromkeys(errors + broke)), sorted(set(browser.outside))
        if not serve and any("'file:///" in line for line in errors):
            errors = ["the page asks a server for its data: run the check again with --serve <the server file>"]
        if picture:
            html, shape = _sheet(shots)
            browser.open("about:blank")
            browser.size(shape, False)
            browser.run(f"document.write({json.dumps(html)}); document.close(); Promise.all([...document.images].map(i => i.decode()))")
            Path(picture).write_bytes(base64.b64decode(browser.picture()))
            saved = str(picture)
        if server:
            errors = server.failures(target.name) + errors
        if outside:
            found.append("asks another site for something, which an offline or strict network refuses: " + ", ".join(outside[:3]))
        return {"ran": True, "errors": errors[:5], "looks": list(dict.fromkeys(found))[:8], "stopped": stopped, "picture": saved}
    except (BrowserError, OSError, ValueError, KeyError) as error:
        return {"ran": False, "why": str(error)}
    finally:
        if browser:
            browser.close()
        if server:
            server.close()
        shutil.rmtree(folder, ignore_errors=True)
