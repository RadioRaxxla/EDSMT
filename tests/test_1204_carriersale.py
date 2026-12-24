"""1.204: what a sale of carrier cargo shows, and sales that earn nothing.

Goods that have been on a fleet carrier are paid no merits. The record now
keeps, for each sale, how many of its tonnes had been on a carrier and what
the merits total did after it, so the commander can see it for themselves.
And a sale the record is sure earns nothing - carrier cargo only, or mined
where selling there does not count - never stands in for a sale that was
paid when the merits figure is learnt.

    python tests/test_1204_carriersale.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-carriersale-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

import powerplay as PW    # noqa: E402
import survey as SV       # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


POWER = "Aisling Duval"
_seq = [0]


def at(minute, second=0):
    return "2026-12-20T10:%02d:%02dZ" % (minute, second)


def led(kind, when, **more):
    _seq[0] += 1
    note = {"kind": kind, "when": when, "seq": _seq[0]}
    note.update(more)
    return note


def jump(system, when, state="Fortified", pos=(0.0, 0.0, 0.0)):
    return PW.system_note({"event": "FSDJump", "timestamp": when, "StarSystem": system,
                           "SystemAddress": 42, "StarPos": list(pos),
                           "ControllingPower": POWER, "PowerplayState": state,
                           "Powers": [POWER]})


def merits(total, when):
    return {"kind": "pledge", "event": "PowerplayMerits", "power": POWER,
            "merits": total, "when": when}


def sale(when, count, commodity="platinum", system="Home", total=None, avg_paid=0):
    return led("sale", when, commodity=commodity, name="Platinum", count=count,
               avg_paid=avg_paid, total=count * 50000 if total is None else total,
               system=system, station="Burbank Port")


def new_book(name):
    book = PW.PowerBook(os.path.join(TMP, name))
    book.observe({"kind": "pledge", "event": "Powerplay", "power": POWER, "rank": 12,
                  "merits": 1000, "when": at(0)})
    book.observe(jump("Home", at(0)))
    book.observe(jump("Other", at(0), pos=(5.0, 0.0, 0.0)))
    return book


print("\n-- a sale of carrier cargo is kept with what it shows --")
book = new_book("one")
book.observe(led("transfer", at(1), commodity="platinum", count=8,
                 direction="toship", docked=True))
book.observe(sale(at(2), 8))
last = book.sales[-1]
check("the sale keeps how many tonnes had been on a carrier", last.get("carrier") == 8, last)
check("and the merits total it started from", last.get("total_before") == 1000, last)
flag = book.sale_flags()[-1]
check("a sale of carrier cargo only did not count", flag["counts"] is False, flag)
check("its note says the tonnes had been on a fleet carrier",
      "8 t had been on a fleet carrier" in flag["note"], flag["note"])
check("and that the merits total has not moved since",
      "has not moved" in flag["note"], flag["note"])
check("the carrier tonnes are no longer in the ledger", not book.carrier.get("platinum"),
      book.carrier)
shown = PW.flagged_for(book, {"Platinum": 3})
check("the Powerplay window is given the sale", len(shown) == 1 and shown[0]["carrier"] == 8,
      shown)

print("\n-- the total moving after it is said as it is --")
book.observe(merits(1340, at(2, 20)))
flag = book.sale_flags()[-1]
check("a rise is said with its figure", "rose by 340" in flag["note"], flag["note"])
book.observe(sale(at(5), 2))
book.observe(merits(1400, at(5, 10)))
flags = book.sale_flags()
check("the earlier sale keeps its own rise once another follows",
      "rose by 340" in flags[-2]["note"], flags[-2]["note"])
check("a sale with no carrier tonnes has nothing to say",
      flags[-1]["counts"] is True and not flags[-1]["note"], flags[-1])

print("\n-- part of a sale off a carrier --")
book = new_book("two")
for _n in range(6):
    book.observe(led("mined", at(1, _n), commodity="platinum", system="Home"))
book.observe(led("transfer", at(2), commodity="platinum", count=4,
                 direction="toship", docked=True))
book.observe(sale(at(3), 10))
last = book.sale_flags()[-1]
check("four of the ten had been on a carrier", last.get("carrier") == 4, last)
check("the sale still counts, for the mined part", last["counts"] is True, last)
check("and the note names the four", "4 t had been on a fleet carrier" in last["note"],
      last["note"])
check("the mined tonnes sold are off the ledger too", not book.mined.get("platinum"),
      book.mined)
check("it is among the flagged sales", len(PW.flagged_for(book, {"Platinum": 1})) == 1)
check("bought stock is still said to be bought",
      "bought stock" in PW.PowerBook.sale_flags(type("B", (), {
          "sales": [{"avg_paid": 100, "count": 2, "commodity": "gold"}],
          "me": {"merits": None}})())[0]["note"])

print("\n-- a record saved and read back --")
book.save()
again = PW.PowerBook(os.path.join(TMP, "two"))
check("the carrier tonnes of a sale survive a restart",
      again.sales and again.sales[-1].get("carrier") == 4, again.sales)

print("\n-- a sale the record is sure earns nothing --")
book = new_book("three")
book.observe(led("transfer", at(1), commodity="platinum", count=8,
                 direction="toship", docked=True))
note = {"event": "MarketSell", "when": at(2), "commodity": "platinum", "count": 8,
        "total": 400000, "avg_paid": 0, "system": "Home"}
check("carrier cargo only: sure, before the record has seen the sale",
      book.sale_earns_nothing(note) is True)
book.observe(sale(at(2), 8))
check("and sure after it has", book.sale_earns_nothing(note) is True)

book = new_book("four")
for _n in range(5):
    book.observe(led("mined", at(1, _n), commodity="platinum", system="Home"))
home = {"event": "MarketSell", "when": at(3), "commodity": "platinum", "count": 5,
        "total": 250000, "avg_paid": 0, "system": "Home"}
away = dict(home, system="Other")
check("mined and sold in the same system of the Power: not sure of nothing",
      book.sale_earns_nothing(home) is False)
check("mined in one of its systems, sold in another: earns nothing",
      book.sale_earns_nothing(away) is True, book.verdict("Home", "Other"))
check("a system the record does not know is never called nothing",
      book.sale_earns_nothing(dict(home, system="Nowhere")) is False)
check("with no word on where it was mined, never",
      new_book("five").sale_earns_nothing(away) is False)
check("a note that is not a sale, never", book.sale_earns_nothing({"event": "Refined"}) is False)
check("nonsense never raises", book.sale_earns_nothing(None) is False)

print("\n-- such a sale never stands in when the merits figure is learnt --")
rate = SV.MeritRate(None)
rate.observe({"event": "MarketSell", "when": at(10), "commodity": "platinum", "count": 5,
              "total": 250000, "avg_paid": 0, "no_merits": True})
rate.observe({"event": "MarketSell", "when": at(10, 20), "commodity": "gold", "count": 4,
              "total": 100000, "avg_paid": 0})
paired = rate.observe({"event": "PowerplayMerits", "when": at(10, 30), "merits": 200,
                       "total": 2000})
pair = rate.last_pair or {}
check("the merits are paired with the sale that earned them", paired is True, paired)
check("and only with its credits", pair.get("credits") == 100000, pair)
check("and its tonnes", pair.get("tonnes") == 4 and pair.get("commodity") == "gold", pair)

plain = SV.MeritRate(None)
plain.observe({"event": "MarketSell", "when": at(10), "commodity": "platinum", "count": 5,
               "total": 250000, "avg_paid": 0, "no_merits": True})
check("merits with only such a sale before them pair nothing",
      plain.observe({"event": "PowerplayMerits", "when": at(10, 30), "merits": 200,
                     "total": 2000}) is False and not plain.pairs, plain.pairs)

print("\n-- the app hands the word on --")
with open(os.path.join(REPO, "edsmt.py"), "r", encoding="utf-8") as handle:
    APP = handle.read()
body = APP.split("def note_prices(self, note):", 1)[1].split("\n    def ", 1)[0]
check("note_prices asks the record before the merits figure sees the sale",
      "sale_earns_nothing" in body and "no_merits" in body
      and body.index("sale_earns_nothing") < body.index("merits.observe(note)"))

print("\nFAILURES: %d" % len(fails))
for label in fails:
    print("  - " + label)
sys.exit(1 if fails else 0)
