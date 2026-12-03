"""1.202: price tables and estimates show what the Rhino digs, nothing else.

From play, 26 November: System prices with "for: Rhodplumsite, Iridium"
chosen listed Thargoid tissue samples, artefacts, exploration data, Meta-Alloys
and 353 commodities in all, "your market read". 1.202 added the commander's
own reads of a system's boards to that table without limiting them to what
is mined, and without the "for" filter.

    xvfb-run -a -s "-screen 0 1920x1200x24" python3.12 tests/test_1202_minedonly.py
"""
import faulthandler
import io
import json
import os
import sys
import tempfile
import types

faulthandler.dump_traceback_later(300, exit=True)
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-mined1203-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["XDG_DATA_HOME"] = os.path.join(TMP, "xdg")
os.environ["HOME"] = TMP

import survey as SV         # noqa: E402
import pricerules as PRC    # noqa: E402
import edsmt as A           # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


SYSTEM = "Col 285 Sector OL-V b3-6"
WHEN = "2026-11-26T10:00:00Z"
BOARD = ["Rhodplumsite", "Iridium", "Monazite", "Thargoidtissuesampletype10A",
         "Unknownartifact2", "Largeexplorationdatacash", "Meta-Alloys", "Tea"]
book = SV.MarketBook(tempfile.mkdtemp(prefix="book-", dir=TMP))
book.note_market({"system": SYSTEM, "station": "Elvstrom's Pride", "when": WHEN,
                  "station_type": "Coriolis",
                  "items": [{"commodity": name, "sell": 1000 * (i + 1), "demand": 50}
                            for i, name in enumerate(BOARD)]})


def names(rows):
    return sorted({r["commodity"] for r in rows})


print("== the commander's own reads ==")
answer = {"system": SYSTEM, "rows": [], "picked": []}
own = PRC.mined_rows(A.with_own_reads(answer, book))
check("only what the Rhino digs is left of a whole board",
      names(own) == ["Iridium", "Monazite", "Rhodplumsite"], names(own))
check("with_own_reads itself brings in nothing unmined",
      names(A.with_own_reads(answer, book)) == ["Iridium", "Monazite", "Rhodplumsite"],
      names(A.with_own_reads(answer, book)))
picked = PRC.mined_rows(A.with_own_reads(answer, book), ["Rhodplumsite", "Iridium"])
check("the for box applies to his own reads", names(picked) == ["Iridium", "Rhodplumsite"], names(picked))
check("a name is the list's own spelling", PRC.mined_rows(
    [{"commodity": "$rhodplumsite_name;", "sell": 5}])[0]["commodity"] == "Rhodplumsite")

print("== the page ==")
said, shown = [], []
stub = types.SimpleNamespace(
    _system_asked={"system": SYSTEM, "picked": ["Rhodplumsite", "Iridium"], "at": 0},
    app=types.SimpleNamespace(book_market=lambda: None, market_book=book),
    say=lambda *a, **k: said.append(a), show_view=lambda name: shown.append(name),
    _price_sort=None)
reply = {"system": SYSTEM, "upstream_status": "live", "prices": [
    {"commodity": "Iridium", "sell": 330000, "demand": 6000, "station": "Far Port",
     "system": SYSTEM, "seen": WHEN},
    {"commodity": "Alexandrite", "sell": 229000, "demand": 10, "station": "Far Port",
     "system": SYSTEM, "seen": WHEN},
    {"commodity": "Meta-Alloys", "sell": 9000, "demand": 10, "station": "Far Port",
     "system": SYSTEM, "seen": WHEN}]}
A.EarningsWindow.system_results(stub, True, json.dumps(reply))
rows = stub._system_answer["rows"]
check("picked Rhodplumsite and Iridium: only those come back, the map's and his own",
      names(rows) == ["Iridium", "Rhodplumsite"], names(rows))
table = A.system_price_rows(rows)
check("the table lists those two", sorted(r["commodity"] for r in table) == ["Iridium", "Rhodplumsite"],
      [r["commodity"] for r in table])
line = A.system_price_status(stub._system_answer, table)
check("the line counts those only: 2 commodities at 2 markets",
      "2 commodities priced at 2 markets" in line, line)
check("not 353-style totals from the whole board", "8 commodities" not in line and "3 commodities" not in line, line)

stub2 = types.SimpleNamespace(
    _system_asked={"system": SYSTEM, "picked": [], "at": 0},
    app=stub.app, say=stub.say, show_view=stub.show_view, _price_sort=None)
A.EarningsWindow.system_results(stub2, True, json.dumps(reply))
rows2 = stub2._system_answer["rows"]
check("with nothing picked, every mined commodity but no unmined one",
      names(rows2) == ["Alexandrite", "Iridium", "Monazite", "Rhodplumsite"], names(rows2))

print("== estimates ==")
judged = A.judge_prices([dict(r, source="community") for r in rows2]
                        + [{"commodity": "Meta-Alloys", "sell": 9, "demand": 5, "station": "X",
                            "system": SYSTEM, "seen": WHEN}])
check("judged prices carry no unmined commodity", "Meta-Alloys" not in [r["commodity"] for r in judged])

print("FAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
