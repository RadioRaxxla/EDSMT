"""1.202: the Visited, not updated list stops coming up at every start.

A tester's report: the window "comes up each time I load EDSMT", he could not
find where "Still there?" is answered while playing, and after weeks away he
would not remember what he had been doing.

The rule: EDSMT never asks at a start about something already answered by
what the commander did there, the question and the list say where the answer
is given, and a list that has been shown and closed is not put up again for
the same deposits.

  - Closing the list is an answer of its own: what it listed stays on the
    list (Help has it) and is not brought up at a start again. A new deposit
    on the list brings it up, showing them all.
  - An unanswered visit leaves the list after KEEP_DAYS: by then it is a
    matter for Due a check, not a question at start-up.
  - A rig put down on a deposit, like a tonne mined from it, is an answer.
  - The question says which key answers it, and the list says the same.

    xvfb-run -a -s "-screen 0 1920x1200x24" python3.12 tests/test_1202_visitlist.py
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
TMP = tempfile.mkdtemp(prefix="edsmt-visitlist1202-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["XDG_DATA_HOME"] = os.path.join(TMP, "xdg")
os.environ["HOME"] = TMP

import recheck as RC      # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from waitlib import settled   # noqa: E402


fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


DAY = 86400.0
T0 = 1796000000.0          # a fixed moment: nothing here reads the clock


def rows(*ids):
    return [{"id": i, "commodity": "Iridium"} for i in ids]


print("== the list, by itself ==")
book = {}
visits = RC.Visits(book)
visits.add("d1", T0)
visits.add("d2", T0 + 60)
check("a visit is kept for a fortnight", getattr(RC, "KEEP_DAYS", None) == 14, getattr(RC, "KEEP_DAYS", None))
check("both are waiting on the day", [r["id"] for r in visits.pending(rows("d1", "d2"), T0 + 3600)] == ["d1", "d2"])
check("and both are new to the start-up list", hasattr(visits, "unseen")
      and [r["id"] for r in visits.unseen(rows("d1", "d2"), T0 + 3600)] == ["d1", "d2"])
if hasattr(visits, "mark_shown"):
    visits.mark_shown(["d1", "d2"])
check("shown and closed: nothing new for the next start",
      hasattr(visits, "unseen") and visits.unseen(rows("d1", "d2"), T0 + 2 * DAY) == [],
      hasattr(visits, "unseen") and visits.unseen(rows("d1", "d2"), T0 + 2 * DAY))
check("but they are still on the list, for Help", [r["id"] for r in visits.pending(rows("d1", "d2"), T0 + 2 * DAY)] == ["d1", "d2"])
visits.add("d3", T0 + 2 * DAY)
check("a new one is new, and only that one", hasattr(visits, "unseen")
      and [r["id"] for r in visits.unseen(rows("d1", "d2", "d3"), T0 + 2 * DAY + 60)] == ["d3"])
check("the shown mark is kept with the settings, so a restart keeps it",
      json.loads(json.dumps(book)) == book and hasattr(RC.Visits(book), "unseen")
      and [r["id"] for r in RC.Visits(book).unseen(rows("d1", "d2", "d3"), T0 + 2 * DAY + 60)] == ["d3"], book)
visits.clear("d1")
visits.add("d1", T0 + 3 * DAY)
check("answered and visited again later: new again", hasattr(visits, "unseen")
      and "d1" in [r["id"] for r in visits.unseen(rows("d1", "d2", "d3"), T0 + 3 * DAY + 60)])
late = T0 + 14 * DAY + 120
check("a fortnight on, the first two have left the list by themselves",
      [r["id"] for r in visits.pending(rows("d1", "d2", "d3"), late)] == ["d3", "d1"],
      [r["id"] for r in visits.pending(rows("d1", "d2", "d3"), late)])
check("and are gone from the settings, not only hidden", "d2" not in visits.ids(), visits.ids())
check("with no time given nothing is aged (an older caller)", RC.Visits({RC.KEY: {"x": "2026-01-01T00:00:00Z"}}).pending(rows("x")) == rows("x"))

print("== the words ==")
asked = RC.ask_words("Ctrl+Alt+7") if hasattr(RC, "ask_words") else ""
check("the question's line names the key that answers it", "Ctrl+Alt+7" in asked and "Still there?" in asked, asked)
check("and says that mining from it or a rig on it answers too", "rig" in asked.lower() and "min" in asked.lower(), asked)
check("it never tells anyone to board", "board" not in asked.lower(), asked)
note = RC.list_note("Ctrl+Alt+7") if hasattr(RC, "list_note") else ""
check("the list says where the answer is given while playing", "Ctrl+Alt+7" in note and "UPDATE" in note, note)
check("that closing it is allowed, and where it is afterwards", "Help" in note and "Close" in note, note)
check("and how long a deposit stays on it", "14 days" in note, note)

print("== the app ==")
HAVE_DISPLAY = True
try:
    import tkinter
    _probe = tkinter.Tk()
    _probe.destroy()
except Exception as _exc:    # noqa: BLE001
    HAVE_DISPLAY = False
    print("  SKIP  the window checks - no display (%s)." % _exc)

if HAVE_DISPLAY:
    import overlay as OV    # noqa: E402
    OV.foreground_is_game = lambda: None
    import edsmt as A       # noqa: E402
    A.DATA_DIR = os.path.join(TMP, "data")
    os.makedirs(A.DATA_DIR, exist_ok=True)
    A.SETTINGS_FILE = os.path.join(A.DATA_DIR, "settings.json")
    JOURNALS = os.path.join(TMP, "journals")
    os.makedirs(JOURNALS, exist_ok=True)
    with open(A.SETTINGS_FILE, "w", encoding="utf-8") as _f:
        json.dump({"asked_to_share": True, "welcome_seen_version": A.APP_VERSION, "journal_dir": JOURNALS,
                   "tour_done": True}, _f)
    app = A.EDSMT()
    app.updates.check = lambda *args, **kwargs: None

    class Quiet:
        ready = can_read = True

        def __getattr__(self, name):
            return lambda *args, **kwargs: True

    app.community = Quiet()

    def pump(times=3):
        settled(app, times)

    def settle_until(cond, seconds=15.0):
        end = time.time() + seconds
        while time.time() < end:
            if cond():
                return True
            pump(1)
            time.sleep(0.02)
        return bool(cond())

    def gone(window):
        return settle_until(lambda: not window.winfo_exists())

    pump()
    app.store.deposits[:] = []
    a = app.store.add_deposit(system="Ega", body="Ega 1", location="1", commodity="Iron", rigs="3",
                              density="Low", amount="High", lat="10.0", lon="20.0")
    b = app.store.add_deposit(system="Ega", body="Ega 1", location="1", commodity="Tin", rigs="3",
                              density="Low", amount="High", lat="10.0", lon="20.02")
    app.settings[RC.KEY] = {}
    app.settings.pop(getattr(RC, "SHOWN_KEY", "visited_shown"), None)
    app.settings["ask_still_there"] = True     # 1.204: the question is asked only when switched on
    check("nothing waiting: a start opens nothing", app.start_checks() is None)
    app.visits.add(a["id"], time.time())
    lines = []
    real_say = app.say
    app.say = lambda text, colour=None: lines.append(text)
    started = app.start_checks()
    app.say = real_say
    check("one waiting: the start puts NO window up (1.204), it says one line in the app",
          started is None and any("Help > Visited" in t for t in lines), (started, lines))
    window = app.show_visited_list()
    settle_until(lambda: window is not None and window.winfo_exists())
    check("Help puts the list up", window is not None and window.winfo_exists())
    shown_note = str(window.note.cget("text")) if window is not None else ""
    check("its note is the one that says where the answer is given", shown_note == RC.list_note(app.key("update", "UPDATE"))
          if hasattr(RC, "list_note") else False, shown_note[:80])
    if window is not None:
        window.close() if hasattr(window, "close") else window.destroy()
        gone(window)
    check("closed without an answer: it is still on the list", app.visits.ids() == [a["id"]], app.visits.ids())
    check("and the next start leaves the commander alone", app.start_checks() is None)
    asked_for = app.show_visited_list()
    settle_until(lambda: asked_for is not None and asked_for.winfo_exists())
    check("Help still opens it", asked_for is not None and asked_for.winfo_exists())
    labels = [app.help_menu.entrycget(i, "label") for i in range(app.help_menu.index("end") + 1)]
    check("Help has the list by name", any("Visited, not updated" in str(label) for label in labels), labels)
    if asked_for is not None:
        asked_for.close() if hasattr(asked_for, "close") else asked_for.destroy()
        gone(asked_for)
    app.visits.add(b["id"], time.time())
    check("a new deposit on the list: still no window at the next start (1.204)", app.start_checks() is None)
    again = app.show_visited_list()
    settle_until(lambda: again is not None and again.winfo_exists())
    check("the list from Help has both on it",
          again is not None and again.winfo_exists() and len(again.row_texts()) == 2,
          again is not None and again.row_texts())
    if again is not None:
        again.answer(a["id"], "skip")
        again.answer(b["id"], "skip")
        gone(again)
    check("answered, the list is empty and so is the shown mark",
          app.visits.ids() == [] and not app.settings.get(getattr(RC, "SHOWN_KEY", "visited_shown")),
          (app.visits.ids(), app.settings.get(getattr(RC, "SHOWN_KEY", "visited_shown"))))

    print("== a rig on it is an answer ==")
    app.visits.add(a["id"], time.time())
    real_in_use = app.deposit_in_use
    app.deposit_in_use = lambda row: str(row.get("id")) == str(a["id"])
    try:
        app.answer_by_use() if hasattr(app, "answer_by_use") else None
    finally:
        app.deposit_in_use = real_in_use
    check("a deposit with a rig on it, or mined from, leaves the list by itself",
          hasattr(app, "answer_by_use") and app.visits.ids() == [], app.visits.ids())
    source = open(os.path.join(REPO, "edsmt.py"), encoding="utf-8").read()
    start = source.index("\n    def drop_rigs(")
    drop = source[start:source.index("\n    def ", start + 10)]
    check("putting a rig down runs that check", "answer_by_use()" in drop)
    app.visits.add(a["id"], time.time() - 20 * DAY)     # the app reads the real clock here
    check("a visit of twenty days ago is not put up at a start, and has left the list",
          app.start_checks() is None and app.visits.ids() == [],
          app.visits.ids())
    said = []
    app.say = lambda text, colour=None: said.append(text)
    app.speak = lambda *args, **kwargs: True
    app.flash = lambda *args, **kwargs: None
    app.deposit_in_use = lambda row: False
    fresh = dict(a, checked_at="", mined_at="", recorded="2026-01-01")
    app.ask_still_there(fresh)
    app.deposit_in_use = real_in_use
    check("asked on a deposit, the status line names the key", any(app.key("update", "UPDATE") in t for t in said)
          and any("Still there?" in t for t in said), said)
    try:
        app.destroy()
    except Exception:    # noqa: BLE001
        pass

print("\n%d failure(s)" % len(fails) if fails else "\nFAILURES: 0")
sys.exit(1 if fails else 0)
