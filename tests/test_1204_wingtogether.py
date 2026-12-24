"""1.204: Earnings adds up what the wing mined together, and says there is no
data yet until the wing link passes tonnes on.

    python tests/test_1204_wingtogether.py
"""
import json
import os
import re
import sys
import tempfile
import types

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-wingtogether-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

import survey as SV        # noqa: E402
import wingtotals as WT    # noqa: E402
import edsmt as APP        # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


def row(started, ended, tonnes, earned=0, kind=SV.RHINO):
    return {"kind": kind, "started": started, "ended": ended, "cmdr": "Jameson",
            "mined": "Platinum:%d;Osmium:1" % (tonnes - 1), "credits": str(earned)}


T0 = SV._epoch("2026-12-20T20:00:00Z")
yesterday = row("2026-12-19T20:00:00Z", "2026-12-19T21:00:00Z", 500)
tonight = row("2026-12-20T19:30:00Z", "2026-12-20T20:30:00Z", 60, 9000000)

print("\n-- the sums --")
book = WT.Together()
check("no wing: no line", book.line([tonight], False) == "")
check("linked, nothing passed on: no data yet", "no data yet" in book.line([tonight], True)
      and "does not pass" in book.line([tonight], True), book.line([tonight], True))
book.hear({"tonnes": True, "members": []}, [], T0)
check("passed on, nobody has sent: no data yet", "no wingmate" in book.line([tonight], True))
bee = {"name": "Bee", "mined": {"s": "2026-12-20T19:50:00Z", "t": 40, "cr": 1000000}}
book.hear({"tonnes": True}, [bee, {"name": "Cee"}], T0 + 10)
bee["mined"] = {"s": "2026-12-20T19:50:00Z", "t": 83, "cr": 2000000}
book.hear({"tonnes": True}, [bee], T0 + 20)
got = book.totals([yesterday, tonight], "Jameson")
check("a later beat replaces an earlier one of the same session; yesterday is left out",
      (got["tonnes"], got["credits"]) == (143, 11000000), got)
check("you, then the wing", got["each"] == [("You", 60, 9000000), ("Bee", 83, 2000000)], got["each"])
bee["mined"] = {"s": "2026-12-20T21:00:00Z", "t": 10, "cr": 0}
book.hear({"tonnes": True}, [bee], T0 + 4000)
book.hear({"tonnes": True}, [], T0 + 5000)
check("a second session adds, and leaving keeps it", book.totals([], "")["tonnes"] == 93)
check("your own name coming back is not counted twice",
      (book.hear({"tonnes": True}, [dict(bee, name="cmdr jameson")], T0 + 5001),
       book.totals([tonight], "Jameson")["tonnes"])[1] == 153)
check("the line", book.line([tonight], True, "Jameson").startswith(
    "Wing together, since the link came up: 153 t, 11,000,000 Cr sold (You 60 t, Bee 93 t"),
    book.line([tonight], True, "Jameson"))
for bad in (None, 5, {}, {"s": 5, "t": 1}, {"s": ""}):
    check("not taken: %r" % (bad,), WT.read(bad) is None)
check("a silly figure is held to the most", WT.read({"s": "x", "t": 1e99, "cr": -4})["t"] == WT.TONNES_MAX
      and WT.read({"s": "x", "t": float("inf"), "cr": True}) == {"s": "x", "t": 0, "cr": 0})
check("only a Rhino session is sent", WT.pack(row("a", "b", 5, kind="ship")) is None and WT.pack(None) is None)

print("\n-- what a beat carries --")


class App:
    _wing_tonnes_beat = APP.EDSMT._wing_tonnes_beat
    wing_together = APP.EDSMT.wing_together
    take_wing = APP.EDSMT.take_wing
    take_wing_auto = APP.EDSMT.take_wing_auto

    def __init__(self):
        self.settings = {"wing_tonnes": True}
        self.earnings = types.SimpleNamespace(rhino=tonight, recent=lambda n: [])
        self.wing_mates, self.wing_auto_mates = [], []

    def say(self, *_a):
        pass

    speak = wing_live_marks = keep_wing_ground = say

    def wing_roster(self):
        return ["Bee"]

    def trouble(self, what, exc):
        raise exc


app = App()
beat = {}
app._wing_tonnes_beat(beat)
check("a server that has not said it takes them is sent none", beat == {}, beat)
app.take_wing(True, json.dumps({"members": []}))
app._wing_tonnes_beat(beat)
check("nor after an answer that does not say so", beat == {}, beat)
app.take_wing(True, json.dumps({"tonnes": True, "members": [bee]}))
app._wing_tonnes_beat(beat)
check("once it does, your session goes", beat == {"mined": {"s": tonight["started"], "t": 60, "cr": 9000000}}, beat)
check("and the wingmate's is kept", app.wing_together().has_data())
app.earnings = types.SimpleNamespace(rhino=None, recent=lambda n: [yesterday])
beat = {}
app._wing_tonnes_beat(beat)
check("a session over before the link came up is not sent", beat == {}, beat)
app.earnings.rhino = tonight
app.settings["wing_tonnes"], beat = False, {}
app._wing_tonnes_beat(beat)
check("switched off: not sent", beat == {}, beat)
auto = App()
auto.take_wing_auto(True, json.dumps({"tonnes": True, "members": [bee, dict(bee, name="Zed")]}))
check("the in-game link: only commanders in your own wing", list(auto.wing_together().mates) == ["bee"])
check("on as standard, with a tip", APP.DEFAULT_SETTINGS.get("wing_tonnes") is True
      and "wing" in APP.SETTING_TIPS.get("wing_tonnes", ""))
with open(os.path.join(REPO, "edsmt.py"), encoding="utf-8") as handle:
    source = handle.read()
check("Settings has the switch", 'self._switch(body, "wing_tonnes"' in source)
_tip = APP.SETTING_TIPS.get("wing_tonnes", "")
check("the tip says credits go too, to whom, that it starts on and is never public",
      all(w in _tip for w in ("credits", "nobody else", "On to start with", "Never public")), _tip)
for _doc in (("docs", "PRIVACY.md"), ("SECURITY.md",), ("docs", "GUIDE.md")):
    with open(os.path.join(REPO, *_doc), encoding="utf-8") as _handle:
        _said = " ".join(_handle.read().split())
    check("%s says the session's tonnes and credits go to the wing" % _doc[-1],
          ("Rhino session's" in _said or "your session's" in _said) and re.search(r"tonnes and (the )?credits", _said) is not None)


class Window:
    _summarise = APP.EarningsWindow._summarise

    def __init__(self, app):
        self.app, self._rows, self.text = app, [tonight], ""
        self.summary = self.holding = self

    def configure(self, text=""):
        self.text = text if "All time" in text else self.text

    _show_current = _session_buttons = _show_records = lambda self: None

    def _holding(self):
        return "hold"


App.wing_cmdr = lambda self: "Jameson"
for seen, want in ((None, "no data yet"), (bee, "Wing together, since the link came up: ")):
    shown = App()
    shown.settings["wing_link"] = True
    shown.earnings = SV.Earnings(os.path.join(TMP, "books"))
    if seen:
        shown.wing_together().hear({"tonnes": True}, [seen], T0)
    window = Window(shown)
    window._summarise()
    check("Earnings shows it: %s" % want, want in window.text, window.text)
check("every beat goes through it", "self._wing_tonnes_beat(beat)" in source)

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
