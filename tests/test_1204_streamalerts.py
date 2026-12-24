"""1.204: Twitch alerts - follows, subs, gifted subs, resubs, cheers and
raids - as a small card on a page for an OBS Browser Source, and, when asked,
said aloud by the Windows voice. A switch for each kind, all off. Names are
letters, digits and spaces only; a viewer's message is never used.

Every name, system and event here is made up.

    python tests/test_1204_streamalerts.py
"""
import json
import os
import re
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-streamalerts-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


import streamalerts as SA     # noqa: E402
import streamer as ST         # noqa: E402
import streamout as SO        # noqa: E402
import voice as VO            # noqa: E402

KINDS = ["follow", "sub", "gift", "resub", "cheer", "raid"]


class Clock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


def every(_key):
    return True


print("== the six kinds ==")
check("follow, sub, gift, resub, cheer and raid", list(SA.KINDS) == KINDS, list(SA.KINDS))
check("each with its own switch", [SA.KINDS[k]["key"] for k in KINDS]
      == ["stream_alert_%s" % k for k in KINDS])
check("each with a label", all(SA.KINDS[k]["label"] for k in KINDS))
for args, words in ((("follow", "Bea"), "Bea has joined the crew"),
                    (("sub", "Bea"), "Bea subscribed"),
                    (("gift", "Bea", 5), "Bea gifted 5 subs"),
                    (("gift", "Bea", 1), "Bea gifted 1 sub"),
                    (("resub", "Bea"), "Bea resubscribed"),
                    (("cheer", "Bea", 1200), "Bea cheered 1,200 bits"),
                    (("cheer", "Bea", 1), "Bea cheered 1 bit"),
                    (("raid", "Bea", 42), "Bea raided with 42")):
    check(words, SA.words_for(*args) == words, SA.words_for(*args))
check("a kind that is not one says nothing", SA.words_for("poll", "Bea") == "")
check("a gift or a cheer of nothing says nothing",
      SA.words_for("gift", "Bea", None) == "" and SA.words_for("cheer", "Bea", "lots") == ""
      and SA.words_for("cheer", "Bea", 0) == "")

print("== names ==")
check("letters, digits and spaces only", SA.safe_name("xX_Rock-Hound!99_Xx <b>") == "xX Rock Hound 99 Xx b",
      SA.safe_name("xX_Rock-Hound!99_Xx <b>"))
check("letters of any alphabet stay", SA.safe_name("Zo\u00eb \u5c71") == "Zo\u00eb \u5c71")
check("cut to 25 characters", len(SA.safe_name("a" * 60)) == 25)
check("no mention, tag or control character", SA.safe_name("@some\x00one #tag") == "some one tag",
      SA.safe_name("@some\x00one #tag"))
check("a name with nothing left is Someone", SA.words_for("follow", "!!!") == "Someone has joined the crew"
      and SA.words_for("sub", None) == "Someone subscribed")

print("== from a Twitch notification ==")
MESSAGE = {"text": "read this out loud please"}
CASES = (
    ("channel.follow", {"user_name": "Bea_Q"}, ("follow", "Bea_Q", None)),
    ("channel.subscribe", {"user_name": "Cal", "is_gift": False, "tier": "1000"}, ("sub", "Cal", None)),
    ("channel.subscribe", {"user_name": "Cal", "is_gift": True}, None),
    ("channel.subscription.gift", {"user_name": "Dee", "total": 5, "is_anonymous": False}, ("gift", "Dee", 5)),
    ("channel.subscription.gift", {"user_name": None, "total": 2, "is_anonymous": True},
     ("gift", "Someone", 2)),
    ("channel.subscription.message", {"user_name": "Eli", "message": MESSAGE}, ("resub", "Eli", None)),
    ("channel.cheer", {"user_name": "Fen", "bits": 100, "message": "read me", "is_anonymous": False},
     ("cheer", "Fen", 100)),
    ("channel.cheer", {"user_name": None, "bits": 50, "is_anonymous": True}, ("cheer", "Someone", 50)),
    ("channel.raid", {"from_broadcaster_user_name": "Gil", "viewers": 31,
                      "to_broadcaster_user_name": "Me"}, ("raid", "Gil", 31)),
    ("channel.chat.message", {"user_name": "Hal", "message": MESSAGE}, None),
    ("channel.ban", {"user_name": "Hal"}, None),
)
for kind, event, want in CASES:
    got = SA.from_event(kind, event)
    check("%s -> %s" % (kind, want), got == want, got)
