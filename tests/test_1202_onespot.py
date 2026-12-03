"""1.202: one deposit is one target on the compass, the targets list and nearest.

From play, 2 December: the compass strip showed "Iridium 181m 1R" on two
lines and "Iridium 1.09km 2R" on two lines. His own find and the community
map's copy of it (or the map's own two copies) were both listed, because the
rows were joined with a 40 m test against his own finds only: the map's one-spot
distance was never used, and two map rows were never compared with each other.

Now every list takes its rows from App.near_targets, which gives one row for
finds of a commodity within the map's one-spot distance of each other: his own
before anybody else's, among equals the newest reading. Another commodity on
the spot, or the same one 300 m away, stays.

    xvfb-run -a -s "-screen 0 1920x1200x24" python3.12 tests/test_1202_onespot.py
"""
import faulthandler
import os
import sys
import tempfile

faulthandler.dump_traceback_later(300, exit=True)
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-onespot-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["XDG_DATA_HOME"] = os.path.join(TMP, "xdg")
os.environ["HOME"] = TMP

import onespot as ONE     # noqa: E402
import overlay as OV      # noqa: E402
import survey as SV       # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


try:
    import edsmt as A
except Exception as exc:   # noqa: BLE001
    print("  FAIL  the app did not load: %s" % exc)
    sys.exit(1)

R = 1200000.0
M = 180.0 / (3.141592653589793 * R)       # one metre of latitude, in degrees


class Thing:
    def __init__(self, **kw):
        self.__dict__.update(kw)


def new_app():
    app = A.EDSMT.__new__(A.EDSMT)
    app.settings = dict(A.DEFAULT_SETTINGS)
    app.watcher = Thing(cmdr="Raxxla One")
    app.store = SV.Survey(tempfile.mkdtemp(prefix="store-", dir=TMP))
    app.shared = {}
    return app


def own(app, commodity, metres, rigs="1", recorded="2026-11-01T10:00:00Z"):
    return app.store.add_deposit(system="Ega", body="Ega 1", location="1", commodity=commodity,
                                 rigs=rigs, density="High", amount="High",
                                 lat="%.6f" % (10.0 + metres * M), lon="20.000000",
                                 recorded=recorded, cmdr="Raxxla One")


def theirs(app, number, commodity, metres, rigs="2", when="2026-12-01T10:00:00+00:00", cmdr="Raxxla Two"):
    entry = app.shared.setdefault(("ega", "ega 1"), {"at": 1e12, "rows": []})
    entry["rows"].append({"id": "shared-%d" % number, "system": "Ega", "body": "Ega 1", "location": "1",
                          "commodity": commodity, "rigs": rigs, "amount": "High", "density": "High",
                          "lat": "%.6f" % (10.0 + metres * M), "lon": "20.000000", "notes": "",
                          "cmdr": cmdr, "status": "", "shared": True, "when": when})


def rows_of(app):
    return app.near_targets("Ega", "Ega 1", (10.0, 20.0), R)


def marks(rows):
    return OV.target_marks(rows, 0.0, 600)


print("== the pure function ==")
app = new_app()
a = own(app, "Iridium", 181.0, rigs="1")
theirs(app, 1, "Iridium", 195.0, rigs="2")       # 14 m from his own: one spot, but over 40 m of no rule
rows = rows_of(app)
check("his own and the map's copy 14 m away are one row", len(rows) == 1, [r["deposit"]["id"] for r in rows])
check("his own is the one kept", rows and rows[0]["deposit"]["id"] == a["id"],
      [r["deposit"]["id"] for r in rows])

print("== the compass, the targets panel and nearest ==")
check("one line on the compass", len([m for m in marks(rows) if m["commodity"] == "Iridium"]) == 1, marks(rows))
ranked = OV.Overlay.ranked(None, rows, 0.0)
check("one line in the targets panel and in nearest", len(ranked) == 1, ranked)
check("one row for the guidance and the spoken directions (stream_near)", len(app.near_targets(
    "Ega", "Ega 1", (10.0, 20.0), R)) == 1)

print("== two copies on the map, none of his own ==")
app = new_app()
theirs(app, 1, "Iridium", 1090.0, rigs="1", when="2026-11-20T10:00:00+00:00")
theirs(app, 2, "Iridium", 1100.0, rigs="2", when="2026-12-01T10:00:00+00:00")
rows = rows_of(app)
check("the map's own double is one row", len(rows) == 1, len(rows))
check("the newest reading stands for the spot", rows and rows[0]["deposit"]["rigs"] == "2", rows)
theirs(app, 3, "Iridium", 1095.0, rigs="3", when="2026-10-01T10:00:00+00:00")
check("a third, older copy changes nothing", len(rows_of(app)) == 1 and rows_of(app)[0]["deposit"]["rigs"] == "2")

print("== his own wins over a newer copy ==")
app = new_app()
mine = own(app, "Gold", 2960.0, rigs="1", recorded="2026-10-01T10:00:00Z")
theirs(app, 1, "Gold", 2962.0, rigs="4", when="2026-12-02T10:00:00+00:00")
rows = rows_of(app)
check("one row", len(rows) == 1, len(rows))
check("his own, though the other is newer", rows and rows[0]["deposit"]["id"] == mine["id"])

print("== his own, written to the map under his name, is his ==")
app = new_app()
theirs(app, 1, "Gold", 100.0, rigs="1", when="2026-11-01T10:00:00+00:00", cmdr="Raxxla Two")
theirs(app, 2, "Gold", 105.0, rigs="3", when="2026-10-01T10:00:00+00:00", cmdr="Raxxla One")
rows = rows_of(app)
check("his name on the map beats another's newer reading",
      len(rows) == 1 and rows[0]["deposit"]["cmdr"] == "Raxxla One", rows)

print("== two of his own on one spot ==")
app = new_app()
own(app, "Samarium", 2230.0, rigs="1", recorded="2026-10-01T10:00:00Z")
newer = own(app, "Samarium", 2235.0, rigs="2", recorded="2026-11-01T10:00:00Z")
rows = rows_of(app)
check("one row, the newer reading", len(rows) == 1 and rows[0]["deposit"]["id"] == newer["id"], rows)

print("== what stays ==")
app = new_app()
own(app, "Iridium", 181.0)
theirs(app, 1, "Painite", 183.0)              # another commodity on the same spot
theirs(app, 2, "Iridium", 481.0)              # 300 m apart
check("another commodity on the spot and the same one 300 m away both stay", len(rows_of(app)) == 3,
      [(r["deposit"]["commodity"], round(r["range_m"])) for r in rows_of(app)])
check("the compass lists all three", len(marks(rows_of(app))) == 3)
check("a row without a position or a deposit is passed through",
      len(ONE.one_target_each([{"deposit": {"commodity": "Gold"}}, {"x": 1}], "")) == 2)

print()
print("FAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
