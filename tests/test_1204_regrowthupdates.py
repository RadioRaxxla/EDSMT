"""1.204: a deposit back across a game update says nothing about regrowth.

    python tests/test_1204_regrowthupdates.py
"""
import os
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-regrowthupdates-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

import regrowth as RG    # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


def back(days, on, looked=""):
    return {"commodity": "Iridium", "amount": "",
            "notes": "Regrown (depleted %d d%s) %s 12:00" % (days, looked, on)}


UPDATE = RG.when_of(RG.GAME_UPDATES[-1])

print("\n-- returns --")
clean = [back(18, "20/11/2026"), back(24, "25/11/2026"), back(30, "28/11/2026")]
got = RG.own_measure(clean)
check("three between updates make a figure",
      got == {"count": 3, "low": 18, "high": 30, "days": 24}, got)
got = RG.own_measure(clean + [back(2, "10/12/2026")])
check("one back two days on, across an update, is left out", got and got["low"] == 18, got)
got = RG.own_measure(clean + [back(2, "14/12/2026")])
check("one worked out and back after it counts", got and got["low"] == 2, got)
check("two clean and one across make no figure",
      RG.own_measure(clean[:2] + [back(10, "15/12/2026")]) is None)
check("a part day that could reach back over it is left out",
      RG.own_measure(clean[:2] + [back(5, "14/12/2026")]) is None)
check("the refined wording is held to the same rule",
      RG.own_measure(clean[:2] + [{"commodity": "Iridium", "notes":
          "Regrown - the first tonne refined (worked out 6 d ago) 12/12/2026 10:00"}]) is None)
both = dict(clean[0])
both["notes"] += "\nRegrown (depleted 3 d) 11/12/2026 10:00"
got = RG.own_measure([both] + clean[1:])
check("a deposit back twice keeps the clean one", got and got["count"] == 3, got)

print("\n-- one still worked out --")
empty = {"commodity": "Iridium", "amount": "Depleted", "notes": "",
         "depleted_at": RG.stamp(UPDATE - 10 * RG.DAY),
         "rechecks": "%s;%s" % (RG.stamp(UPDATE - 2 * RG.DAY), RG.stamp(UPDATE + 9 * RG.DAY))}
got = RG.own_measure(clean + [empty])
check("only the look before the update bounds it", got and got.get("empty") == 8, got)
check("its card still counts every day", RG.standing(empty, UPDATE + 9 * RG.DAY)["age_days"] == 19)

print("\n-- the list --")
check("every update reads as a date", all(RG.when_of(x) for x in RG.GAME_UPDATES))
check("in order", list(RG.GAME_UPDATES) == sorted(RG.GAME_UPDATES))
check("an update at either end is not between",
      not RG.spans_update(UPDATE, UPDATE + 9) and not RG.spans_update(UPDATE - 9, UPDATE))

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
