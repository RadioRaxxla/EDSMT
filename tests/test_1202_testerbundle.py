"""1.202: "Help fix EDSMT" - a support bundle after each session, when asked.

Asked 29 Nov and 2 Dec: a switch in Settings, so testers send a support bundle
after a session without any work. The rules are in testerbundle.py: once for a
session, at most once in ten minutes, the newest five zips kept, trace mode
turned on with the switch and back as it was when it goes off, nothing over
8 MB. What the Settings page says is sent is supportbundle.py's own list, and
no secret is in the zip that goes.

    xvfb-run -a -s "-screen 0 1920x1200x24" python3.12 tests/test_1202_testerbundle.py
"""
import faulthandler
import http.server
import json
import os
import sys
import tempfile
import threading
import time
import zipfile

faulthandler.dump_traceback_later(300, exit=True)
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-testerbundle1203-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["XDG_DATA_HOME"] = os.path.join(TMP, "xdg")
os.environ["HOME"] = TMP
os.environ["EDSMT_DOCUMENTS_DIR"] = os.path.join(TMP, "Documents")

import edonline as EDO       # noqa: E402
import supportbundle as SB   # noqa: E402
import survey as SV          # noqa: E402
import testerbundle as TB    # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


# A made-up time: nothing here reads the clock.
T0 = 1_000_000.0

print("== when one is due ==")
on = {TB.SWITCH: True}
import edsmt as A0           # noqa: E402
check("off for everybody to start with", A0.DEFAULT_SETTINGS["tester_bundles"] is False)
check("never with the switch off", not TB.due({TB.SWITCH: False}, "s1", T0))
check("never without a session", not TB.due(on, "", T0))
check("due for a session when on", TB.due(on, "s1", T0))
TB.mark(on, "s1", T0)
check("never twice for one session", not TB.due(on, "s1", T0 + 99999))
check("not for another inside ten minutes", not TB.due(on, "s2", T0 + 599))
check("for another after ten minutes", TB.due(on, "s2", T0 + 600))
check("a clock put back counts as inside the gap", not TB.due(on, "s2", T0 - 5000))
check("the button asks for no rule", TB.due({}, "", T0, force=True))
check("only a Rhino session has an id", TB.session_id({"kind": "rhino", "id": "7"}) == "7"
      and TB.session_id({"kind": "run", "id": "7"}) == "" and TB.session_id(None) == "")

print("== the switch and trace mode ==")
check("on: trace goes on, and what it was is remembered (off)", TB.switch_changed(True, False, None) == (True, False))
check("on again: the first memory is kept", TB.switch_changed(True, True, False) == (True, False))
check("on when trace was already on: remembered as on", TB.switch_changed(True, True, None) == (True, True))
check("off: trace goes back to off", TB.switch_changed(False, True, False) == (False, None))
check("off: trace he had on stays on", TB.switch_changed(False, True, True) == (True, None))
check("off with nothing remembered leaves trace as it is", TB.switch_changed(False, True, None) == (True, None)
      and TB.switch_changed(False, False, None) == (False, None))

import edsmt as A            # noqa: E402


class Var:
    def __init__(self, value=False):
        self.value = value

    def get(self):
        return self.value

    def set(self, value):
        self.value = value


class Win:
    toggles = None


win = Win()
win.toggles = {"tester_bundles": Var(False), "trace_files": Var(False)}
win._tester_before = None
win.said = []
win.say = lambda text, *a, **kw: win.said.append(text)
win.toggles["tester_bundles"].set(True)
A.SettingsWindow.tester_switch(win)
check("the window turns trace on with the switch", win.toggles["trace_files"].get() is True)
check("...and says so", any("Trace mode is on" in line for line in win.said), win.said)
win.toggles["tester_bundles"].set(False)
A.SettingsWindow.tester_switch(win)
check("turning it off puts trace back as it was", win.toggles["trace_files"].get() is False and win._tester_before is None)
win.toggles["trace_files"].set(True)
win.toggles["tester_bundles"].set(True)
A.SettingsWindow.tester_switch(win)
win.toggles["tester_bundles"].set(False)
A.SettingsWindow.tester_switch(win)
check("trace he had on before stays on", win.toggles["trace_files"].get() is True)

print("== which zips go ==")
names = ["%s-1.20200-2026120%d-100000.zip" % (TB.PREFIX, d) for d in range(1, 9)]
button = ["EDSMT-support-1.20200-20261001-100000.zip", "EDSMT-support-1.20200-20261209-100000.zip",
          "notes.txt", "%s-1.20200-x.txt" % TB.PREFIX]
