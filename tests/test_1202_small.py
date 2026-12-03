"""1.202: the small decided ones.

  * the proximity sonar is off: switched off once on updating, and never on
    in a new install ("REMOVE PROXIMITY SENSOR ON AND SWITCH TO OFF");
  * the overlay shows only while a Rhino is driven in a new install; a copy
    already in use keeps what it had;
  * testers 2020HeinSite and SnazzyNinja are credited in About;
  * a service that is not answering is said once, with since when, not on
    every send ("Say since when");
  * Earnings, This session: when the Rhino will be full (72 t) and when the
    ship will be, and the merits the session is estimated to earn.

    xvfb-run -a -s "-screen 0 1920x1200x24" python3.12 tests/test_1202_small.py
"""
import faulthandler
import io
import json
import os
import sys
import tempfile
import time
import types

faulthandler.dump_traceback_later(300, exit=True)
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-small1202-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["XDG_DATA_HOME"] = os.path.join(TMP, "xdg")
os.environ["HOME"] = TMP

import outage as OT       # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


def read(*parts):
    with io.open(os.path.join(REPO, *parts), encoding="utf-8") as handle:
        return handle.read()


print("== a service that is not answering: once, and since when ==")
T0 = time.mktime((2026, 11, 25, 2, 47, 0, 0, 0, -1))
book = {}
down = OT.Outage("Inara", book)
first = down.failed("inara.cz accepted the request and sent nothing back.", T0)
check("the first failure is said in full", first.startswith("Inara: inara.cz accepted the request"), first)
check("the next one, a minute later, is not said again", down.failed("the same", T0 + 60) == "")
check("nor the one after", down.failed("the same", T0 + 600) == "")
later = down.failed("the same", T0 + OT.REMIND_S + 5)
check("after a while it is said again, with since when and for how long",
      later.startswith("Inara has not answered since 02:47") and "(%s)" % OT.span(OT.REMIND_S + 5) in later
      and "not EDSMT" not in later, later)
check("since when is kept with the settings, so a restart does not forget it",
      json.loads(json.dumps(book)) == book and OT.Outage("Inara", book).since == T0, book)
again = OT.Outage("Inara", book)
said = again.failed("the same", T0 + 3 * 3600)
check("after a restart the first failure says since when at once",
      said.startswith("Inara has not answered since 02:47") and "3h 00m" in said, said)
back = again.worked(T0 + 3 * 3600 + 600)
check("when it answers again that is said, once, with how long it was away",
      back == "Inara is answering again. It had not since 02:47 (3h 10m)." and again.worked(T0 + 4 * 3600) == "", back)
check("and the settings hold nothing of it any more", not book.get(OT.KEY, {}).get("Inara"), book)
check("a service that was never down says nothing on a good answer", OT.Outage("Inara", {}).worked(T0) == "")
day = OT.Outage("Inara", {})
day.failed("x", T0)
check("down since another day: the day is said too",
      "since 25 Nov 02:47" in day.failed("x", T0 + 30 * 3600), day.failed("x", T0 + 31 * 3600))
check("how long, in words", OT.span(59) == "<1m" and OT.span(3600 * 26 + 120) == "1d 2h" and OT.span(125 * 60) == "2h 05m")

print("== in the app ==")
import edsmt as A            # noqa: E402

print("-- sonar --")
check("off in a new install", A.DEFAULT_SETTINGS["sonar"] is False)
A.SETTINGS_NOTICE[:] = []
was_on = A.upgrade_sonar({**A.DEFAULT_SETTINGS, "sonar": True}, {"sonar": True, "voice_mode": True})
check("a copy that had it on has it switched off, once", was_on["sonar"] is False and was_on[A.SONAR_RESET] is True, was_on.get("sonar"))
check("and is told, with where to turn it back on",
      any("proximity sonar" in line and "Settings" in line for line in A.SETTINGS_NOTICE), A.SETTINGS_NOTICE)
A.SETTINGS_NOTICE[:] = []
kept = A.upgrade_sonar({**A.DEFAULT_SETTINGS, "sonar": True}, {"sonar": True, A.SONAR_RESET: True})
check("switched on again afterwards, it stays on", kept["sonar"] is True and A.SETTINGS_NOTICE == [], A.SETTINGS_NOTICE)
A.SETTINGS_NOTICE[:] = []
new = A.upgrade_sonar(dict(A.DEFAULT_SETTINGS), {})
check("a new install: off, nothing to say", new["sonar"] is False and new[A.SONAR_RESET] is True and A.SETTINGS_NOTICE == [])
off = A.upgrade_sonar({**A.DEFAULT_SETTINGS, "sonar": False}, {"sonar": False})
check("a copy that had it off is told nothing", off["sonar"] is False and A.SETTINGS_NOTICE == [])
check("the spoken directions and Voice Mode are left as they were",
      A.upgrade_sonar({**A.DEFAULT_SETTINGS, "sonar": True, "voice_directions": True, "voice_mode": True},
                      {"sonar": True})["voice_directions"] is True)
check("load_settings runs it", "upgrade_sonar(" in read("edsmt.py").split("def load_settings")[1].split("\ndef ")[0])

print("-- the overlay, only in the Rhino --")
check("on in a new install (25 Nov 2026)", A.DEFAULT_SETTINGS["overlay_rhino_only"] is True)
check("a new install has it on", A.upgrade_overlay_rhino(dict(A.DEFAULT_SETTINGS), {})["overlay_rhino_only"] is True)
check("a copy in use that never chose keeps the overlay everywhere, as it had",
      A.upgrade_overlay_rhino(dict(A.DEFAULT_SETTINGS), {"overlay_enabled": True})["overlay_rhino_only"] is False)
