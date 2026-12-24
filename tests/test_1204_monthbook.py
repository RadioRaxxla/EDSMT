"""1.204: earnings by the calendar month.

    python tests/test_1204_monthbook.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-monthbook-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

import edsmt as APP       # noqa: E402
import monthbook as MB    # noqa: E402
import survey as SV       # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


def run(ident, start, end, mined, sold, kept, cost=0, moved=""):
    return {"id": ident, "started": start, "ended": end, "closed": end, "mined": mined,
            "transferred": moved, "sold": sold, "credits": kept, "cost": cost}


ROWS = [
    run("a", "2026-12-01T10:00:00Z", "2026-12-01T12:00:00Z", "Iridium:60", "Iridium:60", 4000000),
    run("b", "2026-12-20T10:00:00Z", "2026-12-20T11:00:00Z", "Iridium:20;Gold:10", "Gold:10", 1100000, 100000),
    run("c", "2026-11-30T23:30:00Z", "2026-12-01T00:30:00Z", "Osmium:12", "", 0),
    run("d", "", "", "Gold:5", "Gold:5", 5000)]

print("\n-- the sums --")
got = MB.months(ROWS, lambda row: {"a": 50, "b": 7}.get(row["id"], 0))
check("newest first, and past midnight stays in the month it started",
      [m["name"] for m in got] == ["December 2026", "November 2026"], got)
december = got[0]
check("sessions, hours and tonnes", (december["sessions"], december["hours"], december["tonnes"]) == (2, 3.0, 90), december)
check("credits kept are less what the cargo cost", december["earned"] == 5000000, december)
check("an hour of it", abs(december["cr_hr"] - 5000000 / 3) < 1 and december["t_hr"] == 30, december)
check("commodities added up", december["mined"] == {"Iridium": 80, "Gold": 10}, december["mined"])
check("merits", december["merits"] == 57)
check("the best session and its day", (december["best"], december["best_day"]) == (4000000, "2026-12-01"))
dated = SV.Earnings.totals(None, ROWS[:3])
check("the months add up to the all-time line", sum(m["earned"] for m in got) == dated["earned"])
check("one with no start is in no month, and the line says so",
      MB.said(ROWS, got) == "2 month(s), 3 Rhino session(s). 1 with no start time are left out.", MB.said(ROWS, got))
check("nothing gives nothing", MB.months([]) == [] and MB.months(None) == [])

print("\n-- in the window --")


class Window:
    for _name in ("_by_month", "_shown_rows", "_table_row", "_table_headers", "_month_row",
                  "_sorted", "csv_rows", "as_text"):
        locals()[_name] = getattr(APP.EarningsWindow, _name)
    _cell = staticmethod(APP.EarningsWindow._cell)
    app = None

    def __init__(self):
        self._rows, self._by = list(ROWS), MB.VIEWS[1]
        self._sort_column, self._sort_reverse = None, False


win = Window()
headers, rows = win.csv_rows()
check("the export is what is on show", headers == list(MB.HEADERS) and len(rows) == 2, (headers, rows))
check("every row has every column", all(len(r) == len(MB.HEADERS) for r in rows))
check("Copy all too", win.as_text().splitlines()[1].startswith("December 2026 | 2 | "), win.as_text())
win._sort_column, win._sort_reverse = 0, False
check("months sort by date, not by name", win.csv_rows()[1][0][0] == "November 2026")
win._sort_column = MB.HEADERS.index("Credits")
check("credits sort as figures", win.csv_rows()[1][0][0] == "November 2026")
win._by = MB.VIEWS[0]
check("the other view is the sessions", win._table_headers() == APP.RUN_HEADERS)

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