gone = TB.old_zips(names + button)
check("all but the newest five of the switch's zips are removed", gone == names[:3], gone)
check("a bundle made by the button is never named", not any(n in gone for n in button))
check("five or fewer: nothing goes", TB.old_zips(names[:5] + button) == [])
folder = os.path.join(TMP, "prune")
os.makedirs(folder)
for n in names + button:
    open(os.path.join(folder, n), "wb").write(b"x")
removed = TB.prune(folder)
left = sorted(os.listdir(folder))
check("prune removes three files", removed == names[:3] and len(left) == len(names) - 3 + len(button), left)
check("...and every button-made zip is still there", all(n in left for n in button))
check("a folder that is not there is no fault", TB.prune(os.path.join(TMP, "nowhere")) == [])
check("over 8 MB is too big, 8 MB is not", TB.too_big(8 * 1024 * 1024 + 1) and not TB.too_big(8 * 1024 * 1024))

print("== what the Settings page says ==")
text = TB.explanation()
for name in SB.MEMBER_NAMES:
    check("it says what %s is" % name, SB.MEMBER_WORDS[name] in text)
for never in SB.NEVER_WORDS:
    check("it says never: %s" % never, never in text)
check("it says it can be turned off at any time", "any time" in text and "off" in text)
check("it says trace mode goes on with it", "trace mode on" in text)
probe = os.path.join(TMP, "probe-data")
os.makedirs(probe)
open(os.path.join(probe, SB.TRACE_LOG), "w", encoding="utf-8").write('{"a": 1}\n')
path = SB.make_bundle(os.path.join(TMP, "probe-out"), probe, {"x": 1}, "1.20200")
with zipfile.ZipFile(path) as z:
    members = set(z.namelist())
check("every member of a real bundle is on supportbundle's list", members <= set(SB.MEMBER_NAMES)
      and members == set(SB.MEMBER_NAMES), members)
src = open(os.path.join(REPO, "edsmt.py"), encoding="utf-8").read()
check("the page uses that text, not a copy of it", "TB.explanation()" in src and "Send one now" in src
      and "Help fix EDSMT: send a support bundle after each session" in src)
check("the button's own zips keep their old name", SB.bundle_name("1.20200").startswith("EDSMT-support-")
      and SB.bundle_name("1.20200", prefix=TB.PREFIX).startswith(TB.PREFIX + "-"))

print("== the call ==")
seen = {}


class Handler(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        length = int(self.headers.get("Content-Length") or 0)
        seen["body"] = self.rfile.read(length)
        seen["path"] = self.path
        seen["headers"] = {k.lower(): v for k, v in self.headers.items()}
        answer = b'{"ok": true, "id": 1}'
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(answer)))
        self.end_headers()
        self.wfile.write(answer)

    def log_message(self, *a):
        pass


server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
threading.Thread(target=server.serve_forever, daemon=True).start()


def wait_for(worker, tag, seconds=20):
    end = time.time() + seconds
    while time.time() < end:
        for item in worker.drain():
            if item[0] == tag:
                return item
        time.sleep(0.02)
    return None


worker = EDO.Worker()
client = EDO.CommunityClient(worker)
client.configure("", "tok-123", False, True)
client.base_url = "http://127.0.0.1:%d" % server.server_address[1]
client.install_key = "inst-key"
zpath = os.path.join(TMP, "send.zip")
with zipfile.ZipFile(zpath, "w") as z:
    z.writestr("about.txt", "hello")
check("it queues the send", client.send_support_bundle(zpath, "Raxxla One", note="after a session") is True)
got = wait_for(worker, EDO.SUPPORT_TAG)
check("the answer comes back under its tag, ok", got is not None and got[1] is True, got)
check("it posts to /v1/support/bundle", seen.get("path") == "/v1/support/bundle", seen.get("path"))
check("the body is the zip", seen.get("body") == open(zpath, "rb").read())
h = seen.get("headers", {})
check("as application/zip", h.get("content-type") == "application/zip", h.get("content-type"))
check("with the same headers as the app's other writes", h.get("authorization") == "Bearer tok-123"
      and h.get(EDO.IK.HEADER.lower()) == "inst-key" and h.get("user-agent", "").startswith("EDSMT/"), h)
check("the commander's name and the app version", h.get("x-edsmt-cmdr") == "Raxxla%20One"
      and h.get("x-edsmt-version") == EDO.APP_VERSION, h)
big = os.path.join(TMP, "big.zip")
with open(big, "wb") as handle:
    handle.write(b"\0" * (8 * 1024 * 1024 + 1))
