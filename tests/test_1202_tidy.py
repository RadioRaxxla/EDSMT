"""1.202: Tidy my finds - your own doubles, merged into one.

The map holds several copies of one spot from before the server learnt that one
spot is one deposit, and a PC can hold two records of it. Tidy lists the same
commodity on one spot (the map's own distance, not a fixed number of metres), in
your records or on the map under your name, and merges each set into one with one
press: the earliest date kept, the newest amount, density and rigs kept, tonnes not
counted twice; the spares leave your records and, through the new route, the map,
and the one find goes up again afterwards.

    xvfb-run -a -s "-screen 0 1920x1200x24" python3.12 tests/test_1202_tidy.py
"""
import faulthandler
import json
import os
import sys
import tempfile

faulthandler.dump_traceback_later(300, exit=True)
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-tidy1202-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["XDG_DATA_HOME"] = os.path.join(TMP, "xdg")
os.environ["HOME"] = TMP

import mapremoval as MR   # noqa: E402
import ownfinds as OF     # noqa: E402
import survey as SV       # noqa: E402
import tidyfinds as TF    # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


RADIUS = 6000000.0
M = 180.0 / (3.141592653589793 * RADIUS)
SYSTEM, BODY = "Raxxla System", "Raxxla System 3 a"
LAT, LON = -37.938698, -143.444717
ME = "Raxxla One"


def rec(ident, dlat=0.0, commodity="Monazite", **more):
    row = {"id": ident, "system": SYSTEM, "body": BODY, "location": "3", "commodity": commodity,
           "rigs": "", "density": "", "amount": "", "lat": "%.6f" % (LAT + dlat), "lon": "%.6f" % LON,
           "status": "reported", "recorded": "2026-11-01T10:00:00Z", "cmdr": ME, "notes": "",
           "mined": "", "cycles": "", "depleted_at": "", "rechecks": "", "mined_at": "", "checked_at": ""}
    row.update(more)
    return row


def mrow(n, dlat=0.0, commodity="Monazite", cmdr=ME, **more):
    row = {"id": "shared-%d" % n, "system": SYSTEM, "body": BODY, "location": "3",
           "commodity": commodity, "rigs": "4", "amount": "High", "density": "Medium",
           "lat": "%.6f" % (LAT + dlat), "lon": "%.6f" % LON, "notes": "", "cmdr": cmdr,
           "status": "reported", "shared": True, "when": "2026-11-20T10:00:00+00:00",
           "created": "2026-10-03T19:41:07+00:00", "worked_out_days": None}
    row.update(more)
    return row


print("== which are doubles ==")
check("one record with its one copy on the map is not a double", TF.find_sets([rec("a")], [mrow(1)], ME) == [])
check("one record alone is not", TF.find_sets([rec("a")], [], ME) == [])
sets = TF.find_sets([rec("a"), rec("b", dlat=60 * M)], [], ME)
check("two records 60 m apart (one spot, on a 6000 km body) are one set", len(sets) == 1 and len(sets[0]["records"]) == 2, sets)
check("two records 400 m apart are not", TF.find_sets([rec("a"), rec("b", dlat=400 * M)], [], ME) == [])
check("another commodity on the spot is not", TF.find_sets([rec("a"), rec("b", commodity="Gold")], [], ME) == [])
check("another body is not", TF.find_sets([rec("a"), rec("b", body="Raxxla System 3 c")], [], ME) == [])
sets = TF.find_sets([rec("a")], [mrow(1), mrow(2, dlat=30 * M)], ME)
check("a record and two copies of it on the map are a set", len(sets) == 1 and len(sets[0]["maps"]) == 2, sets)
check("another commander's copies are not mine to tidy",
      TF.find_sets([rec("a")], [mrow(1, cmdr="Raxxla Two"), mrow(2, cmdr="Raxxla Two")], ME) == [])
check("two on the map and none in your records are a set, to be created", TF.find_sets([], [mrow(1), mrow(2)], ME)[0]["create"])
check("a chain of three, each one spot from the next, is one set",
      len(TF.find_sets([rec("a"), rec("b", dlat=90 * M), rec("c", dlat=180 * M)], [], ME)) == 1)
