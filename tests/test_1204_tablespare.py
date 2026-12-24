"""1.204 (row 521): a cut-off column takes the room the table has to spare.

A table kept its columns narrow even on a wide window, so "What is there",
"Best bets" and "Known sites" were cut off beside an empty stretch.

    python tests/test_1204_tablespare.py
"""
import json
import os
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-tablespare-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

import tableview as TV  # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else "   <-- %r" % (extra,)))
    if not cond:
        fails.append(label)


print("\n-- sharing the spare room --")
check("no room to spare: nothing changes",
      TV.share_spare([100, 200, 100], [100, 500, 100], 400) == [100, 200, 100])
check("less room than the columns take: nothing changes",
      TV.share_spare([100, 200, 100], [100, 500, 100], 300) == [100, 200, 100])
check("a cut-off column grows to what it wants when the room is there",
      TV.share_spare([100, 200, 100], [100, 500, 100], 900) == [100, 500, 100])
check("and only as far as the room goes",
      TV.share_spare([100, 200, 100], [100, 500, 100], 550) == [100, 350, 100])
check("two cut-off columns: the left one is served first",
      TV.share_spare([100, 200, 200], [100, 300, 400], 650) == [100, 300, 250])
check("a column that already shows everything is left alone",
      TV.share_spare([100, 200], [80, 150], 900) == [100, 200])
check("the answer never takes more than the room",
      sum(TV.share_spare([50, 50, 50], [900, 900, 900], 700)) == 700)
check("odd input is survived",
      TV.share_spare([100, 200], [None], "x") == [100, 200] and TV.share_spare([], [], 500) == [])

print("\n-- in the table itself --")
try:
    import tkinter
    tkinter.Tk().destroy()
    DISPLAY = True
except Exception as error:     # noqa: BLE001 - no display, no window to try
    DISPLAY = False
    print("  no display (%s): the window half is skipped" % error)

if DISPLAY:
    import edsmt as A  # noqa: E402

    A.DATA_DIR = os.path.join(TMP, "data")
    os.makedirs(A.DATA_DIR, exist_ok=True)
    A.SETTINGS_FILE = os.path.join(A.DATA_DIR, "settings.json")
    with open(A.SETTINGS_FILE, "w", encoding="utf-8") as handle:
        json.dump({"asked_to_share": True, "tour_done": True, "guide_done": True,
                   "show_tips": False, "overlay_enabled": False,
                   "welcome_seen_version": A.APP_VERSION}, handle)
    app = A.EDSMT()
    app.updates.check = lambda *args, **kwargs: None

    def wait_for(cond, seconds=5.0):
        until = time.time() + seconds
        while time.time() < until:
            app.update_idletasks()
            app.update()
            if cond():
                return True
            time.sleep(0.02)
        return bool(cond())

    shell = A.ctk.CTkToplevel(app)
    shell.geometry("1300x400+0+0")
    table = A.NativeTable(shell)
    table.pack(fill="both", expand=True)
    LONG = "Iridium 71%, Rhodplumsite 41%, Sapphire 34%, Ruby 22%, Monazite 9%"
    ROWS = [{"body": "A %d" % n} for n in range(1, 5)]
    HEADERS = ["Body", "Best bets", "Ls"]

    def cells(row):
        return [(row["body"], None), (LONG, None), ("641", None)]

    wait_for(lambda: table.tree.winfo_width() > 1000)
    table.show(HEADERS, ROWS, cells)
    font = A.tkfont.Font(font=A.F_SMALL)
    need = font.measure(LONG) + 12
    check("the words are wider than a column is normally allowed",
          need > A.CELL_WRAP, (need, A.CELL_WRAP))
    ok = wait_for(lambda: int(table.tree.column("c1", "width")) >= need)
    check("on a wide table the long column is shown whole", ok,
          (int(table.tree.column("c1", "width")), need))
    check("and the table is still no wider than its window",
          table.content_width() <= table.view_width() + 2,
          (table.content_width(), table.view_width()))
    shell.geometry("300x400+0+0")
    ok = wait_for(lambda: table.tree.winfo_width() < 320
                  and int(table.tree.column("c1", "width")) <= A.CELL_WRAP + 12)
    check("on a narrow table it goes back to its usual width", ok,
          (table.tree.winfo_width(), int(table.tree.column("c1", "width"))))
    table.tree.column("c0", width=200)
    shell.geometry("1300x400+0+0")
    wait_for(lambda: table.tree.winfo_width() > 1000)
    wait_for(lambda: False, 0.4)
    check("a column the commander dragged is left as dragged",
          int(table.tree.column("c0", "width")) == 200, int(table.tree.column("c0", "width")))
    app.destroy()

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
