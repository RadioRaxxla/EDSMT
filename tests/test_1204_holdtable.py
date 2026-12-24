"""1.204: This session lists the hold, one line a commodity.

Tonnes in the Rhino, tonnes in the ship, the best price known and what the
tonnes aboard come to. A figure that is not known is a dash. With nothing
aboard the table is not there at all.

    python tests/test_1204_holdtable.py
"""
import json
import os
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-holdtable-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

import shiphold as SH     # noqa: E402
import edsmt as A         # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from waitlib import settled   # noqa: E402


fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


print("\n-- the lines --")
PRICES = {"Iridium": (250000, {"station": "Hub"}, "fresh"),
          "Ruby": (100000, {"station": "Old Dock"}, "stale"),
          "Gold": (40000, None, "average")}
rows = SH.hold_rows({"Ruby": 4, "Iridium": 38, "Gold": 2, "Osmium": 9},
                    {"SRV": {"Iridium": 12, "Osmium": 9}, "Ship": {"Iridium": 26, "Ruby": 4}},
                    lambda name: PRICES.get(name, (0, None, "")))
by = {r["commodity"]: r for r in rows}
check("one line a commodity, the most valuable first, unpriced after by tonnes",
      [r["commodity"] for r in rows] == ["Iridium", "Ruby", "Osmium", "Gold"],
      [r["commodity"] for r in rows])
check("each vessel's tonnes", (by["Iridium"]["rhino"], by["Iridium"]["ship"]) == (12, 26), by["Iridium"])
check("a vessel with none of it has no figure",
      by["Ruby"]["rhino"] is None and by["Osmium"]["ship"] is None, (by["Ruby"], by["Osmium"]))
check("worth is the price on every tonne aboard", by["Iridium"]["worth"] == 9500000, by["Iridium"])
check("an old price is still a known one, and says it is old",
      by["Ruby"]["worth"] == 400000 and by["Ruby"]["how"] == "stale", by["Ruby"])
check("the galactic average is not a price anybody has seen",
      by["Gold"]["price"] is None and by["Gold"]["worth"] is None, by["Gold"])
check("nothing aboard, no lines", SH.hold_rows({}, {}, lambda n: (0, None, "")) == [])
check("no hold by vessel: tonnes aboard, neither vessel's figure",
      SH.hold_rows({"Ruby": 3}, {}, lambda n: (0, None, ""))[0]["rhino"] is None)

print("\n-- on This session --")
A.DATA_DIR = os.path.join(TMP, "data")
os.makedirs(A.DATA_DIR, exist_ok=True)
A.SETTINGS_FILE = os.path.join(A.DATA_DIR, "settings.json")
JOURNALS = os.path.join(TMP, "journals")
os.makedirs(JOURNALS, exist_ok=True)
with open(A.SETTINGS_FILE, "w", encoding="utf-8") as handle:
    json.dump({"asked_to_share": True, "tour_done": True, "guide_done": True,
               "welcome_seen_version": A.APP_VERSION, "journal_dir": JOURNALS}, handle)
app = A.EDSMT()
app.updates.check = lambda *a, **k: None
app.worker.submit = lambda tag, fn: None


def pump():
    settled(app, 6)


app.geometry("1600x1000+0+0")
pump()
app.watcher.holds = {}
app.watcher.cargo = {}
app.watcher.system = "Ega"
app.watcher.docked = False
ledger = app.open_earnings()
ledger.show_page("This session")
ledger.live()
pump()
box = getattr(ledger, "hold_box", None)
check("nothing aboard: no table", box is not None and not box.winfo_manager(),
      box and box.winfo_manager())
if box is not None:
    app.market_book.note_market({
        "system": "Ega", "station": "Hub", "when": time.strftime(
            "%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - 3600)),
        "items": [{"commodity": "Iridium", "sell": 250000, "demand": 900}]})
    app.watcher.holds = {"SRV": {"Iridium": 12, "Ruby": 3}, "Ship": {"Iridium": 26}}
    ledger.live()
    pump()
    texts = ledger.hold_table.texts()
    check("something aboard: the table is shown, under the session's buttons",
          box.winfo_ismapped() and box.winfo_rooty() > ledger.session_copy.winfo_rooty())
    check("the headings", texts[:5] == ["Commodity", "In the Rhino", "In the ship",
                                        "Best price", "Worth"], texts[:5])
    check("Iridium: 12 and 26 t, the price read, and 38 t of it",
          texts[5:10] == ["Iridium", "12 t", "26 t", "250,000", "9,500,000 Cr"], texts[5:10])
    check("Ruby: no price and none in the ship are dashes",
          texts[10:15] == ["Ruby", "3 t", "-", "-", "-"], texts[10:15])
    shown, whole = ledger.hold_table.cell_text(0, 3)
    check("the price's tip says where and how old",
          "Hub" in whole and "1 h ago" in whole, whole)
    check("both lines are on screen at once", ledger.hold_table.yview() == (0.0, 1.0),
          ledger.hold_table.yview())
    ledger.hold_table._on_sort(0)
    ledger.hold_table._on_sort(0)
    check("a heading sorts", ledger.hold_table.texts()[5] == "Ruby", ledger.hold_table.texts()[5])
    ledger.live()
    check("and the redraw keeps the order picked", ledger.hold_table.texts()[5] == "Ruby")
    check("the line with the total is still there",
          str(ledger.holding.cget("text")).startswith("Mined, in the hold"),
          ledger.holding.cget("text"))
    app.watcher.holds = {"SRV": {}, "Ship": {}}
    ledger.live()
    pump()
    check("emptied again: the table goes", not box.winfo_manager(), box.winfo_manager())
app.destroy()

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
