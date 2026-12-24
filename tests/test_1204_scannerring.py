"""1.204: the scanner ring on the scope has a switch in Settings.

The 2 km ring round the Rhino was always drawn. It is on as standard and
can now be switched off, like the other things drawn on the scope.

    python tests/test_1204_scannerring.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-ring-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

import overlay as OV      # noqa: E402
import edsmt as APP       # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


class Canvas:
    def __init__(self):
        self.ovals = 0

    def create_oval(self, *args, **kwargs):
        self.ovals += 1


class View:
    def radius_px(self, metres):
        return metres / 20.0


class Scope:
    def __init__(self, prefs):
        self.canvas = Canvas()
        self.map_prefs = prefs
        self.labels = []

    _map_prefs = OV.Overlay._map_prefs

    def _later(self, *args, **kwargs):
        self.labels.append(args)


PLAN = {"commander": {"offscreen": False, "x": 200, "y": 200}, "extent_m": 3000}


def drawn(prefs):
    scope = Scope(prefs)
    OV.Overlay._scanner(scope, View(), PLAN)
    return scope.canvas.ovals, len(scope.labels)


print("\n-- the setting --")
check("the ring is on as standard", APP.DEFAULT_SETTINGS.get("scanner_ring") is True,
      APP.DEFAULT_SETTINGS.get("scanner_ring"))
check("it has a tip that says what it is", "2 km" in APP.SETTING_TIPS.get("scanner_ring", ""),
      APP.SETTING_TIPS.get("scanner_ring"))


class App:
    map_prefs = APP.EDSMT.map_prefs
    golden_radius = lambda self: 1250          # noqa: E731
    last_marked_commodity = lambda self: ""    # noqa: E731

    def __init__(self, settings):
        self.settings = settings


on = App(dict(APP.DEFAULT_SETTINGS)).map_prefs()
off = App(dict(APP.DEFAULT_SETTINGS, scanner_ring=False)).map_prefs()
check("the scope is told: on from the defaults, off when switched off",
      on.get("scanner_ring") is True and off.get("scanner_ring") is False,
      (on.get("scanner_ring"), off.get("scanner_ring")))

print("\n-- the scope --")
check("on: the ring and its label are drawn", drawn({"scanner_ring": True}) == (1, 1), drawn({"scanner_ring": True}))
check("nothing said about it (an older caller): still drawn", drawn({}) == (1, 1), drawn({}))
check("off: no ring and no label", drawn({"scanner_ring": False}) == (0, 0), drawn({"scanner_ring": False}))

print("\n-- Settings --")
with open(os.path.join(REPO, "edsmt.py"), encoding="utf-8") as handle:
    source = handle.read()
check("Settings has the switch", 'self._switch(body, "scanner_ring",' in source)

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
