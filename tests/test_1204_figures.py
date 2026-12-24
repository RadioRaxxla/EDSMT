"""1.204 (row 852): the figures the app shows and uses, against what was measured in the game.

Where to look for a mineral (body class, and volcanism where it matters), the
wording about a rig being full, and the distance warning.

    python tests/test_1204_figures.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-figures-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

import survey as SV  # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else "   <-- %r" % (extra,)))
    if not cond:
        fails.append(label)


HMC, RICH, ROCKY, RICE, ICY = SV.HMC, SV.RICH, SV.ROCKY, SV.RICE, SV.ICY

print("\n-- body classes --")
WANT = {
    "Alexandrite": {ROCKY}, "Diamond": {ROCKY, HMC, RICH, RICE}, "Grandidierite": {ROCKY},
    "Helium": {ROCKY, HMC, RICH, RICE}, "Helium-3": {ICY}, "Iridium": {HMC, RICH},
    "Low Temperature Diamonds": {ICY, ROCKY, RICE}, "Monazite": {ROCKY},
    "Periclase dunite": {ROCKY}, "Platinum": {HMC, RICH},
    "Rhodplumsite": {HMC, RICH}, "Ruby": {ROCKY, HMC, RICH}, "Sapphire": {ROCKY, HMC, RICH},
    "Serendibite": {ROCKY}, "Thortveitite": {ROCKY},
    "Osmium": {HMC, RICH}, "Tantalum": {HMC, RICH}, "Uranium": {HMC, RICH},
    "Titanium": {HMC, RICH}, "Lithium": {HMC, RICH},
    "Gold": {HMC, RICH, ROCKY}, "Palladium": {HMC, RICH, ROCKY, RICE},
}
for name, classes in WANT.items():
    check("%s is looked for on %s" % (name, sorted(classes)), set(SV.bodies_for(name)) == classes,
          SV.bodies_for(name))
check("Diamond is not looked for on an icy body", not SV.on_body("Diamond", ICY))
check("Platinum is not looked for on a rocky body", not SV.on_body("Platinum", ROCKY))
check("Iridium is looked for on a metal rich body", SV.on_body("Iridium", RICH))
check("an unknown body still answers yes", SV.on_body("Platinum", ""))

print("\n-- volcanism --")
have = hasattr(SV, "on_ground")
check("on_ground exists", have)
if have:
    g = SV.on_ground
    check("Alexandrite wants metallic magma", g("Alexandrite", ROCKY, "Metallic Magma Volcanism")
          and not g("Alexandrite", ROCKY, "None") and not g("Alexandrite", ROCKY, "Silicate Magma Volcanism"))
    check("Monazite and Serendibite want it too", g("Monazite", ROCKY, "Major Metallic Magma Volcanism")
          and g("Serendibite", ROCKY, "minor metallic magma volcanism")
          and not g("Monazite", ROCKY, "None") and not g("Serendibite", ROCKY, "Water Geysers Volcanism"))
    check("rocky magma counts as well as metallic for the magma minerals",
          all(g(n, ROCKY, "Rocky Magma Volcanism") for n in ("Alexandrite", "Monazite", "Serendibite", "Diamond")))
    check("Helium wants silicate vapour geysers", g("Helium", HMC, "Silicate Vapour Geysers Volcanism")
          and g("Helium", ROCKY, "Minor Silicate Vapour Geysers Volcanism")
          and not g("Helium", ROCKY, "None"))
    check("Grandidierite and Thortveitite are found with no volcanism too",
          g("Grandidierite", ROCKY, "None") and g("Thortveitite", ROCKY, "") and g("Thortveitite", ROCKY, "Metallic Magma Volcanism"))
    check("Diamond, Ruby and Sapphire want magma on a rocky body and have no rule on the others",
          all(not g(n, ROCKY, "None") and g(n, ROCKY, "Metallic Magma Volcanism") and g(n, HMC, "None")
              for n in ("Diamond", "Ruby", "Sapphire")))
    check("Platinum has no volcanism rule", g("Platinum", HMC, "None"))
    w = SV.ground_weight
    check("without its volcanism a mineral is less likely, never ruled out",
          all(0 < w(n, ROCKY, "None") < 0.5 for n in ("Alexandrite", "Monazite", "Serendibite", "Helium"))
          and w("Monazite", ICY, "None") == 0 and w("Gold", ROCKY, "None") == 1)
    check("a body not yet described is not ruled out", g("Alexandrite", ROCKY, None) and g("Helium", ROCKY, ""))
    check("the class still counts", not g("Alexandrite", ICY, "Metallic Magma Volcanism"))
    here, rest = SV.for_body(["Alexandrite", "Grandidierite", "Water"], ROCKY, "None")
    check("for_body sets the magma mineral aside on a body with none", "Alexandrite" in rest and "Grandidierite" in here, (here, rest))
    mix = dict(SV.ground_mix("Rocky body", ROCKY, None, "None")[1])
    check("the tables mix gives it a small share, so a search for it still finds the body",
          0 < mix.get("Alexandrite", 0) < mix.get("Grandidierite", 0) / 5, sorted(mix)[:6])
    check("and the shares still add up to one", abs(sum(mix.values()) - 1) < 1e-6, sum(mix.values()))
    mix = dict(SV.ground_mix("Rocky body, metallic magma", ROCKY, None, "Metallic Magma Volcanism")[1])
    check("and a full one on magma ground", mix.get("Alexandrite") == mix.get("Grandidierite"), sorted(mix)[:6])
    import bestmine as BM
    row = {"landable": True, "ground": "Rocky body", "planet_class": ROCKY, "volcanism": "None"}
    odds = BM._odds_here([row], None)
    check("Best to mine here knows the body's volcanism too",
          odds[SV.fold("Alexandrite")][1] < odds[SV.fold("Grandidierite")][1], odds.get(SV.fold("Alexandrite")))

print("\n-- the game's name for a commodity --")
check("what the journal writes for methanol is the commodity on the list",
      SV.canonical("$methanolmonohydratecrystals_name;") == "Methanol Monohydrate Crystals"
      and SV.known_commodity("methanolmonohydratecrystals") == "Methanol Monohydrate Crystals",
      SV.canonical("$methanolmonohydratecrystals_name;"))
check("so it is priced and has its bodies", SV.published_price("methanolmonohydratecrystals") > 0
      and set(SV.bodies_for("Methanol Monohydrate Crystals")) == {RICE, ICY})
check("a find saved under the shorter name is still the same commodity",
      SV.canonical("Methanol Crystals") == "Methanol Monohydrate Crystals"
      and SV.published_price("Methanol Crystals") == SV.published_price("Methanol Monohydrate Crystals")
      and SV.on_body("Methanol Crystals", ICY) and not SV.on_body("Methanol Crystals", HMC))
check("and the diamonds the market spells differently still are", SV.published_price("lowtemperaturediamond") > 0)

print("\n-- wording --")
guide = open(os.path.join(REPO, "docs", "GUIDE.md"), encoding="utf-8").read()
check("COLLECT RIG is not described as two minutes of work", "worked for two minutes" not in guide)
check("the guide says green is not full", "65 per cent" in guide and "not a sign" in guide.lower())
check("the guide says a location's list can be read from space",
      "drop out of supercruise anywhere in the system" in guide)
check("and that a leftover in the refinery can stop the next commodity",
      "still in\n    the refinery, and dump it" in guide.replace("\r\n", "\n"))
src = open(os.path.join(REPO, "edsmt.py"), encoding="utf-8").read()
check("the rig distance tip names the game's 4 km warning",
      "The game warns at 4 km and destroys a rig at 5 km" in src)
check("no comment claims rigs leave Contacts at 2.9 km", "2.9 km" not in src)

print("\n-- the top patch's usual radius (row 678) --")
import planview as PV  # noqa: E402
check("the usual radius is 1,750 m", PV.GOLDEN_RADIUS_M == 1750.0, PV.GOLDEN_RADIUS_M)
check("it is inside the range a commander may set",
      PV.GOLDEN_RADIUS_MIN_M < PV.GOLDEN_RADIUS_M < PV.GOLDEN_RADIUS_MAX_M)
check("no radius given, or junk, is the usual one",
      PV.golden_radius(None) == 1750.0 and PV.golden_radius("x") == 1750.0)
check("a new install starts on it", '"golden_radius_m": 1750,' in src)
check("and the setting's tip names it", "1,750 is the usual." in src and "1,250 is the usual" not in src)
check("the rig bars are unchanged", (PV.GOLDEN_RIGS, PV.GOLDEN_RIGS_FALLBACK) == (5, 4))

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
