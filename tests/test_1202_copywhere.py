"""1.202: double-click the system and body line at the top of the window to
copy it.

From play: "i want to double click this and it copy to clipboard". It copies
"System / Body" as the game names them and says "Copied: ..." on the status
line. While streamer mode is hiding the names it copies nothing and says so.
The binding is on that label only, and the clipboard goes through one method
a check can replace.

    xvfb-run -a -s "-screen 0 1920x1200x24" python3.12 tests/test_1202_copywhere.py
"""
import faulthandler
import json
import os
import sys
import tempfile
import time

faulthandler.dump_traceback_later(300, exit=True)
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-copywhere1202-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["XDG_DATA_HOME"] = os.path.join(TMP, "xdg")
os.environ["HOME"] = TMP
os.environ["EDSMT_BACKUP_DIR"] = os.path.join(TMP, "backup")
os.environ["EDSMT_DOCUMENTS_DIR"] = os.path.join(TMP, "documents")

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


try:
    import tkinter
    tkinter.Tk().destroy()
except Exception as exc:   # noqa: BLE001
    print("  SKIP  needs a display (%s). Run it under xvfb-run." % exc)
    sys.exit(0)

import overlay as OV  # noqa: E402
OV.foreground_is_game = lambda: None
import edsmt as A     # noqa: E402

A.DATA_DIR = os.path.join(TMP, "data")
os.makedirs(A.DATA_DIR, exist_ok=True)
A.SETTINGS_FILE = os.path.join(A.DATA_DIR, "settings.json")
JOURNALS = os.path.join(TMP, "journals")
os.makedirs(JOURNALS, exist_ok=True)
with open(A.SETTINGS_FILE, "w", encoding="utf-8") as fh:
    json.dump({"asked_to_share": True, "tour_done": True, "journal_dir": JOURNALS,
               # The app compares this with APP_VERSION. Written as the shown
               # version, the welcome window opened and kept the mouse to
               # itself: on Windows nothing in the main window was clicked.
               "voice_asked": True, "welcome_seen_version": A.APP_VERSION}, fh)

app = A.EDSMT()
app.geometry("1400x900+0+0")
app.updates.check = lambda *args, **kwargs: None


def settle(seconds=0.3):
    end = time.time() + seconds
    while time.time() < end:
        try:
            app.update_idletasks()
            app.update()
        except Exception:      # noqa: BLE001
            pass
        time.sleep(0.01)


def settle_until(cond, seconds=8.0):
    end = time.time() + seconds
    while time.time() < end:
        settle(0.02)
        if cond():
            return True
    return bool(cond())


class Game:
    running = True
    system = "Test Sector AB-C d1"
    body = "Test Sector AB-C d1 2 e"

    @property
    def where(self):
        return "%s / %s" % (self.system, self.body)


copied, said = [], []
CLICK_AT = 100000
try:
    app.put_clipboard = lambda text: copied.append(text) or True
    app.say = lambda text, colour=None: said.append(text)
    app.game = Game()

    print("== the line, double-clicked ==")
    check("no window is holding the mouse to itself", app.grab_current() is None,
          str(app.grab_current()))
    app.t_where.configure(text=app.game.where)
    settle()
    check("the line is on screen", app.t_where.winfo_ismapped())
    inner = app.t_where._label
    # Each made-up click carries its own time, so that what counts as a
    # double-click does not hang on the display's clock: 100 ms apart is one,
    # five seconds later is a click of its own.
    # The app's own tick puts its reading of the game back while the window
    # settles (on Windows it did, before the click): stand the game in again.
    app.game = Game()
    for at in (CLICK_AT, CLICK_AT + 100):
        inner.event_generate("<ButtonPress-1>", x=4, y=4, time=at)
        inner.event_generate("<ButtonRelease-1>", x=4, y=4, time=at + 10)
    check("a double-click copies System / Body", settle_until(lambda: copied),
          (copied, said))
    check("exactly what the line shows", copied == ["Test Sector AB-C d1 / Test Sector AB-C d1 2 e"], copied)
    check("and says Copied: on the status line",
          said and said[-1] == "Copied: Test Sector AB-C d1 / Test Sector AB-C d1 2 e", said)

    print("== a single click does nothing ==")
    del copied[:], said[:]
    settle(0.7)                       # long enough not to count with the clicks before
    app.game = Game()
    del copied[:], said[:]
    inner.event_generate("<Button-1>", x=4, y=4, time=CLICK_AT + 5000)
    inner.event_generate("<ButtonRelease-1>", x=4, y=4, time=CLICK_AT + 5010)
    settle(0.2)
    # Only what a copy would say counts: the app may say something of its own
    # in this moment (in a build on his PC its one-time note about the new
    # keys arrived just here).
    check("one click copies nothing",
          not copied and not [line for line in said if "opied" in line or "copy" in line.lower()],
          (copied, said))

    print("== with only a system ==")
    app.game = Game()
    app.game.body = ""
    check("a system alone copies the system", app.copy_where() == "Test Sector AB-C d1"
          and copied[-1] == "Test Sector AB-C d1", copied)
    app.game.body = "Test Sector AB-C d1 2 e"

    print("== streamer mode hiding the names ==")
    app.game = Game()
    del copied[:], said[:]
    app.streamer_names = lambda now=None: [("Test Sector AB-C d1", "a system 40 Ly from Sol")]
    check("nothing is copied", app.copy_where() is None and not copied, copied)
    check("and it says why", said and "hiding the names" in said[-1] and "nothing was copied" in said[-1], said)
    del copied[:], said[:]
    app.streamer_names = lambda now=None: []
    check("names shown again: copied", app.copy_where() == "Test Sector AB-C d1 / Test Sector AB-C d1 2 e")

    print("== no game ==")
    app.game = Game()
    del copied[:], said[:]
    app.game.running = False
    check("nothing to copy before there is a system", app.copy_where() is None and not copied
          and "Nothing to copy" in said[-1], said)
    app.game.running = True

    print("== the clipboard failing is said ==")
    app.game = Game()
    del copied[:], said[:]

    def broken(text):
        raise OSError("clipboard busy")
    app.put_clipboard = broken
    check("an error is said, nothing raises", app.copy_where() is None and "Could not reach the clipboard" in said[-1], said)

    print("== the binding is on that widget only ==")
    src = open(os.path.join(REPO, "edsmt.py"), encoding="utf-8").read()
    check("bound on the label, not bind_all",
          'self.t_where.bind("<Double-Button-1>", self.copy_where)' in src
          and "bind_all" not in src.replace("bind_all is forbidden", ""))
    check("the real clipboard goes through put_on_clipboard",
          "return put_on_clipboard(self, text)" in src)
    check("run_all.py lists this check", "test_1202_copywhere.py" in open(
        os.path.join(HERE, "run_all.py"), encoding="utf-8").read())
finally:
    try:
        app.destroy()
    except Exception:      # noqa: BLE001
        pass

print("FAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
