"""1.204: a headset that did not start cleanly is not tried at every start.

The headset's own library runs inside EDSMT. Before each start of it a small
file is written in the data folder, and taken away once the start has come
back, whether it worked or not. A file still there at the next start means
the last one never came back: the switch is turned off, saved, and one line
says so. No headset and no headset library is used here.

    python tests/test_1204_vrguard.py
"""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-vrguard-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP
os.environ.setdefault("EDSMT_BACKUP_DIR", os.path.join(TMP, "backups"))
os.environ.setdefault("EDSMT_DOCUMENTS_DIR", os.path.join(TMP, "documents"))

sys.path.insert(0, HERE)
from waitlib import settled   # noqa: E402

import vrscope as VS          # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


class Headset:
    """A headset the check hands in. It notes whether the file was there
    while it was being started."""

    def __init__(self, guard, answer=VS.READY, fault=None):
        self.guard, self.answer, self.fault = guard, answer, fault
        self.seen = []

    def open(self):
        self.seen.append(self.guard.left_over())
        if self.fault:
            raise self.fault
        return self.answer

    def alive(self):
        return True

    def show(self, *args, **kwargs):
        return True

    def hide(self, *args, **kwargs):
        return True

    def close(self):
        return None


print("-- the file itself --")
folder = os.path.join(TMP, "data")
os.makedirs(folder, exist_ok=True)
guard = VS.StartGuard(os.path.join(folder, VS.MARKER))
check("nothing there to begin with", not guard.left_over())
guard.begin()
check("begin writes it", guard.left_over() and os.path.isfile(os.path.join(folder, VS.MARKER)))
guard.done()
check("done takes it away", not guard.left_over() and not os.path.exists(guard.path))
guard.done()
check("done twice is no error", not guard.left_over())
nowhere = VS.StartGuard(os.path.join(TMP, "no", "such", "folder", VS.MARKER))
nowhere.begin()
nowhere.done()
check("a folder that cannot be written is no error", not nowhere.left_over())

print("-- round a start --")
VS.CP.ready = lambda: (True, "")
settings = {"vr_scope": True}
good = Headset(guard)
scope = VS.Scope(settings, headset=good, clock=lambda: 100.0, guard=guard)
state = scope.tick([])
check("the file is there while the headset is started", good.seen == [True], good.seen)
check("and gone once the start has come back", state == VS.READY and not guard.left_over(), state)

bad = Headset(guard, fault=RuntimeError("no"))
scope = VS.Scope({"vr_scope": True}, headset=bad, clock=lambda: 100.0, guard=guard)
state = scope.tick([])
check("a start that fails with an error it can catch: there, then gone",
      bad.seen == [True] and state == VS.FAILED and not guard.left_over(), (bad.seen, state))

told = Headset(guard, answer=VS.NOT_RUNNING)
scope = VS.Scope({"vr_scope": True}, headset=told, clock=lambda: 100.0, guard=guard)
state = scope.tick([])
check("a start that says no: there, then gone",
      told.seen == [True] and state == VS.NOT_RUNNING and not guard.left_over(), (told.seen, state))

off = Headset(guard)
scope = VS.Scope({"vr_scope": False}, headset=off, clock=lambda: 100.0, guard=guard)
scope.tick([])
check("switched off: nothing started and no file", off.seen == [] and not guard.left_over())

plain = Headset(guard)
scope = VS.Scope({"vr_scope": True}, headset=plain, clock=lambda: 100.0)
check("a scope given no guard works as before", scope.tick([]) == VS.READY and plain.seen == [False])

print("-- the start after one that never came back --")
settings = {"vr_scope": True, "vr_distance_m": 1.5}
guard.begin()
words = VS.after_bad_start(settings, guard)
check("the switch is turned off", settings["vr_scope"] is False, settings)
check("nothing else is changed", settings == {"vr_scope": False, "vr_distance_m": 1.5}, settings)
check("it says so, and where to switch it back on",
      words == VS.SWITCHED_OFF and "Settings > Overlay" in words and "switched off" in words, words)
check("the file is taken away", not guard.left_over())
check("so the start after that says nothing and changes nothing",
      VS.after_bad_start(settings, guard) == "" and settings["vr_scope"] is False)
settings = {"vr_scope": True}
check("no file: nothing said", VS.after_bad_start(settings, guard) == "")
check("no file: the switch stays on", settings == {"vr_scope": True}, settings)
settings = {"vr_scope": False}
guard.begin()
check("a file left with the switch already off: taken away, nothing said",
      VS.after_bad_start(settings, guard) == "" and not guard.left_over()
      and settings == {"vr_scope": False})
check("no settings at all is no error", VS.after_bad_start(None, guard) == "")

print("-- nothing here loaded the headset's library --")
check("openvr was never imported", "openvr" not in sys.modules, sorted(m for m in sys.modules if "vr" in m))

print("-- in the app --")
try:
    import tkinter
    tkinter.Tk().destroy()
except Exception as _exc:
    print("  SKIP  needs a display (%s). Run it under xvfb-run." % _exc)
    print("\nFAILURES: %d" % len(fails))
    raise SystemExit(1 if fails else 0)

import overlay as OV    # noqa: E402
OV.foreground_is_game = lambda: None
import edsmt as A       # noqa: E402
A.DATA_DIR = os.path.join(TMP, "appdata-folder")
os.makedirs(A.DATA_DIR, exist_ok=True)
A.SETTINGS_FILE = os.path.join(A.DATA_DIR, "settings.json")
JOURNALS = os.path.join(TMP, "journals")
os.makedirs(JOURNALS, exist_ok=True)
with open(A.SETTINGS_FILE, "w", encoding="utf-8") as _f:
    json.dump({"asked_to_share": True, "welcome_seen_version": A.APP_VERSION,
               "tour_done": True, "journal_dir": JOURNALS, "overlay_enabled": False,
               "vr_scope": True}, _f)
MARK = os.path.join(A.DATA_DIR, VS.MARKER)
with open(MARK, "w", encoding="utf-8") as _f:
    _f.write("left by a start that never came back\n")

app = A.EDSMT()
app.updates.check = lambda *args, **kwargs: None
settled(app, 4)
check("the app made its headset scope with a guard on the data folder",
      getattr(app.vrscope, "guard", None) is not None
      and os.path.normpath(app.vrscope.guard.path) == os.path.normpath(MARK))
check("the left-over file switched the headset off", app.settings.get("vr_scope") is False)
with open(A.SETTINGS_FILE, encoding="utf-8") as _f:
    saved = json.load(_f)
check("and that is saved", saved.get("vr_scope") is False, saved.get("vr_scope"))
check("the file is gone", not os.path.exists(MARK))
check("the scope is off, so nothing is started", app.vr_tick() == VS.OFF)

said = []
real_say = app.say
app.say = lambda text, colour=None: (said.append(text), real_say(text, colour))[1]
app.visits.unseen = lambda *args, **kwargs: []
app.start_checks()
check("the status line says so", said.count(VS.SWITCHED_OFF) == 1, said)
app.start_checks()
check("once, not twice", said.count(VS.SWITCHED_OFF) == 1, said)
check("it is in the tips' own words for the tab", "Overlay" in A.SETTINGS_TABS)
check("still no headset library", "openvr" not in sys.modules)
app.destroy()

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
