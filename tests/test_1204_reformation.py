"""1.204: the regrowth wait is said to be a guess until it has been measured.

REFORMATION_MEASURED stays False until the time a deposit takes to come
back has been measured from recorded sessions; the card says so meanwhile.

    python tests/test_1204_reformation.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)

import regrowth as RG  # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


BASE = 1_700_000_000.0
row = {"amount": "Depleted", "depleted_at": RG.stamp(BASE), "rechecks": ""}
DAY = RG.DAY

check("the flag exists and is off", getattr(RG, "REFORMATION_MEASURED", None) is False)
info = RG.standing(row, BASE + 14 * DAY + 60)
check("a fortnight on, due a look, and said to be an estimate", info["due"] and info["estimate"], info)
check("the card says the wait is not measured", RG.ESTIMATE_TEXT in RG.card_lines(row, BASE + 14 * DAY + 60))
check("the days are unchanged while unmeasured", RG.hold_days() == RG.HOLD_DAYS)
check("a community figure is not an estimate", not RG.standing(row, BASE + 5 * DAY, 3.0)["estimate"])
check("an intact deposit has no estimate line", RG.card_lines({"amount": "Low"}) == [])

RG.REFORMATION_MEASURED, RG.MEASURED_HOLD_DAYS = True, 21
try:
    check("measured: the measured days are the wait", RG.hold_days() == 21.0)
    check("measured: day 14 is not yet due", not RG.standing(row, BASE + 14 * DAY + 60)["due"])
    check("measured: day 21 is due and not an estimate",
          RG.standing(row, BASE + 21 * DAY + 60)["due"] and not RG.standing(row, BASE + 21 * DAY + 60)["estimate"])
    check("measured: the card has no estimate line", RG.card_lines(row, BASE + 21 * DAY + 60) == ["depleted 21 days - recheck due"],
          RG.card_lines(row, BASE + 21 * DAY + 60))
finally:
    RG.REFORMATION_MEASURED, RG.MEASURED_HOLD_DAYS = False, None

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
