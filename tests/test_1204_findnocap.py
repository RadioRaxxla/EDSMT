"""1.204: no list in Find stops at a fixed number of rows.

Where to land listed only the nearest 400 remembered bodies, and the
Powerplay table only its first 400 rows. Both tables draw only the rows on
screen or a page at a time, so every row in hand is now listed.

    python tests/test_1204_findnocap.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-findnocap-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

import finder as FD       # noqa: E402
import edsmt as APP       # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


MANY = 1500

print("\n-- Where to land: bodies the journals remember --")


class Owner:
    def remembered_bodies(self, spec):
        return [FD.body_row("System %04d" % n, "System %04d 1" % n, {}, {},
                            False, "journal", (float(n), 0.0, 0.0), (0.0, 0.0, 0.0))
                for n in range(MANY)]


class Window:
    app = Owner()


class Bar:
    narrow_far = APP.BodyFilterBar.narrow_far

    def __init__(self):
        self.window, self.said, self.counts = Window(), None, {}

    def spec(self):
        return dict(FD.DEFAULT_BODY, scope="all")

    def report(self, shown, total, spec=None, note=""):
        self.said = (shown, total, note)


bar = Bar()
rows = bar.narrow_far()
check("every remembered body is listed", len(rows) == MANY, len(rows))
check("nearest first still", rows[0]["system"] == "System 0000" and rows[-1]["system"] == "System %04d" % (MANY - 1),
      (rows[0]["system"], rows[-1]["system"]))
check("the count said is the count listed", bar.said[0] == len(rows), bar.said)
check("nothing says the list was cut", not bar.said[2], bar.said)

print("\n-- the Powerplay table --")


class Paged:
    listed = APP.PagedTable.listed

    def ordered(self):
        return [("row %d" % n,) for n in range(MANY)]


check("every row can be paged through", len(Paged().listed()) == MANY, len(Paged().listed()))

print("\n-- no fixed number left behind --")
check("finder has no row limit for bodies", not hasattr(FD, "BODY_ROW_CAP"))
check("the Powerplay table has no row limit", not hasattr(APP, "POWER_ROW_CAP"))

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
