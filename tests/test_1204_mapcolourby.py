"""1.204 (row 753): the map's dots can be coloured by material, by value or by deposit size.

    python tests/test_1204_mapcolourby.py
"""
import os
import sys
import tempfile
import types

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="edsmt-colourby-")

import mapcolour as MCL  # noqa: E402
import edsmt as A  # noqa: E402

FAILURES = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else "  %r" % (detail,)))
    if not ok:
        FAILURES.append(name)


prices = {"Platinum": 270000, "Gold": 90000, "Water": 0}
mat = "#ff7a18"
check("material keeps the commodity's colour", MCL.colour("material", "Gold", {}, prices, mat) == mat)
check("an unknown mode is material", MCL.mode_of("nonsense") == "material" and MCL.mode_of(None) == "material")
top = MCL.colour("value", "Platinum", {}, prices, mat)
mid = MCL.colour("value", "Gold", {}, prices, mat)
check("the dearest is gold", top == MCL.HIGH, top)
check("a cheaper one is between", mid not in (MCL.HIGH, MCL.LOW, MCL.UNKNOWN), mid)
check("unpriced is grey", MCL.colour("value", "Water", {}, prices, mat) == MCL.UNKNOWN)
check("no prices at all is grey", MCL.colour("value", "Gold", {}, {}, mat) == MCL.UNKNOWN)
check("high amount is the top shade", MCL.colour("size", "Gold", {"amount": "High"}, prices, mat) == MCL.HIGH)
check("low amount is the bottom shade", MCL.colour("size", "Gold", {"amount": "Low"}, prices, mat) == MCL.LOW)
check("no amount noted is grey", MCL.colour("size", "Gold", {}, prices, mat) == MCL.UNKNOWN)
check("depleted is grey", MCL.colour("size", "Gold", {"amount": "Depleted"}, prices, mat) == MCL.UNKNOWN)

check("it has a default", A.DEFAULT_SETTINGS.get("map_colour_by") == "material")
check("it has a tip", bool(A.SETTING_TIPS.get("map_colour_by")))
check("map prefs carry it", "colour_by" in A.EDSMT.map_prefs(types.SimpleNamespace(
    settings={"map_colour_by": "value"}, golden_radius=lambda: 1250,
    last_marked_commodity=lambda: "", market_prices=lambda: {})) and True)

me = types.SimpleNamespace(map_prefs={"colour_by": "size", "prices": {}})
me._map_prefs = lambda: me.map_prefs
dot = A.PlanView._dot_colour(me, {"commodity": "Gold", "deposit": {"amount": "High"}})
check("the map's dot follows the setting", dot == MCL.HIGH, dot)
me.map_prefs = {}
check("and is material without it", A.PlanView._dot_colour(me, {"commodity": "Gold", "deposit": {}}) == A.colour_for("Gold"))

print("FAILURES: %d" % len(FAILURES))
sys.exit(1 if FAILURES else 0)
