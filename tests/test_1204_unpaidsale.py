"""1.204: a sale the game returned no credits for is booked as nought, not as
tonnes times the posted price.

    python tests/test_1204_unpaidsale.py
"""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-unpaid-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

import journal as JN   # noqa: E402
import survey as SV    # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


def sale(**kw):
    ev = {"timestamp": "2026-12-01T10:00:00Z", "event": "MarketSell",
          "MarketID": 1, "Type": "platinum", "Count": 10, "SellPrice": 200000,
          "AvgPricePaid": 0}
    ev.update(kw)
    return ev


def read(events):
    folder = os.path.join(TMP, "j%d" % len(os.listdir(TMP)))
    os.makedirs(folder)
    with open(os.path.join(folder, "Journal.2026-12-01T100000.01.log"), "w", encoding="utf-8") as fh:
        for ev in events:
            fh.write(json.dumps(ev) + "\n")
    jw = JN.JournalWatcher(folder)
    jw.poll()
    return [n for n in jw.drain_runs() if n.get("event") == "MarketSell"]


paid = read([sale(TotalSale=2000000)])
check("a paid sale books what the game paid", paid and paid[0]["total"] == 2000000, paid)
none = read([sale(TotalSale=0)])
check("TotalSale 0 stays 0 in the reader", none and none[0]["total"] == 0, none)
nul = read([sale(TotalSale=None)])
check("TotalSale null stays 0 in the reader", nul and nul[0]["total"] == 0, nul)
absent = read([sale()])
check("a line with no TotalSale at all still falls back to count x price",
      absent and absent[0]["total"] == 2000000, absent)

print("-- merit pairing --")
check("merit note: TotalSale 0 is 0", SV.merit_note(sale(TotalSale=0))["total"] == 0)
check("merit note: paid sale", SV.merit_note(sale(TotalSale=2000000))["total"] == 2000000)
check("merit note: absent TotalSale falls back",
      SV.merit_note(sale())["total"] == 2000000)

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
