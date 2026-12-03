"""1.202: "Show me round" brings the Map tab forward first.

From play, 26 November: the tour started from the Earnings tab, and its steps
- the map, the keys, the deposit fields - pointed at things that were not on
screen. Starting it from any tab now shows the Map, then draws the first step.

    xvfb-run -a -s "-screen 0 1920x1200x24" python3.12 tests/test_1202_tour.py
"""
import faulthandler
import os
import sys
import tempfile
import types

faulthandler.dump_traceback_later(300, exit=True)
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-tour1203-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["XDG_DATA_HOME"] = os.path.join(TMP, "xdg")
os.environ["HOME"] = TMP

import edsmt as A           # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


shown_when_drawn = []
real_tour = A.TourWindow


class FakeTour:
    """Records which tab was showing when the first step would be drawn."""
    def __init__(self, app):
        shown_when_drawn.append(app.active_tab)


A.TourWindow = FakeTour


def app_on(tab):
    app = types.SimpleNamespace(settings={"tour_done": True}, active_tab=tab, touring=None,
                                updates=0, said=[])
    app.show_map = lambda: setattr(app, "active_tab", "map") or True
    app.update_idletasks = lambda: None
    app.say = lambda *a, **k: app.said.append(a)
    return app


try:
    for tab in ("earnings", "find", "sites", "land", "powerplay", "leaderboard"):
        shown_when_drawn.clear()
        app = app_on(tab)
        opened = A.EDSMT.start_tour(app, force=True)
        check("from %s: the tour opens, and the Map is showing when its first step is drawn" % tab,
              opened is True and shown_when_drawn == ["map"], (opened, shown_when_drawn))
    shown_when_drawn.clear()
    app = app_on("map")
    app.show_map = lambda: (_ for _ in ()).throw(AssertionError("the map was already showing"))
    check("from the Map nothing is switched", A.EDSMT.start_tour(app, force=True) is True
          and shown_when_drawn == ["map"])
    shown_when_drawn.clear()
    app = app_on("earnings")
    app.show_map = lambda: (_ for _ in ()).throw(RuntimeError("no map"))
    check("if the map cannot come forward the tour still opens, and says why",
          A.EDSMT.start_tour(app, force=True) is True and shown_when_drawn == ["earnings"]
          and app.said and "map" in app.said[0][0].lower(), (shown_when_drawn, app.said))
finally:
    A.TourWindow = real_tour

print("FAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
