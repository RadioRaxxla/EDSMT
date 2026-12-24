"""1.204 (row 797): say once when a raw material reaches its cap.

The Rhino throws away refined by-products past the cap without a word; the
app follows the raw stock from the journal and says when one is full.
"""
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import rawstock as RS  # noqa: E402

FAILURES = []


def check(ok, what):
    print(("  PASS  " if ok else "  FAIL  ") + what)
    if not ok:
        FAILURES.append(what)


def login(**raw):
    return {"event": "Materials",
            "Raw": [{"Name": n, "Count": c} for n, c in raw.items()],
            "Manufactured": [{"Name": "mechanicalcomponents", "Count": 3}],
            "Encoded": [{"Name": "emissiondata", "Count": 32}]}


print("== the caps ==")
check(RS.CAP_OF["iron"] == 300 and RS.CAP_OF["zinc"] == 250, "grade 1 holds 300, grade 2 250")
check(RS.CAP_OF["tin"] == 200 and RS.CAP_OF["polonium"] == 150, "grade 3 holds 200, grade 4 150")
check(len(RS.CAP_OF) == 28, "all 28 raw materials are known")

print("== nothing is said before the stock is known ==")
s = RS.RawStock()
check(s.feed({"event": "MaterialCollected", "Category": "Raw", "Name": "iron", "Count": 300}) == [],
      "a pick-up before Materials says nothing")
check(not s.known, "and the stock is not known yet")

print("== the stock from login, and a pick-up that fills it ==")
s = RS.RawStock()
check(s.feed(login(iron=297, zinc=18)) == [], "login below the cap says nothing")
check(s.feed({"event": "MaterialCollected", "Category": "Raw", "Name": "iron", "Count": 2}) == [],
      "one short of the cap says nothing")
check(s.feed({"event": "MaterialCollected", "Category": "Raw", "Name": "iron", "Count": 3}) == ["iron"],
      "reaching the cap says so")
check(s.stock["iron"] == 300, "and the count stops at the cap")
check(s.feed({"event": "MaterialCollected", "Category": "Raw", "Name": "iron", "Count": 1}) == [],
      "said once, not on every pick-up after")
check(s.feed({"event": "MaterialCollected", "Category": "Manufactured",
              "Name": "mechanicalcomponents", "Count": 1}) == [],
      "a manufactured pick-up is not raw stock")

print("== it can fill again after some is used ==")
check(s.feed({"event": "MaterialDiscarded", "Category": "Raw", "Name": "iron", "Count": 10}) == [],
      "a discard says nothing")
check(s.stock["iron"] == 290, "and lowers the stock")
check(s.feed({"event": "MaterialCollected", "Category": "Raw", "Name": "iron", "Count": 10}) == ["iron"],
      "full again is said again")

print("== every way the stock goes down or up ==")
s = RS.RawStock()
s.feed(login(iron=300, nickel=300, vanadium=250, tungsten=200, zinc=100))
s._told = set(s.full())
s.feed({"event": "MaterialTrade", "TraderType": "raw",
        "Paid": {"Material": "iron", "Category": "Raw", "Quantity": 6},
        "Received": {"Material": "zinc", "Quantity": 1}})
check(s.stock["iron"] == 294, "a trade takes what was paid")
check(s.stock["zinc"] == 101, "and adds what was received, with no Category on it")
s.feed({"event": "EngineerCraft", "Ingredients": [{"Name": "nickel", "Count": 4}]})
check(s.stock["nickel"] == 296, "an engineer's craft uses its ingredients")
s.feed({"event": "Synthesis", "Name": "Repair Basic", "Materials": [{"Name": "nickel", "Count": 1}]})
check(s.stock["nickel"] == 295, "synthesis uses its materials")
s.feed({"event": "TechnologyBroker", "Materials": [{"Name": "vanadium", "Count": 30, "Category": "Raw"}]})
check(s.stock["vanadium"] == 220, "a technology broker unlock uses its materials")
s.feed({"event": "EngineerContribution", "Type": "Materials", "Material": "tungsten", "Quantity": 50})
check(s.stock["tungsten"] == 150, "a contribution to an engineer uses materials")
s.feed({"event": "EngineerContribution", "Type": "Commodity", "Commodity": "soontillrelics", "Quantity": 2})
check("soontillrelics" not in s.stock, "a commodity contribution is not raw stock")
check(s.feed({"event": "FSDJump"}) == [], "any other event changes nothing")

print("== already full at login is said once ==")
s = RS.RawStock()
check(s.feed(login(iron=300, polonium=150, zinc=3)) == ["iron", "polonium"],
      "every material already full is named")
check(s.feed(login(iron=300, polonium=150, zinc=3)) == [], "and not again at the next login")

print("== the words ==")
words = RS.full_words(["iron"])
check("Iron (300)" in words, "the line names the material and its cap")
check("trade or discard" in words, "and says what to do")
check(RS.full_words([]) == "", "nothing full, nothing said")

print("== the reader keeps the stock and hands over what filled ==")
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp()
import journal as J  # noqa: E402
check(RS.EVENTS <= J.read_names(), "the reader parses every event the stock follows")
w = J.JournalWatcher.__new__(J.JournalWatcher)
w.rawstock = RS.RawStock()
w.raw_full = []
for ev in (login(iron=299), {"event": "MaterialCollected", "Category": "Raw", "Name": "iron", "Count": 1}):
    w._see_raw(ev)
check(w.take_raw_full() == ["iron"], "a material filling in the journal is handed to the app")
check(w.take_raw_full() == [], "and handed over once")

print("== the app says it ==")
with open(os.path.join(ROOT, "edsmt.py"), encoding="utf-8") as f:
    app = f.read()
check("take_raw_full" in app and "RS.full_words" in app, "the app takes what filled and says it")

print()
print("FAILURES: %d" % len(FAILURES))
sys.exit(1 if FAILURES else 0)