check("with no position there is nothing to compare", TF.find_sets([rec("a", lat=""), rec("b", lat="")], [], ME) == [])

print("== what a set is merged into ==")
older = rec("a", recorded="2026-10-03T09:00:00Z", rigs="2", density="Low", amount="High",
            cycles="2026-10-10=60;2026-11-02=48", mined="Monazite:10", mined_at="2026-10-05T00:00:00Z",
            notes="Found it", location="3")
newer = rec("b", dlat=30 * M, recorded="2026-11-25T09:00:00Z", rigs="6", density="High", amount="Medium",
            cycles="2026-11-02=48;2026-11-20=52", mined="Monazite:7", mined_at="2026-11-26T00:00:00Z",
            checked_at="2026-11-26T09:00:00Z", notes="Back again", location="5")
sets = TF.find_sets([older, newer], [], ME)
one = sets[0]
merged = one["merged"]
check("the first record is the one kept, with its id and its signal", merged["id"] == "a" and merged["location"] == "3"
      and one["keep_id"] == "a" and one["drop_ids"] == ["b"], (merged["id"], one["drop_ids"]))
check("earliest date kept", merged["recorded"] == "2026-10-03T09:00:00Z", merged["recorded"])
check("newest amount, density and rigs", (merged["amount"], merged["density"], merged["rigs"]) == ("Medium", "High", "6"),
      (merged["amount"], merged["density"], merged["rigs"]))
check("a day worked out is counted once (the larger), the rest are kept", merged["cycles"] == "2026-10-10=60;2026-11-02=48;2026-11-20=52",
      merged["cycles"])
check("tonnes refined since are added once each", merged["mined"] == "Monazite:17", merged["mined"])
check("the last look and last tonne are the latest", merged["checked_at"] == "2026-11-26T09:00:00Z"
      and merged["mined_at"] == "2026-11-26T00:00:00Z")
check("both notes are kept", "Found it" in merged["notes"] and "Back again" in merged["notes"], merged["notes"])
copy_a = rec("a", mined="Monazite:10", mined_at="2026-10-05T00:00:00Z")
copy_b = rec("b", dlat=10 * M, mined="Monazite:10", mined_at="2026-10-05T00:00:00Z")
check("a tally copied from one run is one tally, not two",
      TF.find_sets([copy_a, copy_b], [], ME)[0]["merged"]["mined"] == "Monazite:10")
blank = rec("b", dlat=10 * M, recorded="2026-12-01T00:00:00Z")
check("a newer record that never read the density does not wipe an older reading",
      TF.find_sets([rec("a", density="High", rigs="5"), blank], [], ME)[0]["merged"]["density"] == "High"
      and TF.find_sets([rec("a", density="High", rigs="5"), blank], [], ME)[0]["merged"]["rigs"] == "5")
mixed = TF.find_sets([rec("b", recorded="2026-11-25T09:00:00Z")], [mrow(1), mrow(2, dlat=20 * M)], ME)[0]
check("the map's older copy gives the date; your record stays the one kept",
      mixed["merged"]["id"] == "b" and mixed["merged"]["recorded"].startswith("2026-10-03"), mixed["merged"])
check("and every map position is to be asked off", len(mixed["points"]) == 2, mixed["points"])
depleted = TF.find_sets([rec("a", amount="Depleted", depleted_at="2026-11-10T00:00:00Z"),
                         rec("b", dlat=10 * M, amount="Depleted", depleted_at="2026-11-05T00:00:00Z")], [], ME)[0]["merged"]
check("worked out: the first date it was", depleted["depleted_at"] == "2026-11-05T00:00:00Z", depleted["depleted_at"])
check("the window's words say what it is and what it leaves",
      TF.set_line(one) == "Monazite at Raxxla System 3 a - 2 in your records"
      and TF.after_line(one).startswith("One find, dated 2026-10-03; 1 spare copy leaves your records"),
      (TF.set_line(one), TF.after_line(one)))

print("== in the app ==")
try:
    import edsmt as A
