"""1.204: Settings is a tab of the main window, not a window of its own.

The same Settings frame - its ten tabs, Save and Close - is shown in the
map's place, like Find and Earnings. The Settings button in the top bar opens
it and stays lit while it is on show; Close or Save puts the map back. With
the tools-as-tabs switch off it is a window as before.

    python tests/test_1204_settingstab.py
"""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-settingstab-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from waitlib import settled   # noqa: E402


fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


try:
    import tkinter
    tkinter.Tk().destroy()
except Exception as _exc:
    print("  SKIP  needs a display (%s). Run it under xvfb-run." % _exc)
    raise SystemExit(0)

import overlay as OV    # noqa: E402
OV.foreground_is_game = lambda: None
import edsmt as A       # noqa: E402
A.DATA_DIR = os.path.join(TMP, "data")
os.makedirs(A.DATA_DIR, exist_ok=True)
A.SETTINGS_FILE = os.path.join(A.DATA_DIR, "settings.json")
JOURNALS = os.path.join(TMP, "journals")
os.makedirs(JOURNALS, exist_ok=True)
with open(A.SETTINGS_FILE, "w", encoding="utf-8") as _f:
    json.dump({"asked_to_share": True, "welcome_seen_version": A.APP_VERSION,
               "tour_done": True, "journal_dir": JOURNALS, "overlay_enabled": False}, _f)
app = A.EDSMT()
app.geometry("1600x1000+0+0")
app.updates.check = lambda *args, **kwargs: None


def pump(times=4):
    settled(app, times)


def tops():
    """Every window of its own the app has made."""
    return [w for w in app.winfo_children() if isinstance(w, A.ctk.CTkToplevel)]


pump()
before = len(tops())

print("== it opens as a tab ==")
win = app.open_settings()
pump(6)
check("a Settings frame, not a window", not isinstance(win, A.ctk.CTkToplevel), type(win).__mro__)
check("in the main window's tool area", win.docked and win.master is app.tool_area)
check("no new window of its own", len(tops()) == before, tops())
check("on show where the map was", app.active_tab == "settings" and win.winfo_manager() == "place"
      and app.plan.winfo_manager() == "")
check("the same tabs, as before", list(win.pages) == list(A.SETTINGS_TABS))
check("the top bar's Settings button is lit while it is on show",
      app.tour_settings.cget("fg_color") == A.ORANGE, app.tour_settings.cget("fg_color"))

print("== asking again ==")
check("the same frame comes back, not a second", app.open_settings() is win)
check("a named tab turns to it", app.open_settings("Audio") is win and win.tabs.get() == "Audio")
app.pick_tab("find")
pump(4)
check("another tab takes its place and the button goes dull",
      app.active_tab == "find" and app.tour_settings.cget("fg_color") != A.ORANGE)
check("Settings keeps what was on it", win.winfo_exists() and win.tabs.get() == "Audio")
check("the button brings it back", app.open_settings() is win and app.active_tab == "settings")

print("== closing ==")
win.destroy()
pump(4)
check("Close puts the map back", app.active_tab == "map" and app.plan.winfo_manager() == "grid")
check("the button goes dull again", app.tour_settings.cget("fg_color") != A.ORANGE)
again = app.open_settings()
pump(4)
check("and it opens again, new", again is not win and again.winfo_exists() and again.docked)
again.destroy()
pump(3)

print("== a key being picked stays inside Settings ==")
with open(os.path.join(REPO, "edsmt.py"), encoding="utf-8") as handle:
    source = handle.read()
capture = source.split("    def _capture(self, key):")[1].split("\n    def ")[0]
check("the main window's own F-keys do not also fire", '"break"' in capture, capture[-400:])

print("== the switch off: a window as before ==")
app.settings["tools_as_tabs"] = False
loose = app.open_settings()
pump(4)
check("Settings is then in a window of its own", not loose.docked and len(tops()) == before + 1)
check("and the map stays on show", app.active_tab == "map")
loose.destroy()
pump(3)
app.settings["tools_as_tabs"] = True

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
