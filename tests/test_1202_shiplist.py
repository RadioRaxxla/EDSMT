"""1.202: the newer ships are known by name and by size.

Six ships the game has gained were not in the app's two ship tables: the
Type-11 Prospector, the Caspian Explorer, the Kestrel Mk II, the Lynx
Highliner, the Anaconda Mk II and the Copperhead. Where the journal gave only
the ship's symbol the status strip showed the symbol, and the voice's cockpit
sound took every one of them for a medium ship.

The rule: a ship the game sells has its name and its landing pad in the
tables; the two tables hold the same ships; and a ship neither knows is still
shown as the journal names it and sounded as a medium ship, so a ship newer
than the app is never an error.

    python tests/test_1202_shiplist.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)

import commfx as CFX       # noqa: E402
import uichrome as UC      # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


# The symbol as the journal writes it (its case differs from ship to ship),
# the name on the ship, and its landing pad.
NEWER = (
    ("lakonminer", "Type-11 Prospector", "medium"),
    ("explorer_nx", "Caspian Explorer", "large"),
    ("smallcombat01_nx", "Kestrel Mk II", "small"),
    ("MediumTransport01", "Lynx Highliner", "medium"),
    ("AnacondaMkII", "Anaconda Mk II", "large"),
    ("MediumSmuggler01", "Copperhead", "medium"),
)
PLACE = {"small": "ship_small", "medium": "ship", "large": "ship_large"}

print("== by name ==")
for symbol, name, _pad in NEWER:
    check("%s is the %s" % (symbol, name), UC.ship_name(symbol) == name, UC.ship_name(symbol))
check("in any case the journal uses",
      all(UC.ship_name(s.upper()) == n and UC.ship_name(s.lower()) == n for s, n, _p in NEWER))

print("== by size ==")
for symbol, name, pad in NEWER:
    check("the %s sounds like a %s ship" % (name, pad), CFX.ship_place(symbol) == PLACE[pad],
          CFX.ship_place(symbol))

print("== the two tables hold the same ships ==")
unsized = sorted(set(UC.SHIP_NAMES) - set(CFX.SHIP_SIZES))
unnamed = sorted(set(CFX.SHIP_SIZES) - set(UC.SHIP_NAMES))
check("every ship with a name has a size", not unsized, unsized)
check("every ship with a size has a name", not unnamed, unnamed)
check("the symbols are kept in lower case, as they are looked up",
      all(key == key.lower() for key in list(UC.SHIP_NAMES) + list(CFX.SHIP_SIZES)))
check("no two symbols share a name", len(set(UC.SHIP_NAMES.values())) == len(UC.SHIP_NAMES))

print("== a ship newer than the app ==")
check("shown as the journal names it", UC.ship_name("SomeShip02_NX") == "SomeShip02_NX")
check("and sounded as a medium ship", CFX.ship_place("SomeShip02_NX") == "ship")

print("\n%d failure(s)" % len(fails) if fails else "\nFAILURES: 0")
sys.exit(1 if fails else 0)
