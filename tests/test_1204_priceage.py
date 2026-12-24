"""1.204: Find > Sell prices has one age column, not Seen and Price age.

The cell says how old ("9 h ago"); the date is in its tip and goes with a
copy and the CSV. It sorts by age, and a search saved with a sort on the
old Seen column still sorts the same way.

    python tests/test_1204_priceage.py
"""
import json
import os
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-priceage-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

import edsmt as A         # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from waitlib import settled   # noqa: E402


fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


def stamp(ago):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - ago))


A.DATA_DIR = os.path.join(TMP, "data")
os.makedirs(A.DATA_DIR, exist_ok=True)
A.SETTINGS_FILE = os.path.join(A.DATA_DIR, "settings.json")
JOURNALS = os.path.join(TMP, "journals")
os.makedirs(JOURNALS, exist_ok=True)
with open(A.SETTINGS_FILE, "w", encoding="utf-8") as handle:
    json.dump({"asked_to_share": True, "tour_done": True, "guide_done": True,
               "welcome_seen_version": A.APP_VERSION, "journal_dir": JOURNALS,
               "find_unlocked": True}, handle)
app = A.EDSMT()
app.updates.check = lambda *a, **k: None
app.worker.submit = lambda tag, fn: None


def pump():
    settled(app, 6)


finder = app.open_find()
pump()
nine, three_days = stamp(9 * 3600 + 60), stamp(3 * 86400 + 3600)


def price(station, seen):
    return {"commodity": "Platinum", "station": station, "system": "Ega", "sell": 200000,
            "demand": 500, "distance_ly": 5.0, "pad": "L", "station_type": "Coriolis",
            "seen": seen, "source": "community"}


ROWS = [price("Old Dock", three_days), price("New Hub", nine), price("No Date", "")]
finder.results("sell", json.dumps({"commodity": "Platinum", "market": ROWS,
                                   "community": []}), True)
pump()
heads = list(finder._headers)
check("one age column, and no Seen beside it",
      "Seen" not in heads and heads.count("Price age") == 1, heads)
age = heads.index("Price age") if "Price age" in heads else 0


def column():
    table = finder.table
    return [table.cell_text(i, age)[0] for i in range(table.row_count())]


def stations():
    return [r[1] for r in finder.csv_rows()[1]]


shown = dict((finder.table.cell_text(i, 1)[0], finder.table.cell_text(i, age))
             for i in range(finder.table.row_count()))
check("the cell says how old and no date",
      shown["New Hub"][0] == "9 h ago" and shown["Old Dock"][0] == "3 days ago", shown)
check("the date is in the tip", nine[:10] in shown["New Hub"][1]
      and three_days[:10] in shown["Old Dock"][1], shown)
check("no time, no date made up", shown["No Date"] == ("age unknown", "age unknown"), shown["No Date"])
finder.sort_by(age)
check("a click sorts newest first", stations() == ["New Hub", "Old Dock", "No Date"], stations())
finder.sort_by(age)
check("a second turns it round", stations() == ["No Date", "Old Dock", "New Hub"], stations())
rows = dict((r[1], r[age]) for r in finder.csv_rows()[1])
check("the CSV keeps the date", nine[:10] in rows["New Hub"] and three_days[:10] in rows["Old Dock"], rows)
check("Copy all keeps the date", nine[:10] in finder.as_text(), finder.as_text())
copied = []
finder.table.copy = lambda what, text: copied.append(text)
finder.table.pick_all()
finder.table.copy_rows()
check("copy rows keeps the date", copied and nine[:10] in copied[0], copied)
# A search saved before, sorted on Seen: oldest date first, then turned round.
for backwards, want in ((False, ["Old Dock", "New Hub"]), (True, ["New Hub", "Old Dock"])):
    finder._sort_column = None
    finder._want_sort = ("Seen", backwards)
    finder._restore_sort()
    finder._paint()
    got = [s for s in stations() if s != "No Date"]
    check("a saved sort on Seen%s still sorts that way" % (" (reversed)" if backwards else ""),
          got == want, (got, finder._sort_column))
app.destroy()

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