check("a copy that chose keeps its choice",
      A.upgrade_overlay_rhino({**A.DEFAULT_SETTINGS, "overlay_rhino_only": False},
                              {"overlay_rhino_only": False})["overlay_rhino_only"] is False
      and A.upgrade_overlay_rhino({**A.DEFAULT_SETTINGS, "overlay_rhino_only": True},
                                  {"overlay_rhino_only": True})["overlay_rhino_only"] is True)

print("-- testers --")
for name in ("CMDR 2020HeinSite", "CMDR SnazzyNinja"):
    check("%s is credited in About" % name, name in A.BETA_TESTERS, A.BETA_TESTERS)
check("nobody was taken off", all(n in A.BETA_TESTERS for n in (
    "CMDR MJH430", "CMDR StarTopaz", "CMDR Flossy", "CMDR Gamer Joe", "CMDR Rumphrend", "CMDR Todd Jenkins")))

print("-- Inara on the status line --")
app = A.EDSMT.__new__(A.EDSMT)
app.settings = dict(A.DEFAULT_SETTINGS)
app.lines = []
app.say = lambda text, colour=None, **kw: app.lines.append(text)
A.save_settings = lambda data: None
app.inara_said(False, "inara.cz accepted the request and sent nothing back.", now=T0)
app.inara_said(False, "inara.cz accepted the request and sent nothing back.", now=T0 + 120)
app.inara_said(False, "inara.cz accepted the request and sent nothing back.", now=T0 + 240)
check("three failed sends are one line", len(app.lines) == 1 and app.lines[0].startswith("Inara: "), app.lines)
app.inara_said(True, "3 event(s) accepted", now=T0 + 900)
check("back: said once, then the usual line", app.lines[1].startswith("Inara is answering again")
      and app.lines[2] == "Inara: 3 event(s) accepted", app.lines)
check("the worker's answers go through it", "self.inara_said(ok, message)" in read("edsmt.py"))

print("-- Earnings: when the Rhino and the ship will be full, and the merits to come --")
for name in ("Rhino full", "Ship full", "Est. merits"):
    check("%s is a card with a note of its own" % name, name in A.SESSION_CARDS and A.SESSION_CARD_TIPS.get(name))
check("72 tonnes is said on the Rhino's", "72" in A.SESSION_CARD_TIPS["Rhino full"])


class Books:
    paused = False

    def __init__(self, run):
        self.rhino = run


RUN = {"id": "s1", "started": "2026-11-25T17:00:00Z", "ended": "2026-11-25T18:00:00Z",
       "mined": "Monazite:36", "sold": "", "earned": "0", "closed": ""}


def session_app(in_srv, rhino_t=36, merits_est=None):
    app = types.SimpleNamespace()
    app.earnings = Books(dict(RUN))
    app.extras = None
    app.watcher = types.SimpleNamespace(in_srv=in_srv, srv_total=rhino_t, rhino_out=True, power="Felicia Winters")
    app.session_estimate = lambda run: {"hours": 1.0, "tonnes": 36, "t_hr": 36.0, "earned": 0.0, "value": 3600000.0,
                                        "cr_hr": 3600000.0, "merits_hr": merits_est, "merits_unsold": merits_est,
                                        "lines": [], "kinds": set()}
    app.fill_lines = lambda run=None, now=None, anywhere=False: (
        {"rhino": "in 1h 00m  36/72 t", "ship": "in 5h 00m  300/1227 t"} if (in_srv or anywhere) else {})
    return app


view = A.current_session(session_app(True), [], now=time.mktime(time.strptime("2026-11-25T18:00:00", "%Y-%m-%dT%H:%M:%S")))
cards = {name: text for name, text, _colour in view["cards"]}
check("every card has a figure or a dash, in the order they are laid out",
      [name for name, _t, _c in view["cards"]] == list(A.SESSION_CARDS), [n for n, _t, _c in view["cards"]])
check("Rhino full says when, and how full of 72", cards["Rhino full"] == "in 1h 00m  36/72 t", cards["Rhino full"])
check("Ship full says when, and how full", cards["Ship full"] == "in 5h 00m  300/1227 t", cards["Ship full"])
aboard = A.current_session(session_app(False), [])
check("they are there in the ship too, not only in the Rhino",
      {n: t for n, t, _c in aboard["cards"]}["Rhino full"] == "in 1h 00m  36/72 t")
check("no estimate of merits until the rate is learnt", cards["Est. merits"] == A.CARD_NONE, cards["Est. merits"])
rated = A.current_session(session_app(True, merits_est=4321.4), [])
check("then the session's merits to come are a figure of their own",
      {n: t for n, t, _c in rated["cards"]}["Est. merits"] == "~4,321", {n: t for n, t, _c in rated["cards"]})
none = A.current_session(types.SimpleNamespace(earnings=None), [])
check("with no session, a dash on every card", all(text == A.CARD_NONE for _n, text, _c in none["cards"])
      and len(none["cards"]) == len(A.SESSION_CARDS))
source = read("edsmt.py")
check("the fill lines can be asked for outside the Rhino", "def fill_lines(self, run=None, now=None, anywhere=False)" in source)
check("outage is in both build specs", all('"outage"' in read("build", s) for s in ("EDSMT.spec", "EDSMT-onefile.spec")))
guide = read("docs", "GUIDE.md")
check("the guide names the new cards", "Rhino full" in guide and "Ship full" in guide and "Est. merits" in guide)

print("FAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
