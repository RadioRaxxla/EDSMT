"""1.204: the overlay's boxes step aside while a map or a panel is open."""
import os
import sys
import types

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import overlay as OV        # noqa: E402

FAILURES = []


def check(name, ok, seen=""):
    print("  %s  %s%s" % ("ok  " if ok else "FAIL", name, "" if ok else "   <-- %s" % (seen,)))
    if not ok:
        FAILURES.append(name)


class Win:
    """A box's window, saying only whether it is up."""
    def __init__(self):
        self.up = True

    def deiconify(self):
        self.up = True

    def withdraw(self):
        self.up = False

    def lift(self):
        pass


def overlay(focus=0, **settings):
    app = types.SimpleNamespace(watcher=types.SimpleNamespace(gui_focus=focus))
    over = OV.Overlay(app, None, dict({"overlay_click_through": True,
                                       "overlay_only_over_game": False}, **settings))
    over.follow_screen = lambda: None
    win = Win()
    over.panels = {OV.RADAR: types.SimpleNamespace(window=win, alive=lambda: False)}
    return over, win, app.watcher


over, win, watcher = overlay()
check("nothing open: the boxes are up", over.follow_game() and win.up)
for number, what in ((1, "a side panel"), (2, "the other side panel"), (3, "comms"),
                     (5, "a station menu"), (6, "the galaxy map"), (7, "the system map")):
    watcher.gui_focus = number
    check("%s open: the boxes step aside" % what, not over.follow_game() and not win.up)
watcher.gui_focus = 0
check("closed: they come back", over.follow_game() and win.up)

watcher.gui_focus = 6
check("the hologram on its own steps aside too", over._holo_over_game() is False)
check("and the boxes in a headset", over.headset_boxes() == [])

over, win, watcher = overlay(6, overlay_step_aside=False)
check("switched off: they stay", over.follow_game() and win.up and over._holo_over_game())
over, win, watcher = overlay(6, overlay_click_through=False)
check("unlocked to be arranged: they stay", over.follow_game() and win.up)
for odd in (None, "x"):
    watcher.gui_focus = odd
    check("a reading that is no number hides nothing (%r)" % (odd,), not over.stepping_aside())
over.app = types.SimpleNamespace()
check("no journal reader yet: they stay", over.follow_game())

import tempfile             # noqa: E402
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp()
import edsmt as A           # noqa: E402
check("on as it ships, with a note", A.DEFAULT_SETTINGS["overlay_step_aside"] is True
      and A.SETTING_TIPS.get("overlay_step_aside"))

print("\nFAILURES: %d" % len(FAILURES))
sys.exit(1 if FAILURES else 0)
