"""1.204: Best patch also names a commodity found twice close together.

Two deposits of one commodity close enough to work without moving far are
worth knowing about. Two records of one spot are not two deposits. Made-up
finds.

    python tests/test_1204_doubles.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-doubles-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

import planview as PV     # noqa: E402
import edsmt as APP       # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


RADIUS = 1000000.0
DEG_M = 17453.29          # metres in a degree of latitude on this body


def find(commodity, north_m, amount="High", ident=""):
    return {"id": ident or "%s-%s" % (commodity, north_m), "commodity": commodity, "rigs": 2,
            "density": "High", "amount": amount, "lat": str(north_m / DEG_M), "lon": "0.0"}


print("\n-- what a double is --")
got = PV.doubles([find("Painite", 0), find("Painite", 180), find("Bauxite", 90)], RADIUS)
check("two of one commodity close together", [(n, c) for n, c, _m in got] == [("Painite", 2)], got)
check("with how far apart", got and abs(got[0][2] - 180) <= 2, got)
check("far apart is not one", PV.doubles([find("Painite", 0), find("Painite", 900)], RADIUS) == [])
check("two commodities are not one", PV.doubles([find("Painite", 0), find("Bauxite", 100)], RADIUS) == [])
check("two records of one spot are not one", PV.doubles([find("Painite", 0), find("painite", 20)], RADIUS) == [])
three = PV.doubles([find("Painite", 0), find("Painite", 200), find("Painite", 400)], RADIUS)
check("three in a row counts three", [(c, round(m)) for _n, c, m in three] == [(3, 400)], three)
check("no position, nothing said", PV.doubles([{"commodity": "Painite"}, {"commodity": "Painite"}], RADIUS) == [])

print("\n-- Best patch says so --")


class Store:
    def __init__(self, rows):
        self.rows = rows

    def at(self, system, body, signal):
        return self.rows


class Game:
    radius_m = RADIUS


class Plan:
    def select(self, ident):
        pass


class App:
    show_best_patch = APP.EDSMT.show_best_patch
    game, plan = Game(), Plan()

    def __init__(self, rows):
        self.store, self.said = Store(rows), []

    def here(self):
        return "Ega", "Ega 1"

    def signal(self):
        return "1"

    def on_pick(self, row):
        pass

    def say(self, text, colour=None):
        self.said.append(text)


app = App([find("Painite", 0), find("Painite", 180)])
app.show_best_patch()
check("the line names it", app.said and app.said[-1].startswith("Best patch:")
      and "Same commodity close together: 2 x Painite, 180 m." in app.said[-1], app.said)
plain = App([find("Painite", 0), find("Bauxite", 100)])
plain.show_best_patch()
check("and says nothing extra without one", "close together" not in plain.said[-1], plain.said)
spent = App([find("Painite", 0), find("Painite", 180, amount="Depleted")])
spent.show_best_patch()
check("a worked-out deposit does not count", "close together" not in spent.said[-1], spent.said)

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