except Exception as exc:   # noqa: BLE001
    print("  FAIL  the app did not load: %s" % exc)
    sys.exit(1)


class Thing:
    def __init__(self, **kw):
        self.__dict__.update(kw)


class Community:
    ready = can_read = True
    can_verify = False

    def __init__(self):
        self.calls = []

    def own_remove(self, cmdr, system, planet, commodity, lat, lon):
        self.calls.append(("own_remove", cmdr, system, planet, commodity, float(lat), float(lon)))
        return True

    def upload(self, cmdr, rows):
        self.calls.append(("upload", cmdr, len(rows), rows[0].get("type")))
        return True


def new_app():
    app = A.EDSMT.__new__(A.EDSMT)
    app.settings = dict(A.DEFAULT_SETTINGS)
    app.lines = []
    app.say = lambda text, *a, **kw: app.lines.append(text)
    app.trouble = lambda *a, **kw: app.lines.append("TROUBLE %s %s" % a[:2])
    app.here = lambda: (SYSTEM, BODY)
    app.game = Thing(has_position=False, radius_m=RADIUS, cmdr=ME)
    app.watcher = Thing(cmdr=ME)
    app.community = Community()
    folder = tempfile.mkdtemp(prefix="store-", dir=TMP)
    app.store = SV.Survey(folder)
    app.map_removals = MR.Queue(folder)
    app._map_removal_said = False
    app._map_removal_try = 0.0
    app.shared = {}
    app.selected = None
    for name in ("refresh_locations", "refresh_deposits", "redraw"):
        setattr(app, name, lambda *a, **kw: None)
    app.on_pick = lambda row: None
    app.galactic_position = lambda: {}
    return app


def put(app, **more):
    base = {"system": SYSTEM, "body": BODY, "location": "3", "commodity": "Monazite", "cmdr": ME,
            "lat": "%.6f" % LAT, "lon": "%.6f" % LON, "rigs": "", "density": "", "amount": ""}
    base.update(more)
    return app.store.add_deposit(**base)


app = new_app()
first = put(app, recorded="2026-10-03T09:00:00Z", rigs="2", density="Low", amount="High")
second = put(app, lat="%.6f" % (LAT + 30 * M), recorded="2026-11-25T09:00:00Z", rigs="6", density="High", amount="Medium",
             mined="Monazite:5")
third = put(app, commodity="Gold", recorded="2026-11-01T00:00:00Z")
app.shared[(SYSTEM.lower(), BODY.lower())] = {"at": 0, "rows": [mrow(1), mrow(2, dlat=60 * M), mrow(3, cmdr="Raxxla Two")]}
sets = app.tidy_sets()
check("the app finds the one set: two records and the map's two copies of them",
      len(sets) == 1 and len(sets[0]["records"]) == 2 and len(sets[0]["maps"]) == 2, sets)
check("Gold alone and another commander's copy are not in it", all(d["commodity"] == "Monazite" for d in sets[0]["records"]))
done = app.tidy_all()
left = app.store.at(SYSTEM, BODY)
mon = [d for d in left if d["commodity"] == "Monazite"]
check("one Monazite is left in the records, and the Gold", len(mon) == 1 and len(left) == 2, [d["commodity"] for d in left])
check("it is the first, dated 3 October, with the newest reading",
      mon[0]["id"] == first["id"] and mon[0]["recorded"] == "2026-10-03T09:00:00Z"
      and (mon[0]["amount"], mon[0]["density"], mon[0]["rigs"]) == ("Medium", "High", "6") and mon[0]["mined"] == "Monazite:5", mon[0])
check("it is on file", [d for d in SV.Survey(app.store.folder).deposits if d["commodity"] == "Monazite"][0]["rigs"] == "6")
asked = [c for c in app.community.calls if c[0] == "own_remove"]
check("the map is asked to take its copies off, under his name", len(asked) == 1 and asked[0][1:5] == (ME, SYSTEM, BODY, "Monazite"),
      app.community.calls)