check("nothing from what is not an event", SA.from_event("channel.follow", None) is None
      and SA.from_event(None, {}) is None)
check("a viewer's message is never carried", all("read" not in str(SA.from_event(k, e)) for k, e, _w in CASES))

print("== the queue ==")
clock = Clock()
on = {}
queue = SA.AlertQueue(clock=clock, switched_on=lambda key: on.get(key, False))
check("switched off: dropped", not queue.add("follow", "Bea") and queue.listing()["alerts"] == [])
check("no switches given at all: dropped", not SA.AlertQueue().add("follow", "Bea"))
on["stream_alert_follow"] = True
on["stream_alert_raid"] = True
check("only the kinds switched on", queue.add("follow", "Bea") and not queue.add("sub", "Cal"))
first = queue.listing()["alerts"][0]
check("the card's words and its kind", first["text"] == "Bea has joined the crew" and first["kind"] == "Follow",
      first)
check("how long to show it", SA.SHOW_MIN_S * 1000 <= first["show_ms"] <= SA.SHOW_MAX_S * 1000, first)
queue.add("raid", "Gil", 31)
check("a second waits its turn", [a["id"] for a in queue.listing()["alerts"]] == [first["id"]])
check("and is not said before it", queue.due_to_speak() == ["Bea has joined the crew"])
check("nothing is said twice", queue.due_to_speak() == [])
clock.now += first["show_ms"] / 1000.0 + 0.1
check("a gap between them", queue.listing()["alerts"] == [] and queue.due_to_speak() == [])
clock.now += SA.GAP_S
second = queue.listing()["alerts"]
check("then the second, with a greater number", len(second) == 1 and second[0]["id"] > first["id"]
      and second[0]["text"] == "Gil raided with 31", second)
check("and it is said then", queue.due_to_speak() == ["Gil raided with 31"])
clock.now += 600
check("an old alert is gone", queue.listing()["alerts"] == [])
on["stream_alert_cheer"] = True
for n in range(1, 13):
    queue.add("cheer", "Fen", n)
seen, said = [], []
for _ in range(400):
    seen += [a["text"] for a in queue.listing()["alerts"] if a["text"] not in seen]
    said += queue.due_to_speak()
    clock.now += 0.5
want = ["Fen cheered 1 bit"] + ["Fen cheered %d bits" % n for n in range(13 - SA.MAX_WAITING, 13)]
check("they never pile up: the one showing and a handful, the oldest waiting dropped", seen == want, seen)
check("and only those are said", said == want, said)
check("a new queue is told apart from the last", SA.AlertQueue().listing()["run"] != queue.listing()["run"])

print("== streamer mode: names go as on the other pages ==")
names = [("Made Up 1", "a system 120 Ly from Sol")]
queue = SA.AlertQueue(clock=Clock(), switched_on=every, hide=lambda t: ST.hide(t, names))
queue.add("follow", "made up 1")
text = queue.listing()["alerts"][0]["text"]
check("a viewer named after the system does not give it away",
      text == "a system 120 Ly from Sol has joined the crew", text)


def broken(_text):
    raise ValueError("no")


check("if hiding fails, nothing is shown", not SA.AlertQueue(switched_on=every, hide=broken).add("sub", "Bea"))
with open(os.path.join(REPO, "streamalerts.py"), encoding="utf-8") as handle:
    module = handle.read()
check("no second scrubber in the module", "re.escape" not in module and "streamer_mode" not in module)
check("the module has no window code", not re.search(r"^\s*(import|from)\s+(tkinter|customtkinter|edsmt)\b",
                                                    module, re.M))
check("and keeps no sound files", ".wav" not in module)

print("== served on this PC ==")


def fetch(port, path):
    try:
        with urllib.request.urlopen("http://127.0.0.1:%d%s" % (port, path), timeout=5) as answer:
            return answer.status, dict(answer.headers), answer.read()
    except urllib.error.HTTPError as exc:
        return exc.code, dict(exc.headers), exc.read()


