"""1.204 (row 620): rigs left to place - a count EDSMT keeps itself.

The game does not report how many rigs a commander carries, and writes
nothing when one is put down or collected. EDSMT counts from its own rig
keys and the journal's synthesis, the commander sets the number by hand, and
one quiet line says when it may be wrong. Also the first-run note on the
hangar, shown once.

    xvfb-run -a -s "-screen 0 1920x1200x24" python3.12 tests/test_1204_rigsleft.py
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
TMP = tempfile.mkdtemp(prefix="edsmt-rigsleft-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["XDG_DATA_HOME"] = os.path.join(TMP, "xdg")
os.environ["HOME"] = TMP

import rigcount as RGC      # noqa: E402
import journal as JN        # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else "   <-- %s" % (extra,)))
    if not cond:
        fails.append(label)


T0, T1, T2, T3, T4 = ("2026-12-23T10:0%d:00Z" % n for n in range(5))

print("== a new install: nothing until a number is known ==")
book = RGC.RigCount()
check("no number, no line", book.line() == "" and book.left is None)
book.put_down("a")
book.taken_up()
check("rigs down and up: still nothing", book.line() == "" and book.left is None)
check("a synthesis: still nothing, and no reminder",
      book.synthesised(T0) is False and book.line() == "" and book.take_reminder() is None)

print("== the commander's number ==")
check("set by hand", book.set_by_hand(6, T1) and book.left == 6)
check("the line says whose count it is",
      book.line() == "Rigs left to place: 6 (EDSMT's count).", book.line())
check("words are not a number", RGC.parse("six") is None and RGC.parse("") is None)
check("nor is a negative or a slip of the hand", RGC.parse("-1") is None and RGC.parse("60000") is None)
check("spaces round it are fine", RGC.parse(" 12 ") == 12)
check("a bad number changes nothing", book.set_by_hand("x", T1) is False and book.left == 6)

print("== put down subtracts, taken up adds back ==")
book.put_down("b")
book.put_down("c")
check("two down: four left", book.left == 4 and book.down == 2, (book.left, book.down))
book.taken_up()
check("one up: five", book.left == 5 and book.down == 1)
book.taken_up(1)
check("both up: six again", book.left == 6 and book.down == 0)
check("nothing in doubt", book.doubt is None and "set" not in book.line())

print("== never below zero ==")
book.set_by_hand(1, T1)
book.put_down("d")
check("the last one down: none left", book.left == 0)
book.put_down("e")
check("another down: still none, never fewer", book.left == 0)
check("and that is said: the count was wrong",
      book.take_reminder() == RGC.WORDS[RGC.SHORT] and RGC.WORDS[RGC.SHORT] in book.line(), book.line())
check("said once", book.take_reminder() is None)
book.put_down("e")
check("the same event again raises nothing new", book.take_reminder() is None)
check("set by hand answers it", book.set_by_hand(0, T1) and book.doubt is None
      and book.line() == "Rigs left to place: 0 (EDSMT's count).", book.line())
book.set_by_hand(0, T1)
book.taken_up(5)
check("taken up from none: five", book.left == 5)

print("== synthesis: asked once, then learnt from the correction ==")
book = RGC.RigCount()
book.set_by_hand(2, T0)
check("one from before the count was set is not counted", book.synthesised(T0) is False and book.left == 2)
check("a new one is seen", book.synthesised(T1) is True)
check("how many it makes is not guessed: the count stays", book.left == 2 and book.per_synth is None)
check("and the line asks, quietly", book.take_reminder() == RGC.WORDS[RGC.SYNTH]
      and book.line().endswith(RGC.WORDS[RGC.SYNTH]), book.line())
check("once", book.take_reminder() is None)
check("the same journal line read again: nothing", book.synthesised(T1) is False
      and book.pending == 1 and book.take_reminder() is None)
book.put_down("f")
check("rigs go down meanwhile", book.left == 1)
book.set_by_hand(5, T2)
check("the correction teaches what one synthesis makes", book.per_synth == 4, book.per_synth)
check("and clears the reminder", book.doubt is None and book.line() == "Rigs left to place: 5 (EDSMT's count).")
check("the next synthesis adds by itself", book.synthesised(T3) and book.left == 9, book.left)
check("with no reminder", book.take_reminder() is None and book.doubt is None)
book.set_by_hand(11, T4)
check("a later correction teaches it again", book.per_synth == 6, book.per_synth)
other = RGC.RigCount({"left": 3})
other.synthesised(T1)
other.unmarked(2, "g")
other.set_by_hand(9, T2)
check("nothing is learnt when something else was in doubt too", other.per_synth is None, other.per_synth)
other.synthesised(T3)
other.set_by_hand(8, T4)
check("nor from a correction that goes down", other.per_synth is None, other.per_synth)

print("== rigs off the list without being marked up ==")
book = RGC.RigCount({"left": 4})
book.put_down("h")
book.put_down("i")
check("two down", book.left == 2 and book.down == 2)
check("the list shows none: they went unmarked", book.seen_down(0, "j") is True and book.down == 0)
check("the count stays - whether you have them is not known", book.left == 2)
check("and says so once", book.take_reminder() == RGC.WORDS[RGC.GONE] and book.take_reminder() is None)
check("looked at again: nothing new", book.seen_down(0, "k") is False and book.take_reminder() is None)
check("the line carries it until the count is set", RGC.WORDS[RGC.GONE] in book.line())
book.set_by_hand(4, T1)
check("then it is plain again", book.line() == "Rigs left to place: 4 (EDSMT's count).")
check("the same event is never raised twice", book.unmarked(1, "j") is False and book.doubt is None)
check("a new one is", book.unmarked(1, "l") is True and book.doubt == RGC.GONE)
quiet = RGC.RigCount()
quiet.put_down("m")
check("with no number known nothing is raised", quiet.seen_down(0, "n") is False and quiet.line() == "")
check("rigs already down when the count starts are taken as they are",
      RGC.RigCount({"left": 3}).seen_down(2, "o") is False)

print("== remembered across restarts ==")
PATH = os.path.join(TMP, "data", RGC.FILE_NAME)
check("no file: a new count", RGC.load(PATH).left is None)
book = RGC.RigCount()
book.set_by_hand(7, T0)
book.put_down("p")
book.synthesised(T1)
check("saved", RGC.save(book, PATH) and os.path.exists(PATH))
back = RGC.load(PATH)
check("the number, the rigs down and the doubt come back",
      (back.left, back.down, back.doubt, back.pending) == (6, 1, RGC.SYNTH, 1), back.state())
check("the reminder is not raised again by the restart", back.take_reminder() is None)
check("nor by the journal read back", back.synthesised(T1) is False and back.pending == 1)
back.set_by_hand(10, T2)
RGC.save(back, PATH)
again = RGC.load(PATH)
check("what was learnt is kept too", again.per_synth == 4 and again.left == 10, again.state())
with open(PATH, "w", encoding="utf-8") as handle:
    handle.write("{not json")
check("a file that cannot be read: a new count, no error", RGC.load(PATH).left is None)
check("a count gone wrong on disk is tidied", RGC.RigCount({"left": -4, "down": "x"}).left == 0)

print("== the journal ==")
check("a synthesis of rigs", RGC.is_rig_synthesis({"event": "Synthesis", "Name": "Mining Rig Basic"}))
check("of any grade", RGC.is_rig_synthesis({"event": "Synthesis", "Name": "Mining Rig Premium"}))
check("not another synthesis", not RGC.is_rig_synthesis({"event": "Synthesis", "Name": "Repair Basic"}))
check("not another event", not RGC.is_rig_synthesis({"event": "Cargo", "Name": "Mining Rig Basic"}))
GAME = os.path.join(TMP, "game")
os.makedirs(GAME)
JOURNAL = os.path.join(GAME, "Journal.2026-12-23T100000.01.log")


def line(event, stamp):
    return json.dumps(dict(event, timestamp=stamp)) + "\n"


with open(JOURNAL, "w", encoding="utf-8") as handle:
    handle.write(line({"event": "Fileheader", "part": 1, "gameversion": "4.4.1.1"}, T0)
                 + line({"event": "LoadGame", "Commander": "Tester", "FID": "F1"}, T0)
                 + line({"event": "Synthesis", "Name": "Repair Basic",
                         "Materials": [{"Name": "iron", "Count": 1}]}, T1)
                 + line({"event": "Synthesis", "Name": "Mining Rig Basic",
                         "Materials": [{"Name": "iron", "Count": 2}]}, T2))
reader = JN.JournalWatcher(GAME)
reader.poll()
check("the watcher hands over the rig synthesis, by its time", reader.take_rig_synth() == [T2])
check("once", reader.take_rig_synth() == [])
check("matched on the game's symbol, never the translated text",
      RGC.is_rig_synthesis({"event": "Synthesis", "Name": "Mining Rig Basic", "Name_Localised": "Foreuse"})
      and not RGC.is_rig_synthesis({"event": "Synthesis", "Name": "Repair Basic", "Name_Localised": "Mining Rig"}))

print("== the app ==")
try:
    import tkinter
    tkinter.Tk().destroy()
except Exception as _exc:
    print("  SKIP  needs a display (%s). Run it under xvfb-run." % _exc)
    print("\nFAILURES: %d" % len(fails))
    sys.exit(1 if fails else 0)

import overlay as OV    # noqa: E402
OV.foreground_is_game = lambda: None
import edsmt as A       # noqa: E402
from waitlib import wait_until      # noqa: E402

A.DATA_DIR = os.path.join(TMP, "appdata-dir")
os.makedirs(A.DATA_DIR, exist_ok=True)
A.SETTINGS_FILE = os.path.join(A.DATA_DIR, "settings.json")
JOURNALS = os.path.join(TMP, "journals")
os.makedirs(JOURNALS, exist_ok=True)
with open(A.SETTINGS_FILE, "w", encoding="utf-8") as _f:
    json.dump({"asked_to_share": True, "welcome_seen_version": A.APP_VERSION,
               "tour_done": True, "journal_dir": JOURNALS, "overlay_enabled": False}, _f)
source = open(os.path.join(REPO, "edsmt.py"), encoding="utf-8").read()
app = A.EDSMT()
app.geometry("1600x1000+0+0")
app.updates.check = lambda *args, **kwargs: None


def step():
    app.update_idletasks()
    app.update()


def shown():
    return app.rigs_left_note.cget("text")


check("the line sits with the rigs still down",
      wait_until(lambda: app.rigs_left_note.winfo_ismapped() and app.rigs_note.winfo_ismapped(), step)
      and app.rigs_left_note.master.master is app.rigs_note.master)
check("a new install shows nothing", shown() == "" and app.rig_count.left is None)
check("with a box and a button to set it, in the window itself",
      app.rigs_left_entry.winfo_ismapped() and app.rigs_left_entry.winfo_toplevel() is app)
said = []
app.say = lambda text, colour=None: said.append(text)
app.rigs_left_entry.insert(0, "lots")
app.set_rigs_left()
check("not a number: asked again, nothing set", shown() == "" and "as a number" in said[-1], said)
app.rigs_left_entry.delete(0, "end")
app.rigs_left_entry.insert(0, "6")
app.rigs_left_entry._entry.focus_force()
wait_until(lambda: app.focus_get() is app.rigs_left_entry._entry, step, what="the keyboard in the box")
app.rigs_left_entry._entry.event_generate("<Return>")
check("typed and Enter pressed: the count is shown",
      wait_until(lambda: shown() == "Rigs left to place: 6 (EDSMT's count).", step), shown())
check("the box is emptied and the status line says whose count it is",
      app.rigs_left_entry.get() == "" and "EDSMT's own count" in said[-1], said)
A.rigs_left_note(app, "down")
check("a rig marked down: five", shown() == "Rigs left to place: 5 (EDSMT's count).", shown())
A.rigs_left_note(app, "up")
check("marked up: six", shown() == "Rigs left to place: 6 (EDSMT's count).", shown())
app.watcher.rig_synth.append("2099-01-01T00:00:00Z")
app.follow_cues()
check("rigs synthesised: the line asks for the count, in amber",
      shown().endswith(RGC.WORDS[RGC.SYNTH]) and app.rigs_left_note.cget("text_color") == A.AMBER, shown())
windows = [w for w in app.winfo_children() if isinstance(w, tkinter.Toplevel) and w.winfo_viewable()]
before = len(windows)
app.watcher.rig_synth.append("2099-01-01T00:00:00Z")
app.follow_cues()
check("the same synthesis again changes nothing", app.rig_count.pending == 1)
check("no window opens for it", len([w for w in app.winfo_children() if isinstance(w, tkinter.Toplevel)
                                      and w.winfo_viewable()]) == before)
check("nothing is spoken for it", "speak" not in source.split("def rigs_left_note")[1].split("\ndef rigs_left_show")[0])
app.rigs_left_entry.insert(0, "10")
app.set_rigs_left()
check("set by hand: plain again", shown() == "Rigs left to place: 10 (EDSMT's count)."
      and app.rigs_left_note.cget("text_color") == A.DIM, shown())
check("and kept on disk", RGC.load(A.rigs_left_path()).left == 10)
app.rigs_at = {"system": "Ega", "body": "Ega 1", "rigs": [
    {"n": 1, "lat": 0.0, "lon": 0.0, "at": time.time(), "srv": 5},
    {"n": 2, "lat": 0.0, "lon": 0.1, "at": time.time(), "srv": 5}]}
app.refresh_rigs_note()
check("rigs already on the list are taken as they are", app.rig_count.down == 2 and app.rig_count.doubt is None)
app.rigs_at = None
app.refresh_rigs_note()
check("rigs dropped from the list unmarked: the line says to check",
      shown().endswith(RGC.WORDS[RGC.GONE]) and app.rig_count.left == 10, shown())

for words in ('rigs_left_note(self, "down")', 'rigs_left_note(self, "up")', 'rigs_left_note(self, "up", len(mine))',
              'rigs_left_note(self, "unmarked", len(gone))', 'rigs_left_note(self, "synth", stamp)',
              'self._rigs_unmarked = True'):
    check("wired: %s" % words, words in source)
check("a rig moved is neither down nor up", "if moved_from is None:\n            rigs_left_note(self, \"down\")" in source)

print("== the hangar, once ==")
def hangar_notes(window):
    return [w for w in window.rail_notes.winfo_children()
            if isinstance(w, A.ctk.CTkLabel) and w.cget("text") == RGC.HANGAR_NOTE]


check("the first run shows the note", len(hangar_notes(app)) == 1 and hangar_notes(app)[0].winfo_ismapped())
check("and it is marked as shown", wait_until(lambda: app.settings.get("hangar_note_shown") is True, step))
with open(A.SETTINGS_FILE, encoding="utf-8") as handle:
    check("on disk", json.load(handle).get("hangar_note_shown") is True)
app.destroy()
app = A.EDSMT()
app.updates.check = lambda *args, **kwargs: None
step()
check("the next start does not show it", hangar_notes(app) == [])
check("and the count is still there", app.rigs_left_note.cget("text").startswith("Rigs left to place: 10"))
app.destroy()

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
