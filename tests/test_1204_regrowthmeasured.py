"""1.204: how long your own deposits took to come back.

A deposit marked mined and later marked grown back leaves a dated line with
the days between. With three of those, and nothing measured from the
community's reports yet, that is what says when to look again.

    python tests/test_1204_regrowthmeasured.py
"""
import os
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-regrowthmeasured-")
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


def back(days, commodity="Iridium", how="button"):
    """A deposit marked worked out `days` ago and marked back now, through
    the same calls the app makes."""
    row = {key: "" for key in SV.DEPOSIT_FIELDS}
    row.update(commodity=commodity, amount="Depleted",
               depleted_at=RG.stamp(NOW - days * RG.DAY - 60))
    change = RG.set_active_changes if how == "button" else RG.first_tonne_changes
    row.update(change(row, NOW))
    return row


print("\n-- what the records already say --")
rows = [back(18), back(24, how="refined"), back(30)]
got = RG.own_measure(rows)
check("three seen back make a figure", got == {"count": 3, "low": 18, "high": 30, "days": 24}, got)
check("two do not", RG.own_measure(rows[:2]) is None)
check("marked and unmarked the same day is a correction",
      RG.own_measure(rows[:2] + [back(0)]) is None)
two = dict(back(20))
two["notes"] += "\nRegrown (depleted 22 d) 01/12/2026 10:00"
got = RG.own_measure([two, back(40)])
check("a deposit back twice counts twice", got and got["count"] == 3 and got["days"] == 22, got)
mixed = rows + [back(5, "Platinum"), back(6, "Platinum"), back(7, "Platinum")]
check("a commodity with three of its own uses them",
      RG.own_measure(mixed, "Platinum")["days"] == 6, RG.own_measure(mixed, "Platinum"))
check("one without them uses them all", RG.own_measure(mixed, "Gold")["count"] == 6)
check("a line you typed is not a record",
      RG.own_measure(rows[:2] + [{"notes": "I think it is back in 3 d"}]) is None)

print("\n-- when the community has not measured it --")
crowd = CR.Crowd()
check("nothing of yours, nothing", crowd.regrow_days("Iridium") is None)
crowd.own = lambda: rows
check("yours say when to look", crowd.regrow_days("Iridium") == 24, crowd.regrow_days("Iridium"))
spent = {"commodity": "Iridium", "amount": "Depleted", "depleted_at": RG.stamp(NOW - 3 * RG.DAY)}
line = crowd.expected_line(spent, NOW)
check("the card says what they were",
      line == "your records: found full again after 18 to 30 d (3 times)", line)
check("not due at sixteen days, where a fortnight was",
      not RG.standing(dict(spent, depleted_at=RG.stamp(NOW - 16 * RG.DAY)), NOW,
                      crowd.regrow_days("Iridium"))["due"])
old = dict(spent, depleted_at=RG.stamp(NOW - 25 * RG.DAY))
check("past it, may be back", crowd.expected_line(old, NOW) == RG.BACK_TEXT)

print("\n-- the community's measure comes first --")
crowd.regrowth = {"all": {"reports": 9, "measured": True, "low_days": 10, "high_days": 12}}
check("their days", crowd.regrow_days("Iridium") == 10)
check("their words", "9 reports" in crowd.expected_line(spent, NOW), crowd.expected_line(spent, NOW))

print("\n-- the app hands the records over --")
import edsmt as APP      # noqa: E402


class Stub:
    pass


stub = Stub()
stub.store = Stub()
stub.store.deposits = rows
made = APP.EDSMT.crowd_figures(stub)
check("the app's figures see your records", made.regrow_days("Iridium") == 24,
      made.regrow_days("Iridium"))

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