check("and says what it did", done == 1 and app.lines[-1].startswith("Tidied 1 set of doubles into 1 find: 1 spare copy removed"), app.lines)
app.own_removed(True, json.dumps({"ok": True, "removed": 3}))
check("then the one find goes up again, once", [c for c in app.community.calls if c[0] == "upload"] == [("upload", ME, 1, "Monazite")],
      app.community.calls)
check("the map's copies, and the spare's place, are not brought back", OF.LetGo(app.settings).has(mrow(2, dlat=30 * M), RADIUS))
check("nothing is left to tidy", app.tidy_sets() == [], app.tidy_sets())
again = app.tidy_all()
check("pressing it again says there is nothing to tidy", again == 0 and "Nothing to tidy" in app.lines[-1], app.lines[-1])

print("-- map-only doubles --")
only = new_app()
only.shared[(SYSTEM.lower(), BODY.lower())] = {"at": 0, "rows": [mrow(1), mrow(2, dlat=20 * M)]}
only.tidy_all()
made = only.store.at(SYSTEM, BODY)
check("two copies on the map and none in the records become one record, dated 3 October",
      len(made) == 1 and made[0]["recorded"].startswith("2026-10-03"), made)
check("and the map is asked to take them off", [c for c in only.community.calls if c[0] == "own_remove"])

print("-- offline: the removal is kept, and the one find waits for it --")
off = new_app()
off.community.ready = False
put(off, recorded="2026-10-03T09:00:00Z")
put(off, lat="%.6f" % (LAT + 10 * M), recorded="2026-11-01T09:00:00Z")
off.tidy_all()
check("the request is kept, with the find to put back", off.map_removals.count >= 1
      and any(e.get("reshare") for e in off.map_removals.entries), off.map_removals.entries)
check("nothing went up meanwhile", not [c for c in off.community.calls if c[0] == "upload"])
check("the keeper's request is last", off.map_removals.entries[-1].get("reshare"))

print("-- the window --")
import customtkinter as ctk   # noqa: E402


class Root(ctk.CTk):
    def __init__(self, sets, apply):
        super().__init__()
        self._sets, self._apply = sets, apply
        self.merged = []

    def tidy_sets(self):
        return list(self._sets)

    def tidy_all(self, sets=None):
        self.merged.append(len(sets))
        self._sets = []
        return len(sets)


try:
    root = Root(TF.find_sets([older, newer], [], ME), None)
    window = A.TidyWindow(root)
    root.update()
    check("it lists the set in words", window.row_texts() and window.row_texts()[0].startswith("Monazite at Raxxla System 3 a"),
          window.row_texts())
    check("with a Merge button", window.button_texts() == ["Merge"], window.button_texts())
    window.merge(0)
    root.update()
    check("one press merges that set", root.merged == [1], root.merged)
    check("and the list says there are none left", window.row_texts() == ["No doubles among your finds."], window.row_texts())
    window.destroy()
    root.destroy()
except Exception as exc:   # noqa: BLE001
    check("the window opens", False, repr(exc))

print("-- where it is --")
src = open(os.path.join(REPO, "edsmt.py"), encoding="utf-8").read()
check("a button in My sites", "Tidy my finds" in src and "self.tidy_button" in src)
check("and under Help", '"Tidy my finds - merge doubles"' in src)

print("== the build takes the new modules ==")
for _spec in ("EDSMT.spec", "EDSMT-onefile.spec"):
    _text = open(os.path.join(REPO, "build", _spec), encoding="utf-8").read()
    for _module in ("tidyfinds", "mapremoval"):
        check("%s names %s" % (_spec, _module), '"%s"' % _module in _text)
    # Every module the app is made of, not only the two above: a new one
    # left out of a spec file is found here, not in a build that will not
    # start. The X11 key reader is only ever loaded on Linux.
    _left_out = sorted(
        _name[:-3] for _name in os.listdir(REPO)
        if _name.endswith(".py") and _name != "edsmt.py"
        and '"%s"' % _name[:-3] not in _text
        and not (_spec == "EDSMT.spec" and _name == "x11keys.py"))
    check("%s names every module of the app" % _spec, not _left_out,
          ", ".join(_left_out))

print("FAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
