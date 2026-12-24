"""1.204: both ends of how long your own deposits took to come back.

A look that found one still empty is the least it can have taken, the day it
was found full is the most. Both are kept and said as a range.

    python tests/test_1204_regrowthbounds.py
"""
import os
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-regrowthbounds-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

import crowd as CR       # noqa: E402
import regrowth as RG    # noqa: E402

RG.GAME_UPDATES = ()     # today's date must not matter here: test_1204_regrowthupdates.py
import survey as SV      # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


NOW = time.time()


def row(days, looks=(), commodity="Iridium", **more):
    """A deposit marked worked out `days` ago, with looks that found it still
    empty that many days after."""
    out = {key: "" for key in SV.DEPOSIT_FIELDS}
    first = NOW - days * RG.DAY - 60
    out.update(commodity=commodity, amount="Depleted", depleted_at=RG.stamp(first),
               rechecks=";".join(RG.stamp(first + at * RG.DAY + 30) for at in looks))
    out.update(more)
    return out


def back(days, looks=(), commodity="Iridium", how="button"):
    out = row(days, looks, commodity)
    if how == "refined":
        out["mined"] = SV.pack_counts({commodity: 1})
    change = RG.set_active_changes if how == "button" else RG.first_tonne_changes
    out.update(change(out, NOW))
    return out


print("\n-- the last look is kept when it comes back --")
got = back(22, looks=(14, 17))
check("REGROWN keeps the last look", "(depleted 22 d, still empty at 17 d)" in got["notes"], got["notes"])
got = back(22, looks=(15,), how="refined")
check("so does the first tonne", "(worked out 22 d ago, still empty at 15 d)" in got["notes"], got["notes"])
check("no look, nothing added", "(depleted 22 d)" in back(22)["notes"])

print("\n-- both ends --")
rows = [back(18), back(24, looks=(15,)), back(30, how="refined")]
got = RG.own_measure(rows)
check("the longest still empty and the soonest full", got and got.get("empty") == 15 and got["low"] == 18, got)
check("the figure is inside them", got and got["days"] == 18, got)
old = back(24)
old["notes"] = ("Mined 01/11/2026 10:00\nRechecked: still depleted at 16 days 17/11/2026 10:00\n"
                "Regrown (depleted 24 d) 25/11/2026 10:00")
got = RG.own_measure([back(18), old, back(30)])
check("a look written before this counts too", got and got.get("empty") == 16, got)
stale = back(20)
stale["notes"] = ("Rechecked: still depleted at 19 days 17/10/2026 10:00\n"
                  "Amount Low (was Depleted) 20/10/2026 10:00\n"
                  "Regrown (depleted 20 d) 25/11/2026 10:00")
check("a mark lifted by hand does not carry its looks on",
      "empty" not in RG.own_measure([stale, back(30), back(31)]),
      RG.own_measure([stale, back(30), back(31)]))
got = RG.own_measure([back(18), back(24), back(30), row(17, looks=(17,))])
check("one still empty now counts for the lower end",
      got and got.get("empty") == 17 and got["count"] == 3 and got["days"] == 18, got)
got = RG.own_measure([back(18), back(24), back(30), row(40, looks=(25,))])
check("when they differ the middle stands", got and got["empty"] == 25 and got["days"] == 24, got)
got = RG.own_measure([back(18), back(24), back(30), row(40, looks=(25,), mined=SV.pack_counts({"Iridium": 2}))])
check("one refined at is not still empty", got and "empty" not in got, got)
mixed = [back(18), back(24), back(30), row(17, looks=(17,), commodity="Platinum")]
check("a commodity with its own keeps to its own", "empty" not in RG.own_measure(mixed, "Iridium"))
check("looks alone are not a figure", RG.own_measure([row(20, looks=(15,))] * 4) is None)

print("\n-- the card says the range --")
crowd = CR.Crowd()
spent = {"commodity": "Iridium", "amount": "Depleted", "depleted_at": RG.stamp(NOW - 3 * RG.DAY)}
for label, records, want in (
        ("between", rows, "your records: back after 15 to 18 d (3 times)"),
        ("the same day", [back(18, looks=(18,)), back(24), back(30)],
         "your records: back after about 18 d (3 times)"),
        ("differing", [back(18), back(24), back(30), row(40, looks=(25,))],
         "your records: they vary - full by 18 d, still empty at 25 d (3 times)"),
        ("no looks", [back(18), back(24), back(30)],
         "your records: found full again after 18 to 30 d (3 times)")):
    crowd.own = lambda records=records: records
    line = crowd.expected_line(spent, NOW)
    check(label, line == want, line)

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
