"""1.202: Settings opens once.

From play, 2 December: "if settings is open i can not open again" - asking for
Settings with one already open built a second window on top of it. The two ways
in (the app's own open_settings, and the welcome window's button, which ends at
it) now end at one window: asked for again, the open one is brought forward and
turned to the tab asked for; closing it lets it open again.

    xvfb-run -a -s "-screen 0 1920x1200x24" python3.12 tests/test_1202_onesettings.py
"""
import faulthandler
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
TMP = tempfile.mkdtemp(prefix="edsmt-onesettings-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["XDG_DATA_HOME"] = os.path.join(TMP, "xdg")
os.environ["HOME"] = TMP

import edsmt as A           # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from waitlib import settled   # noqa: E402


fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


print("== the method, with a stand-in for the window ==")


class Fake:
    made = []

    def __init__(self, app):
        self.alive, self.calls = True, []
        self.tabs = types.SimpleNamespace(set=lambda name: self.calls.append(("tab", name)))
        Fake.made.append(self)

    def winfo_exists(self):
        return self.alive

    def deiconify(self):
        self.calls.append("deiconify")

    def lift(self):
        self.calls.append("lift")

    def focus_force(self):
        self.calls.append("focus")


real = A.SettingsWindow
A.SettingsWindow = Fake
try:
    app = types.SimpleNamespace(ask_offers_again=lambda: False)
    one = A.EDSMT.open_settings(app)
    two = A.EDSMT.open_settings(app)
    check("asked for twice: one window", one is two and len(Fake.made) == 1, len(Fake.made))
    check("the second ask brought it forward", "lift" in one.calls and "focus" in one.calls, one.calls)
    three = A.EDSMT.open_settings(app, "Audio")
    check("a link that names a tab: the same window, turned to that tab",
          three is one and ("tab", "Audio") in one.calls and len(Fake.made) == 1, one.calls)
    A.EDSMT.open_settings(app, "no such tab")
    check("a name that is not a tab changes nothing", ("tab", "no such tab") not in one.calls)
    one.alive = False
    four = A.EDSMT.open_settings(app)
    check("closed, it opens again", four is not one and len(Fake.made) == 2, len(Fake.made))
    one_broken = Fake(app)
    one_broken.winfo_exists = lambda: (_ for _ in ()).throw(RuntimeError("gone"))
    app.settings_window = one_broken
    check("a window that cannot answer is replaced, not a reason to fail",
          A.EDSMT.open_settings(app) is not one_broken)
finally:
    A.SettingsWindow = real

print("== the real window, from the Settings button and from the welcome window ==")
try:
    import tkinter
    tkinter.Tk().destroy()
    have_display = True
except Exception as exc:    # noqa: BLE001
    have_display = False
    print("  SKIP  the real window needs a display (%s). Run it under xvfb-run." % exc)

if have_display:
    A.DATA_DIR = os.path.join(TMP, "data")
    os.makedirs(A.DATA_DIR, exist_ok=True)
    A.SETTINGS_FILE = os.path.join(A.DATA_DIR, "settings.json")
    journals = os.path.join(TMP, "journals")
    os.makedirs(journals, exist_ok=True)
    with open(A.SETTINGS_FILE, "w", encoding="utf-8") as fh:
        json.dump({"asked_to_share": True, "tour_done": True, "journal_dir": journals,
                   "voice_asked": True, "welcome_seen_version": A.APP_VERSION}, fh)
    live = A.EDSMT()
    live.geometry("1400x900+0+0")
    live.updates.check = lambda *args, **kwargs: None

    def pump(times=3):
        try:
            settled(live, times)
        except Exception:   # the window may be going
            pass

    def until(cond, seconds=6.0):
        end = time.time() + seconds
        while time.time() < end:
            try:
                if cond():
                    return True
            except Exception:    # noqa: BLE001
                pass
            pump(1)
            time.sleep(0.02)
        return False

    def windows():
        return [w for w in live.tool_area.winfo_children() if isinstance(w, A.SettingsWindow)]

    try:
        pump(5)
        first = live.open_settings()
        until(lambda: len(windows()) >= 1)
        live.open_settings()
        live.open_settings("Audio")
        pump(5)
        check("asked for three times: one Settings window", len(windows()) == 1, len(windows()))
        check("and it is the first", windows() and windows()[0] is first)
        check("turned to the tab asked for", first.tabs.get() == "Audio", first.tabs.get())
        live.open_settings("Keys")
        check("and to the next one asked for", first.tabs.get() == "Keys", first.tabs.get())
        # The welcome window's "check the settings" button asks the same way.
        live.after(10, live.open_settings)
        pump(10)
        until(lambda: False, seconds=0.2)
        check("from the welcome window's route: still one", len(windows()) == 1, len(windows()))
        first.destroy()
        until(lambda: not windows())
        again = live.open_settings()
        until(lambda: len(windows()) == 1)
        check("closed, it opens again, and is a new window", len(windows()) == 1 and again is not first)
    finally:
        try:
            live.destroy()
        except Exception:    # noqa: BLE001
            pass

print()
print("FAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
