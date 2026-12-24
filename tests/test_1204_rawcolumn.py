"""1.204: Earnings' Sessions page says which raw materials each session
picked up, and how many of each.

    python tests/test_1204_rawcolumn.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-rawcol-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

import sessionledger as SL   # noqa: E402
import edsmt as APP          # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


print("\n-- the ledger --")
runs = [{"id": "A", "started": "2026-12-21T10:00:00Z", "closed": ""}]
ledger = SL.SessionLedger(os.path.join(TMP, "x"))


def got(name, category, count, when):
    return ledger.note({"event": "MaterialCollected", "when": when, "name": name,
                           "category": category, "count": count, "n": 0}, runs)


got("iron", "Raw", 3, "2026-12-21T10:05:00Z")
got("Nickel", "$MICRORESOURCE_CATEGORY_Raw;", 3, "2026-12-21T10:06:00Z")
got("iron", "Raw", 3, "2026-12-21T10:07:00Z")
got("Mechanical Scrap", "Manufactured", 2, "2026-12-21T10:08:00Z")
got("iron", "Raw", 3, "2026-12-21T10:07:00Z")     # read again: counted once
have = ledger.for_session("A")
check("raw materials counted by name", have.get("raw") == {"Iron": 6, "Nickel": 3}, have.get("raw"))
check("manufactured ones are not raw", "Mechanical Scrap" not in (have.get("raw") or {}), have)
check("every material is still kept for the summary",
      have["materials"].get("Mechanical Scrap") == 2 and sum(have["materials"].values()) == 11, have["materials"])
ledger.save(force=True)
again = SL.SessionLedger(os.path.join(TMP, "x"))
check("kept over a restart", again.for_session("A").get("raw") == {"Iron": 6, "Nickel": 3})
check("a session with none has none", again.for_session("B").get("raw") == {})

print("\n-- the column --")
check("Earnings has a Raw materials column", "Raw materials" in APP.RUN_HEADERS, APP.RUN_HEADERS)
if "Raw materials" in APP.RUN_HEADERS:
    at = APP.RUN_HEADERS.index("Raw materials")
    check("after what was mined", at == APP.RUN_HEADERS.index("Mined") + 1, at)


class App:
    def __init__(self):
        self.extras = again


class Window:
    def __init__(self):
        self.app = App()

    def _sold_at_cell(self, row, live):
        return ("-", None)

    def _merits_cell(self, row):
        return ("-", None, 0)


if hasattr(APP.EarningsWindow, "_raw_cell"):
    Window._raw_cell = APP.EarningsWindow._raw_cell
win = Window()
row = {"id": "A", "started": "2026-12-21T10:00:00Z", "ended": "2026-12-21T11:00:00Z", "mined": "Platinum:5"}
cells = APP.EarningsWindow._run_row(win, row)
check("one cell per heading", len(cells) == len(APP.RUN_HEADERS), (len(cells), len(APP.RUN_HEADERS)))
if "Raw materials" in APP.RUN_HEADERS:
    cell = cells[APP.RUN_HEADERS.index("Raw materials")]
    check("how many of each, most first", cell[0] == "Iron 6, Nickel 3", cell)
    check("sorted by the total", cell[2] == 9, cell)
    none = APP.EarningsWindow._run_row(win, dict(row, id="B"))[APP.RUN_HEADERS.index("Raw materials")]
    check("a session with none says so", none[0] == "-" and none[2] == 0, none)

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
