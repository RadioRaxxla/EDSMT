"""1.202: Find > Deposits says how much is left, and whether it is worked out.

From play, 26 November: "the finds don't show if they are depleted or not."
The table had Density but no Amount, and a worked-out deposit looked like any
other. An Amount column (High, Medium, Low, Depleted) now follows Rigs, in the
table, Copy all and Export CSV alike; a worked-out row reads Depleted in red,
as on the map and in My sites. Hide worked-out still hides them.

    xvfb-run -a -s "-screen 0 1920x1200x24" python3.12 tests/test_1202_findamount.py
"""
import csv
import faulthandler
import io
import os
import sys
import tempfile

faulthandler.dump_traceback_later(300, exit=True)
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-findamount1203-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["XDG_DATA_HOME"] = os.path.join(TMP, "xdg")
os.environ["HOME"] = TMP

import edsmt as A           # noqa: E402
import finder as FD         # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


def deposit(spot, amount, worked_out=False, rigs="4"):
    return {"system": "Raxxla Test", "planet": "A 1", "spot": spot, "type": "Iridium",
            "rigs": rigs, "amount": amount, "density": "High", "worked_out": worked_out,
            "lat": 1.5, "lon": 2.5, "uploader": "Raxxla One", "distance_ly": 3.0,
            "last_seen": "2026-11-25T10:00:00Z"}


ROWS = [deposit("1", "High"), deposit("2", "Medium"), deposit("3", "Low"),
        deposit("4", "Depleted", True), deposit("5", "", False),
        deposit("6", "High", True)]

win = A.FindWindow.__new__(A.FindWindow)
HEADERS = ["System", "Distance", "Body", "Signal", "Commodity", "Rigs", "Amount", "Density",
           "Last seen", "Lat", "Long", "Found by"]

print("== the cell ==")
check("the words the app already uses", [FD.amount_text(r) for r in ROWS] == [
      "High", "Medium", "Low", "Depleted", "-", "Depleted"], [FD.amount_text(r) for r in ROWS])
check("a worked-out flag wins over an amount that was never changed",
      FD.amount_text({"amount": "High", "worked_out": True}) == "Depleted")
check("the amount's own word for worked out is Depleted too",
      FD.amount_text({"amount": "exhausted"}) == "Depleted")

print("== the table ==")
cells = [win._deposit_row(r) for r in ROWS]
check("every row has one cell for each heading", all(len(c) == len(HEADERS) for c in cells),
      [len(c) for c in cells])
check("Amount is the cell after Rigs, as shown", [c[6][0] for c in cells] ==
      ["High", "Medium", "Low", "Depleted", "-", "Depleted"], [c[6][0] for c in cells])
check("Rigs is the one before it", all(c[5][0] == "4" for c in cells))
check("a depleted row is marked red, the others are not",
      [c[6][1] == A.RED for c in cells] == [False, False, False, True, False, True],
      [c[6][1] for c in cells])
check("it sorts on the scale, Depleted lowest", sorted(range(4), key=lambda i: cells[i][6][2])
      == [3, 2, 1, 0], [cells[i][6][2] for i in range(4)])

print("== the headings, Copy all and Export CSV ==")
source = open(os.path.join(REPO, "edsmt.py"), encoding="utf-8").read()
check("the Deposits headings carry Amount between Rigs and Density",
      '"Commodity", "Rigs", "Amount", "Density", "Last seen", "Lat"' in source)
win._builder, win._headers = win._deposit_row, HEADERS
win._rows, win._kind = list(ROWS), "search"
win._sort_column, win._sort_reverse = None, False
win._visible = lambda: [r for r in win._rows if not r.get("worked_out")]
win._sorted = lambda rows: rows
text = win.as_text().splitlines()
check("Copy all has the column", text[0].split(" | ")[6] == "Amount"
      and [l.split(" | ")[6] for l in text[1:]] == ["High", "Medium", "Low", "-"], text)
heads, rows = win.csv_rows()
check("Export CSV has it, in the same place", heads[6] == "Amount" and [r[6] for r in rows]
      == ["High", "Medium", "Low", "-"], (heads, rows))
win._visible = lambda: list(win._rows)
heads, rows = win.csv_rows()
check("with Hide worked-out off the depleted rows are listed, as Depleted",
      [r[6] for r in rows] == ["High", "Medium", "Low", "Depleted", "-", "Depleted"], rows)
check("Hide worked-out is still the filter that takes them out",
      "worked_out" in source.split("def _keep")[1].split("def _visible")[0])

print("FAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