seen.clear()
check("over 8 MB is refused here", client.send_support_bundle(big, "Raxxla One") is False)
time.sleep(0.3)
check("...and nothing was sent", not seen and worker.drain() == [])
check("a missing file is refused", client.send_support_bundle(os.path.join(TMP, "none.zip"), "x") is False)
client.base_url = ""
check("no address, no send", client.send_support_bundle(zpath, "x") is False)
client.base_url = "http://127.0.0.1:%d" % server.server_address[1]

print("== a session ends ==")


class Thing:
    def __init__(self, **kw):
        self.__dict__.update(kw)


class Standin:
    """The community client as a stand-in: records what it is asked to send."""
    ready = can_read = True

    def __init__(self):
        self.sent = []
        self.refuse = False

    def send_support_bundle(self, path, cmdr, note=""):
        if self.refuse:
            return False
        data = {"path": path, "cmdr": cmdr, "note": note}
        with open(path, "rb") as handle:
            data["bytes"] = handle.read()
        self.sent.append(data)
        return True


SECRETS = ["INARA-KEY-abcdef123456", "COMMUNITY-TOKEN-zyxw98765", "WEBHOOKTOKEN_abcdefghijklmnopqrstuvwxyz0123456789"]
HOOK = "https://discord.com/api/webhooks/123456789012345678/" + SECRETS[2]
os.makedirs(A.DATA_DIR, exist_ok=True)
with open(os.path.join(A.DATA_DIR, "crash.log"), "w", encoding="utf-8") as handle:
    handle.write("trace: key was %s and the hook %s and token=%s\n" % (SECRETS[0], HOOK, SECRETS[1]))
with open(os.path.join(A.DATA_DIR, "app.log"), "w", encoding="utf-8") as handle:
    handle.write("2026-12-01 10:00:00  posted to %s\n" % HOOK)


def new_app(switch=True):
    app = A.EDSMT.__new__(A.EDSMT)
    app.settings = dict(A.DEFAULT_SETTINGS)
    app.settings.update({"tester_bundles": switch, "inara_api_key": SECRETS[0],
                         "community_token": SECRETS[1],
                         "discord_webhooks": [{"name": "Finds", "url": HOOK, "on": True}],
                         "trace_files": True})
    app.lines, app.saved = [], []
    app.say = lambda text, colour=None: app.lines.append(text)
    app.save_settings = lambda: app.saved.append(dict(app.settings)) or True
    app.watcher = Thing(cmdr="Raxxla One")
    app.community = Standin()
    return app


def finish(app, started_at):
    """The books close one Rhino session, as the app's earnings do."""
    books = SV.Earnings(os.path.join(TMP, "books-%s" % started_at))
    books.on_closed = app.tester_session_closed
    books.sessions.append({"id": "sess-%s" % started_at, "kind": SV.RHINO, "started": started_at,
                           "ended": started_at, "closed": "", "cmdr": "Raxxla One"})
    return books


def run_through(app, expect_send=True):
    """Drain the bundle worker for its one result, give it to the app, and
    wait for the stand-in to have been asked."""
    worker = app.__dict__.get("bundle_worker")
    if worker is None:
        return False
    item = wait_for(worker, A.TB_MADE_TAG)
    if item is None:
        return False
    app.take_tester_bundle(*item)
    return True


app = new_app()
books = finish(app, "2026-12-01T10:00:00Z")
books.finish("2026-12-01T10:30:00Z", "ended")
check("a closing session starts one bundle on a worker, not on this thread",
      app.__dict__.get("bundle_worker") is not None)
check("...and the session is marked before it is made", app.settings.get(TB.LAST_SESSION) == "sess-2026-12-01T10:00:00Z"
      and app.saved)
check("made in the background and handed to the stand-in client", run_through(app) and len(app.community.sent) == 1)
sent = app.community.sent[0]
check("with the commander's name from the journal", sent["cmdr"] == "Raxxla One", sent["cmdr"])
check("the zip is named for the switch and kept where the button keeps its zips",
      os.path.basename(sent["path"]).startswith(TB.PREFIX + "-")
      and os.path.dirname(sent["path"]) == os.path.join(os.environ["EDSMT_DOCUMENTS_DIR"], "EDSMT support"))
check("nothing is said when it is handed over (the answer says it)", app.lines == [], app.lines)
app.take_tester_bundle(EDO.SUPPORT_TAG, True, "{}")
check("one line when it has gone", app.lines == ["Support bundle sent. Thank you."], app.lines)

