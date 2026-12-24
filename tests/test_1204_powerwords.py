"""1.204: Powerplay says "No merits", and no blank lines over its table.

"Selling here: Nothing" read as a fault. The verdict is that selling there
earns no merits, so the table says that. The warning line takes room only
when there is a warning.

    xvfb-run -a -s "-screen 0 1920x1200x24" python3.12 tests/test_1204_powerwords.py
"""
import json
import os
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-powerwords-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["XDG_DATA_HOME"] = os.path.join(TMP, "xdg")
os.environ["HOME"] = TMP

import powerplay as PW   # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from waitlib import settled   # noqa: E402


fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else "   <-- %s" % (extra,)))
    if not cond:
        fails.append(label)


def book_of():
    book = PW.PowerBook()
    book.observe(PW.pledge_note({"event": "Powerplay", "Power": "Li Yong-Rui", "Rank": 3,
                                 "timestamp": "2026-12-01T10:00:00Z"}))
    for name, x, power, state in (("Kaine Hold", 0.0, "Li Yong-Rui", "Fortified"),
                                  ("Far Off", 90.0, "Felicia Winters", "Exploited")):
        book.observe(PW.system_note({"event": "FSDJump", "StarSystem": name, "StarPos": [x, 0.0, 0.0],
                                     "PowerplayState": state, "ControllingPower": power,
                                     "timestamp": "2026-12-01T10:00:00Z"}))
    return book


print("== the words ==")
words = getattr(PW, "goal_words", lambda goal: goal)
check("earns nothing is said as No merits", words(PW.NOTHING) == "No merits", words(PW.NOTHING))
check("the others are as they were",
      [words(g) for g in (PW.EXPAND, PW.REINFORCE, PW.UNDERMINE, PW.UNKNOWN, "-")]
      == [PW.EXPAND, PW.REINFORCE, PW.UNDERMINE, PW.UNKNOWN, "-"])
view = PW.assess(book_of(), None, {}, "Far Off", "Kaine Hold", {}, "Far Off")
check("the headline with an empty hold says it too", view["goal"] == PW.NOTHING
      and "No merits." in view["headline"] and ": Nothing" not in view["headline"], view["headline"])

try:
    import tkinter
    tkinter.Tk().destroy()
    HAVE_DISPLAY = True
except Exception as _exc:
    HAVE_DISPLAY = False
    print("  SKIP  the window needs a display (%s)" % _exc)

if HAVE_DISPLAY:
    import overlay as OV
    OV.foreground_is_game = lambda: None
    import edsmt as A
    A.DATA_DIR = os.path.join(TMP, "data")
    os.makedirs(A.DATA_DIR, exist_ok=True)
    A.SETTINGS_FILE = os.path.join(A.DATA_DIR, "settings.json")
    JOURNALS = os.path.join(TMP, "journals")
    os.makedirs(JOURNALS, exist_ok=True)
    with open(A.SETTINGS_FILE, "w", encoding="utf-8") as handle:
        json.dump({"asked_to_share": True, "tour_done": True, "journal_dir": JOURNALS,
                   "welcome_seen_version": A.APP_VERSION}, handle)
    app = A.EDSMT()
    app.updates.check = lambda *a, **k: None
    app.worker.submit = lambda tag, fn: None
    app.powerbook = book_of()

    def pump(times=4):
        settled(app, times)

    print("== the window ==")
    win = A.PowerplayWindow(app)
    A.set_entry(win.mined_box, "Kaine Hold")
    A.set_entry(win.sell_box, "Kaine Hold")
    win.repaint()
    until = time.time() + 20
    while time.time() < until and (win.searching() or not win.count_grid.rows):
        pump(1)
        time.sleep(0.02)
    cells = {r[0][0]: r[4][0] for r in win.count_grid.rows}
    check("the table says No merits", cells.get("Far Off") == "No merits"
          and cells.get("Kaine Hold") == "Reinforce", cells)
    check("no warning: its line takes no room", not win.warning.cget("text")
          and not win.warning.winfo_manager(), (win.warning.cget("text"), win.warning.winfo_manager()))
    real = app.power_view
    app.power_view = lambda *a: dict(real(*a), risk=[{"text": "10 t Gold was bought."}])
    win.repaint()
    pump()
    order = win.count_page.pack_slaves()
    check("a warning is shown again, over the hold line", win.warning.winfo_manager() == "pack"
          and order.index(win.headline) < order.index(win.warning) < order.index(win.hold_line),
          [str(w) for w in order])
    win.destroy()
    try:
        app.destroy()
    except Exception:
        pass

print()
print("FAILURES:", len(fails))
for f in fails:
    print("  -", f)
sys.exit(1 if fails else 0)
