"""1.204: a shared find shows the map's estimate of the tonnes left.

The community map may send tonnes_left with a find. Find's Deposits search
gets a "Left (map)" column when any row has an estimate, and a shared find's
details get one line. A map that sends nothing changes nothing, and the
commander's own figure comes first.

    python tests/test_1204_mapleft.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-mapleft-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


try:
    import mapleft as ML
except ImportError:
    ML = None
check("there is a module for the map's estimate", ML is not None)
if ML is None:
    print("\nFAILURES: %d" % len(fails))
    sys.exit(1)

GOOD = {"measured": True, "low": 120, "high": 180, "samples": 7, "words": "about 120 to 180 t"}
NONE = {"measured": False, "low": None, "high": None, "samples": 2, "words": "not enough data"}

print("\n-- the words --")
check("a range, in plain words", ML.words(GOOD) == "about 120 to 180 t", ML.words(GOOD))
check("one figure is not a range", ML.words(dict(GOOD, low=180)) == "about 180 t")
check("not measured says nothing", ML.words(NONE) == "")
for odd in (None, {}, "about 5 t", dict(GOOD, measured="yes"), dict(GOOD, low=None),
            dict(GOOD, low=200), dict(GOOD, low=-1), dict(GOOD, low=0, high=0),
            dict(GOOD, high=True)):
    check("nothing for %r" % (odd,), ML.words(odd) == "")

print("\n-- the detail line --")
base = ["density: High", "tonnes held: not measured yet"]
deposit = {"amount": "High", "tonnes_left": GOOD}
said = ML.add_line(base, deposit)
check("one line is added, in place of not measured",
      said == ["density: High", "The map estimates about 120 to 180 t left"], said)
for label, dep in (("an older map", {"amount": "High"}), ("not enough data", {"tonnes_left": NONE}),
                   ("a worked-out find", dict(deposit, amount="Depleted"))):
    check("%s changes nothing" % label, ML.add_line(base, dep) == base)
for own in ("left: about 30t", "est. left: 30-40t"):
    check("your own '%s' comes first" % own, ML.add_line([own], deposit) == [own])

print("\n-- the column --")
HEADS = ["System", "Density", "Found by"]


def plain(row):
    return [(row["system"], None), ("-", None), ("x", None)]


old = [{"system": "Ega"}, {"system": "Sol", "tonnes_left": NONE}]
headers, build = ML.column(HEADS, plain, old, lambda row: False)
check("no estimate anywhere, no column", headers == HEADS and build is plain, headers)
rows = old + [{"system": "Wolf", "tonnes_left": GOOD}]
headers, build = ML.column(HEADS, plain, rows, lambda row: False)
check("the column sits after Density",
      headers == ["System", "Density", "Left (map)", "Found by"], headers)
cells = [build(r)[2] for r in rows]
check("a dash where there is nothing, never 'not enough data'",
      [c[0] for c in cells] == ["-", "-", "about 120 to 180 t"], cells)
check("it sorts as a number", cells[2][2] == 150.0 and cells[0][2] < 0, cells)
check("a hidden row shows a dash", ML.column(HEADS, plain, rows, lambda r: True)[1](rows[2])[2][0] == "-")

print("\n-- in the app --")
import edsmt as APP       # noqa: E402

FOUND = {"id": 1, "system": "Ega", "planet": "Ega 1", "spot": "1", "type": "Monazite",
         "rigs": 6, "lat": 10.0, "lon": 20.0, "uploader": "Jameson", "tonnes_left": GOOD}
OWN = {"id": "a", "system": "Ega", "body": "Ega 1", "location": "1", "commodity": "Monazite",
       "rigs": "6", "lat": "10.0", "lon": "20.0", "amount": "High",
       "mined": "Monazite:40", "cycles": "2026-09-20=100"}


class Store:
    def __init__(self, rows):
        self.deposits = rows

    def at(self, *_where):
        return self.deposits


class Crowd:
    tonnes = None


class FakeApp:
    def __init__(self, rows, name):
        self.store, self.name = Store(rows), name

    def my_name(self):
        return self.name

    def body_radius(self, *_where):
        return 1e6

    def crowd_figures(self):
        return Crowd


class Window:
    def __init__(self, rows, name="Jameson"):
        self.app = FakeApp(rows, name)


hidden = getattr(APP.FindWindow, "_no_map_left", None)
check("Find decides which rows show a dash", hidden is not None)
if hidden:
    check("your own figure comes first", hidden(Window([OWN]), FOUND) is True)
    check("another commander's find shows the map's", hidden(Window([OWN], "Other"), FOUND) is False)
    check("yours with no figure of your own shows the map's",
          hidden(Window([dict(OWN, cycles="", mined="")]), FOUND) is False)
    check("a worked-out find shows a dash", hidden(Window([]), dict(FOUND, worked_out=True)) is True)

with open(os.path.join(REPO, "edsmt.py"), encoding="utf-8") as handle:
    source = handle.read()
check("the search draws the column", "ML.column(" in source)
check("a shared find keeps the field", '"tonnes_left": item.get("tonnes_left")' in source)
check("its details get the line", "ML.add_line(lines, deposit)" in source)
for spec in ("EDSMT.spec", "EDSMT-onefile.spec"):
    with open(os.path.join(REPO, "build", spec), encoding="utf-8") as handle:
        check("%s builds it in" % spec, '"mapleft"' in handle.read())
with open(os.path.join(REPO, "CHANGELOG.md"), encoding="utf-8") as handle:
    check("the changelog says so", "Left (map)" in handle.read())

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
