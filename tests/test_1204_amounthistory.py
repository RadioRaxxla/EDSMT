"""1.204: a deposit keeps a dated line for each change of its Amount.

Each look that finds a different Amount adds "Amount Minor (was Major)" and
the date to the deposit's notes, so what was there on each visit can be read
back. Marking it mined already adds a dated line, so no second one is added.

    python tests/test_1204_amounthistory.py
"""
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)

import survey as SV    # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


WHEN = time.strptime("2026-12-22 14:05", "%Y-%m-%d %H:%M")

print("\n-- a changed Amount --")
got = SV.amount_history({"amount": "Major", "notes": ""}, {"amount": "Minor"}, WHEN)
check("the line names the new and the old Amount, with the date",
      got == "Amount Minor (was Major) 22/12/2026 14:05", got)
got = SV.amount_history({"amount": "Major", "notes": "by the ridge"},
                        {"amount": "Minor", "notes": "by the ridge"}, WHEN)
check("it is added under the commander's own notes",
      got == "by the ridge\nAmount Minor (was Major) 22/12/2026 14:05", got)
got = SV.amount_history({"amount": "Major", "notes": "old"},
                        {"amount": "Minor", "notes": "new words"}, WHEN)
check("notes typed in the same edit are kept",
      got == "new words\nAmount Minor (was Major) 22/12/2026 14:05", got)
check("the line counts as the app's, not the commander's own note",
      not SV.own_note(SV.amount_history({"amount": "Major"}, {"amount": "Minor"}, WHEN)))
got = SV.amount_history({"amount": ""}, {"amount": "Major"}, WHEN)
check("an Amount set for the first time says it was not set", "(was not set)" in got, got)
first = SV.amount_history({"amount": "Major", "notes": ""}, {"amount": "Minor"}, WHEN)
second = SV.amount_history({"amount": "Minor", "notes": first}, {"amount": "Trace"}, WHEN)
check("a second change adds a second line", len(second.splitlines()) == 2
      and second.splitlines()[1].startswith("Amount Trace (was Minor)"), second)

print("\n-- nothing to add --")
check("the same Amount adds nothing",
      SV.amount_history({"amount": "Major"}, {"amount": "major "}) is None)
check("an edit that does not touch the Amount adds nothing",
      SV.amount_history({"amount": "Major"}, {"rigs": "3"}) is None)
mined = {"amount": "Depleted", "notes": SV.stamp_note("by the ridge", "Mined", WHEN)}
check("marking it mined already dates the change",
      SV.amount_history({"amount": "Major", "notes": "by the ridge"}, mined) is None)
check("nonsense adds nothing", SV.amount_history(None, None) is None)

print("\n-- the app --")
with open(os.path.join(REPO, "edsmt.py"), "r", encoding="utf-8") as handle:
    APP = handle.read()
body = APP.split("def deposit_edited(self, deposit_id, changes, tonnes=None):", 1)[1] \
    .split("\n    def ", 1)[0]
check("an edit is given its Amount line before it is saved",
      "SV.amount_history(was, changes)" in body
      and body.index("SV.amount_history") < body.index("self.store.update_deposit"))

print("\nFAILURES: %d" % len(fails))
for label in fails:
    print("  - " + label)
sys.exit(1 if fails else 0)
