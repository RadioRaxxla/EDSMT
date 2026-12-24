"""1.204: Where to land says Known sites and Yours on the picked row's line.

The two columns sit at the right-hand end of a wide table and are off the
edge of a smaller window. The line under the table now carries them for
whichever body is picked.

    xvfb-run -a -s "-screen 0 1920x1200x24" python3.12 tests/test_1204_landline.py
"""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-landline-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["XDG_DATA_HOME"] = os.path.join(TMP, "xdg")
os.environ["HOME"] = TMP

import tableview as TV   # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from waitlib import settled   # noqa: E402


fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else "   <-- %s" % (extra,)))
    if not cond:
        fails.append(label)


check("a long line is cut with dots, a short one is not",
      getattr(TV, "cut_to", None) is not None and TV.cut_to("abcdefgh", 6, len) == "abc..."
      and TV.cut_to("abc", 6, len) == "abc")
two = getattr(TV, "cut_parts", None)
check("two parts too long for the line are both still there",
      two is not None and two(["Known: aaaaaaaaaaaa", "Yours: b"], 20, len, " ") == "Known: a... Yours: b")
print("== the line ==")
build = getattr(TV, "picked_line", None)
check("there is a line to build", build is not None)
if build:
    line = build(("Body", "Known sites", "Yours"), ("A 3", "1 intact\nIridium", "-"),
                 ("Known sites", "Yours"))
    check("both, each named, a cell's two lines side by side",
          "Known sites: 1 intact" in line and "Iridium" in line and "\n" not in line
          and line.endswith("Yours: -"), line)
    check("a column the table has not got is left out", build(("Body",), ("A 3",), ("Yours",)) == "")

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
    import survey as SV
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
    rows = SV.rank_bodies("Ega", [{"body": "Ega 1", "landable": True, "planet_class": SV.ROCKY},
                                  {"body": "Ega 2", "landable": True, "planet_class": SV.ROCKY}],
                          sites=[{"system": "Ega", "planet": "Ega 1", "spot": "3", "rigs": 8,
                                  "types": ["Tritium"], "worked_out": False}])
    app.land_rows = lambda system, landable_only=True: list(rows)

    def pump(times=4):
        settled(app, times)

    def lines(table):
        return [w for w in table.bar.winfo_children() if "Known sites:" in str(w.cget("text"))]

    def said(table):
        return [w.cget("text") for w in lines(table)]

    print("== Where to land ==")
    win = A.LandWindow(app)
    pump()
    table = win.table
    first = said(table)
    check("the picked body's line has them",
          len(first) == 1 and "1 intact" in first[0] and "Yours:" in first[0], first)
    if first:
        other = 1 - table._focus
        table._focus, table._picked = other, {other}
        table._paint_bar()
        second = said(table)
        check("and it follows the pick", len(second) == 1 and second != first, (first, second))
        table._focus, table._picked = 1 - other, {1 - other}
        table._paint_bar()
        smallest = "%dx%d" % (A.RAIL_WIDTH + A.SCROLLBAR_W + 420, 560)
        for size in ("1600x900", smallest):     # the second is the app's smallest
            app.geometry(size + "+0+0")
            pump(12)
            table._note_of, note_of = None, table._note_of
            table._paint_bar()
            pump(4)
            bare = (table.bar.winfo_height(), table.tree.winfo_height(), table._visible)
            table._note_of = note_of
            table._paint_bar()
            pump(8)
            with_line = (table.bar.winfo_height(), table.tree.winfo_height(), table._visible)
            label = lines(table)[0]
            check("%s: the table keeps its height" % size, with_line == bare, (bare, with_line))
            check("%s: the line is inside the table, on the buttons' line" % size,
                  label.winfo_x() > 0 and label.winfo_x() + label.winfo_width() <= table.bar.winfo_width()
                  and label.winfo_height() <= table.bar.winfo_height(),
                  (label.winfo_x(), label.winfo_width(), table.bar.winfo_width()))
            check("%s: the whole of it is in the tip" % size,
                  "Iridium" not in label._edsmt_tip and "Tritium" in label._edsmt_tip
                  and "Yours:" in label._edsmt_tip, label._edsmt_tip)
        table.show_empty("nothing")
        check("an empty table has no line", not said(table), said(table))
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