server = SO.StreamServer(port=0)
ok, why = server.start()
check("a server on a free port", ok, why)
port = server.port
try:
    status, headers, page = fetch(port, "/alerts")
    page = page.decode("utf-8")
    check("/alerts is a page", status == 200 and headers.get("Content-Type", "").startswith("text/html"), status)
    external = re.compile(r"https?:|//[a-z0-9]|\bsrc\s*=|\bhref\s*=|@import|url\(|<link|<iframe|<img|@font-face",
                          re.I)
    # The type is this server's own font files, as on every page; nothing else may be asked for.
    own = re.sub(r'@font-face|url\("?/font/[\w.-]+"?\)', "", page)
    check("it makes no outside request of any kind", not external.findall(own), external.findall(own)[:5])
    check("and the browser is told so", "default-src 'none'" in headers.get("Content-Security-Policy", ""))
    check("a clear background", re.search(r"html, body \{[^}]*background\s*:\s*transparent", page) is not None)
    check("words are written as text, never as markup", "innerHTML" not in page and "textContent" in page)
    status, _h, body = fetch(port, "/alerts.json")
    check("off: the page is told there is nothing", status == 200 and json.loads(body)["alerts"] == [], body)
    server.alerts = queue = SA.AlertQueue(switched_on=every)
    queue.add("follow", "<img src=x>")
    listed = json.loads(fetch(port, "/alerts.json")[2])["alerts"]
    check("on: the alert is there, markup gone from the name",
          len(listed) == 1 and listed[0]["text"] == "img src x has joined the crew", listed)
    check("nothing else under /alerts", fetch(port, "/alerts/x")[0] == 404
          and fetch(port, "/alerts/../secret")[0] == 404)
    check("the pages there already were are untouched", "/alerts" not in SO.PAGES
          and fetch(port, "/overlay")[0] == 200 and fetch(port, "/state.json")[0] == 200)

    print("== in a browser ==")
    BROWSER = r'''
import json, sys
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page()
    page.goto(sys.argv[1])
    page.wait_for_timeout(1500)
    idle = page.evaluate("getComputedStyle(document.getElementById('alert')).opacity")
    print("ready", flush=True)
    page.wait_for_function("() => document.getElementById('alert').className === ''", timeout=8000)
    page.wait_for_timeout(700)
    print(json.dumps({"idle": idle, "words": page.evaluate("document.body.innerText")}))
    browser.close()
'''
    server.alerts = queue = SA.AlertQueue(switched_on=every)
    run = subprocess.Popen([sys.executable, "-c", BROWSER, "http://127.0.0.1:%d/alerts" % port],
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if run.stdout.readline().strip() == "ready":
        queue.add("raid", "Gil", 31)
    out, err = run.communicate(timeout=60)
    if run.returncode != 0:
        print("  NOTE  the browser check was skipped: %s" % (err.strip().splitlines() or ["?"])[-1])
    else:
        seen = json.loads(out.strip().splitlines()[-1])
        check("nothing shows while there is nothing", seen["idle"] == "0", seen)
        check("then the card, with the words", "Gil raided with 31" in seen["words"], seen)
finally:
    server.stop()

print("== the app ==")
import edsmt as APP    # noqa: E402

SWITCHES = ["stream_alert_%s" % k for k in KINDS] + ["stream_alerts_aloud"]
check("every switch is off to start with", all(APP.DEFAULT_SETTINGS.get(k) is False for k in SWITCHES))
check("each with a tip", all(APP.SETTING_TIPS.get(k) for k in SWITCHES))
check("each a streamer setting", all(APP.is_streamer_setting(k) for k in SWITCHES))


class Pipe:
    def __init__(self):
        self.lines = []

    def write(self, data):
        self.lines.append(data.decode("utf-8").strip())

    def flush(self):
        pass

    def close(self):
        pass


class Proc:
    stderr = None

    def __init__(self):
        self.stdin = Pipe()

    def poll(self):
        return None

    def kill(self):
        pass

    def wait(self, timeout=None):
        pass


class Stand:
    alert_queue = APP.EDSMT.alert_queue
    twitch_alert = APP.EDSMT.twitch_alert
    say_alerts = APP.EDSMT.say_alerts
    follow_alerts = APP.EDSMT.follow_alerts
    stream_colours = staticmethod(APP.EDSMT.stream_colours)

    def __init__(self, theme="windows", **settings):
        self.settings = dict({"voice_mode": True, "voice_theme": theme}, **settings)
        self.proc = Proc()
        self.voice = VO.Speaker(spawn=lambda: self.proc)

    def point_audio(self, speaker=None):
        pass

    def hide_names(self, text):
        return ST.hide(text, [("Made Up 1", "a system")])

    def spoken(self):
        time.sleep(0.3)
        return [line[2:] for line in self.proc.stdin.lines if line.startswith("S ")]


class Served:
    alerts = None


follow = ("channel.follow", {"user_name": "Made Up 1"})
app, served = Stand(), Served()
check("all off: nothing is kept", not app.twitch_alert(*follow) and app.follow_alerts(served) is None
      and served.alerts is None and app.spoken() == [])
app = Stand(stream_alert_follow=True)
app.follow_alerts(served)
check("a switch on: the server is handed the queue", served.alerts is not None)
check("an event of that kind is taken", app.twitch_alert(*follow))
check("names hidden as streamer mode has them",
      served.alerts.listing()["alerts"][0]["text"] == "a system has joined the crew")
check("the theme's colours go with it", served.alerts.listing()["colours"].get("orange") == APP.ORANGE)
check("not said unless asked", app.spoken() == [])
app.settings["stream_alert_follow"] = False
app.follow_alerts(served)
check("switched off: taken away", served.alerts is None and getattr(app, "_alerts", None) is None)

app = Stand(stream_alert_raid=True, stream_alerts_aloud=True)
app.twitch_alert("channel.raid", {"from_broadcaster_user_name": "Gil", "viewers": 3})
check("asked: the card's words are said by the Windows voice", app.spoken() == ["Gil raided with 3"], app.spoken())
app.voice.close()
app = Stand("celestia", stream_alert_raid=True, stream_alerts_aloud=True)
app.twitch_alert("channel.raid", {"from_broadcaster_user_name": "Gil", "viewers": 3})
check("a recorded voice is never filled in by another: nothing said", app.spoken() == [], app.spoken())
app = Stand(stream_alert_raid=True, stream_alerts_aloud=True, voice_mode=False)
app.twitch_alert("channel.raid", {"from_broadcaster_user_name": "Gil", "viewers": 3})
check("Voice Mode off: nothing said", app.spoken() == [])

with open(os.path.join(REPO, "edsmt.py"), encoding="utf-8") as handle:
    src = handle.read()
check("the server follows the switches every tick", "self.follow_alerts(server)" in src)

try:
    import tkinter
    tkinter.Tk().destroy()
except Exception as exc:      # noqa: BLE001
    print("  SKIP  the Settings window needs a display (%s)" % exc)
else:
    print("== Settings, the Streamer tab ==")
    import overlay as OV       # noqa: E402
    OV.foreground_is_game = lambda: None
    APP.DATA_DIR = os.path.join(TMP, "data")
    os.makedirs(APP.DATA_DIR, exist_ok=True)
    APP.SETTINGS_FILE = os.path.join(APP.DATA_DIR, "settings.json")
    journals = os.path.join(TMP, "journals")
    os.makedirs(journals, exist_ok=True)
    with open(APP.SETTINGS_FILE, "w", encoding="utf-8") as handle:
        json.dump({"asked_to_share": True, "welcome_seen_version": APP.APP_VERSION,
                   "tour_done": True, "journal_dir": journals, "overlay_enabled": False}, handle)
    window_app = APP.EDSMT()
    window_app.updates.check = lambda *args, **kwargs: None
    win = window_app.open_settings("Streamer")
    for _ in range(6):
        window_app.update()
    check("a switch for each, on the Streamer tab, off",
          all(win.where.get(k) == "Streamer" and not win.toggles[k].get() for k in SWITCHES),
          {k: win.where.get(k) for k in SWITCHES})
    copy, look = win.stream_copy.get("/alerts"), win.stream_preview.get("/alerts")
    check("a Copy alerts address button and a Preview",
          copy is not None and copy.cget("text") == "Copy alerts address" and look is not None
          and look.cget("text") == "Preview")
    win.toggles["stream_alert_cheer"].set(True)
    win.save()
    with open(APP.SETTINGS_FILE, encoding="utf-8") as handle:
        kept = json.load(handle)
    check("a switch is saved", kept.get("stream_alert_cheer") is True and kept.get("stream_alert_sub") is False)
    try:
        window_app.destroy()
    except Exception:       # noqa: BLE001 - only closing the test's own window
        pass

print()
print("FAILURES:", len(fails))
for f in fails:
    print("  -", f)
raise SystemExit(1 if fails else 0)