# nothing secret in what went
with zipfile.ZipFile(sent["path"]) as z:
    texts = {n: z.read(n) for n in z.namelist()}
blob = sent["bytes"] + b"".join(texts.values())
for secret in SECRETS + [HOOK, "123456789012345678"]:
    check("not in the zip that is sent: %s" % secret[:24], secret.encode() not in blob)
check("the members are all on supportbundle's list", set(texts) <= set(SB.MEMBER_NAMES), set(texts))
settings_in = json.loads(texts["settings.json"])
check("the settings in it say a key was set and not what it was",
      settings_in["inara_api_key"] == "[removed]" and settings_in["community_token"] == "[removed]")

# never twice for one session, nor inside ten minutes
before = len(app.community.sent)
books.finish("2026-12-01T10:31:00Z", "again")
books._close(books.sessions[0], "2026-12-01T10:31:00Z")
check("the same session closing again sends nothing more", app.bundle_worker.results.empty()
      and len(app.community.sent) == before)
books2 = finish(app, "2026-12-01T11:00:00Z")
books2.finish("2026-12-01T11:05:00Z", "ended")
check("another session inside ten minutes of the last sends nothing",
      not run_through(app) or len(app.community.sent) == before)
app.settings[TB.LAST_AT] = time.time() - 700
books3 = finish(app, "2026-12-01T12:00:00Z")
books3.finish("2026-12-01T12:05:00Z", "ended")
check("one ten minutes after the last is sent", run_through(app) and len(app.community.sent) == before + 1)

# switch off
off = new_app(switch=False)
finish(off, "2026-12-02T10:00:00Z").finish("2026-12-02T10:30:00Z", "ended")
check("with the switch off nothing is made", off.__dict__.get("bundle_worker") is None and not off.saved)
# not a Rhino session
other = new_app()
rows = finish(other, "2026-12-03T10:00:00Z")
rows.sessions[0]["kind"] = "old"
rows.finish("2026-12-03T10:30:00Z", "ended")
check("an older kind of row never sends", other.__dict__.get("bundle_worker") is None)

# the newest five of the switch's zips, the button's never
folder = os.path.join(os.environ["EDSMT_DOCUMENTS_DIR"], "EDSMT support")
button_zip = os.path.join(folder, "EDSMT-support-1.20200-20260101-000000.zip")
open(button_zip, "wb").write(b"mine")
made = 0
for n in range(8):
    a = new_app()
    a.settings[TB.LAST_AT] = 0
    a.settings[TB.LAST_SESSION] = ""
    books_n = finish(a, "2026-12-04T10:%02d:00Z" % n)
    books_n.finish("2026-12-04T10:%02d:30Z" % n, "ended")
    made += 1 if run_through(a) else 0
    time.sleep(1.05)             # the zip's name has the second in it
zips = TB.zips_made_here(os.listdir(folder))
check("only the newest five made by the switch are kept", len(zips) == 5, zips)
check("a bundle made by the button is never removed", os.path.exists(button_zip))

# could not be sent
bad = new_app()
bad.community.refuse = True
finish(bad, "2026-12-05T10:00:00Z").finish("2026-12-05T10:30:00Z", "ended")
run_through(bad)
check("one line when the client refuses, naming the folder",
      len(bad.lines) == 1 and bad.lines[0] == TB.kept_line(folder), bad.lines)
bad2 = new_app()
bad2._tester_path = os.path.join(folder, "x.zip")
bad2.take_tester_bundle(EDO.SUPPORT_TAG, False, "HTTP 500")
check("one line when the server's answer is a failure", bad2.lines == [TB.kept_line(folder)], bad2.lines)
check("it is not retried: no job was queued by a failure", "bundle_worker" not in bad2.__dict__)
huge = new_app()
huge_path = os.path.join(folder, "%s-huge.zip" % TB.PREFIX)
with open(huge_path, "wb") as handle:
    handle.write(b"\0" * (8 * 1024 * 1024 + 1))
huge.take_tester_bundle(A.TB_MADE_TAG, True, huge_path)
check("a bundle over 8 MB says so and is not sent", huge.lines == [TB.big_line(folder)] and not huge.community.sent, huge.lines)
os.remove(huge_path)

print("== the button ==")
btn = new_app(switch=False)
pressed = Win()
pressed.app = btn
pressed.said = []
pressed.say = lambda text, *a, **kw: pressed.said.append(text)
A.SettingsWindow.send_bundle_now(pressed)
check("Send one now makes and sends one with the switch off", run_through(btn) and len(btn.community.sent) == 1)

print("FAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
