"""1.204: every find of yours on the community map comes back in one go.

Since 1.202 a find on the map under your CMDR name that this PC's records
do not hold is written back when the map answers for the body you are on:
body by body, as you visit. On a new PC that is every body, one landing at
a time.

Now the app asks the map for its finds once a run, when the game has said
who is playing, and brings back every one of yours on every body. One you
deleted stays out, one already in your records is not doubled, and where
the size of a body is not known a find close to one of yours is left for
the visit.

    xvfb-run -a -s "-screen 0 1920x1200x24" python3.12 tests/test_1204_ownsweep.py
"""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-ownsweep-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["XDG_DATA_HOME"] = os.path.join(TMP, "xdg")
os.environ["HOME"] = TMP
os.environ["EDSMT_BACKUP_DIR"] = os.path.join(TMP, "backup")
os.environ["EDSMT_DOCUMENTS_DIR"] = os.path.join(TMP, "documents")

import edonline as EDO    # noqa: E402
import ownfinds as OF     # noqa: E402
import survey as SV       # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


ME = "Made Up Miner"
A_SYS, A_BODY = "Sweep Test A", "Sweep Test A 2 b"
B_SYS, B_BODY = "Sweep Test B", "Sweep Test B 5"


def wire(n, cmdr=ME, system=A_SYS, planet=A_BODY, commodity="Monazite", lat=10.5, lon=-20.25, **more):
    """One find as the map words it."""
    item = {"id": n, "system": system, "planet": planet, "spot": "3", "type": commodity,
            "rigs": 4, "amount": "High", "density": "Medium", "lat": lat, "lon": lon,
            "uploader": cmdr, "status": "reported",
            "created": "2026-10-03T19:41:07.123456+00:00",
            "last_seen": "2026-11-20T10:00:00+00:00"}
    item.update(more)
    return item


def own(system=A_SYS, body=A_BODY, commodity="Monazite", lat="10.500000", lon="-20.250000"):
    return {"id": "d1", "system": system, "body": body, "location": "3", "commodity": commodity,
            "lat": lat, "lon": lon, "cmdr": ME}


print("== a find as the map words it ==")
row = OF.from_wire(wire(466)) if hasattr(OF, "from_wire") else None
check("becomes a row of the map", bool(row) and row["id"] == "shared-466" and row["system"] == A_SYS
      and row["body"] == A_BODY and row["commodity"] == "Monazite" and row["cmdr"] == ME
      and row["lat"] == "10.500000" and row["lon"] == "-20.250000" and row["location"] == "3", row)
if row:
    check("a worked out one says Depleted",
          OF.from_wire(wire(1, worked_out=True, days_since_worked_out=3))["amount"] == "Depleted")
    check("one with no position is nothing", OF.from_wire(wire(1, lat=None)) is None)
    check("one with no body is nothing", OF.from_wire(wire(1, planet="")) is None
          and OF.from_wire(wire(1, system="")) is None)
    check("not a find at all is nothing", OF.from_wire("x") is None and OF.from_wire(None) is None)

print("== which come back, on every body ==")
if hasattr(OF, "sweep"):
    held = {}
    items = [wire(1), wire(2, system=B_SYS, planet=B_BODY, commodity="Bauxite", lat=-3.0, lon=44.0),
             wire(3, cmdr="Somebody Else", system=B_SYS, planet=B_BODY, lat=-3.5, lon=44.0)]
    back, left = OF.sweep(items, lambda s, b: held.get((s, b), []), ME)
    check("yours on two bodies both come back, nobody else's",
          [r["id"] for r in back] == ["shared-1", "shared-2"] and left == 0, (back, left))
    check("nothing before the game has said who is playing",
          OF.sweep(items, lambda s, b: [], "") == ([], 0))
    held[(A_SYS, A_BODY)] = [own()]
    back, left = OF.sweep(items, lambda s, b: held.get((s, b), []), ME)
    check("one already in your records is not doubled", [r["id"] for r in back] == ["shared-2"], back)
    back, left = OF.sweep([wire(1), wire(9, lat=10.5004, lon=-20.2502)], lambda s, b: [], ME)
    check("the map's own double of one spot comes back as one", [r["id"] for r in back] == ["shared-1"], back)
    settings = {}
    OF.LetGo(settings).add(own())
    back, left = OF.sweep([wire(1)], lambda s, b: [], ME, let_go=OF.LetGo(settings))
    check("one you deleted stays out", back == [] and left == 0, (back, left))
    near = [own(lat="10.505000")]
    back, left = OF.sweep([wire(1)], lambda s, b: near, ME)
    check("the size of the body not known, and one of yours of the same kind close by: left for the visit",
          back == [] and left == 1, (back, left))
    back, left = OF.sweep([wire(1)], lambda s, b: near, ME, radius_of=lambda s, b: 1200000.0)
    check("with the size known it is measured: 100 m off is another find, and comes back",
          [r["id"] for r in back] == ["shared-1"] and left == 0, (back, left))
    back, left = OF.sweep([wire(1)], lambda s, b: [own(lat="12.000000")], ME)
    check("far from anything of yours it comes back, size known or not", len(back) == 1 and left == 0)
    back, left = OF.sweep([wire(1), "x", None, {"id": 4}], lambda s, b: [], ME)
    check("rows that are not finds are stepped over", len(back) == 1, back)
    check("the line counts finds and bodies",
          "3 finds" in OF.swept_line(3, 2) and "2 bodies" in OF.swept_line(3, 2)
          and "1 find " in OF.swept_line(1, 1) and "bodies" not in OF.swept_line(1, 1), OF.swept_line(3, 2))
    check("and says when some were left for the visit", "visit" in OF.swept_line(3, 2, left=1)
          and "visit" not in OF.swept_line(3, 2), OF.swept_line(3, 2, left=1))
else:
    check("ownfinds has the sweep", False)

print("== asking the map ==")


class Jobs:
    def __init__(self):
        self.jobs = []

    def submit(self, tag, fn):
        self.jobs.append((tag, fn))


client = EDO.CommunityClient(Jobs())
client.configure("")
asked = []
real_get = EDO.get_json


def fake_get(url, timeout=20.0, headers=None):
    asked.append(url)
    if "offset=" not in url:
        return {"deposits": [wire(1)], "more": True, "next_offset": 500}
    return {"deposits": [wire(2, system=B_SYS, planet=B_BODY)], "more": False}


EDO.get_json = fake_get
try:
    check("the client can ask for every find", hasattr(client, "every_find") and client.every_find() is True)
    if client.worker.jobs:
        tag, job = client.worker.jobs[0]
        data = json.loads(job())
        check("under its own tag", tag == EDO.OWN_SWEEP_TAG == "own-sweep", tag)
        check("every page of the finds, from the address the Find window reads",
              len(asked) == 2 and all("/v1/deposits?" in u for u in asked) and data["count"] == 2
              and data["complete"], asked)
        check("with nothing in the question but the page: no name, no filter",
              all(set(u.split("?", 1)[1].replace("&", "=").split("=")[::2]) <= {"limit", "offset"}
                  for u in asked), asked)
finally:
    EDO.get_json = real_get

print("== in the app ==")
try:
    import tkinter
    tkinter.Tk().destroy()
    HAVE_DISPLAY = True
except Exception as exc:  # noqa: BLE001
    HAVE_DISPLAY = False
    print("  SKIP  the app needs a display (%s). Run it under xvfb-run." % exc)

if HAVE_DISPLAY:
    import edsmt as A

    class Thing:
        def __init__(self, **kw):
            self.__dict__.update(kw)

    class Community:
        can_read = True

        def __init__(self):
            self.calls = 0

        def every_find(self):
            self.calls += 1
            return True

    def new_app(cmdr=ME):
        app = A.EDSMT.__new__(A.EDSMT)
        app.settings = dict(A.DEFAULT_SETTINGS)
        app.lines = []
        app.say = lambda text, *a, **kw: app.lines.append(text)
        app.trouble = lambda *a, **kw: app.lines.append("TROUBLE %s %s" % a[:2])
        app.here = lambda: ("Elsewhere", "Elsewhere 1")
        app.game = Thing(has_position=False, radius_m=None)
        app.watcher = Thing(cmdr=cmdr)
        app.community = Community()
        app.store = SV.Survey(tempfile.mkdtemp(prefix="store-", dir=TMP))
        app.drawn = []
        app.refresh_locations = lambda *a, **kw: app.drawn.append("locations")
        app.refresh_deposits = lambda *a, **kw: app.drawn.append("deposits")
        return app

    ready = hasattr(A.EDSMT, "want_own_sweep") and hasattr(A.EDSMT, "take_own_sweep")
    check("the app has the sweep", ready)
    if ready:
        app = new_app(cmdr="")
        check("not asked before the game has said who is playing",
              app.want_own_sweep() is False and app.community.calls == 0)
        app.watcher.cmdr = ME
        check("asked once the name is known", app.want_own_sweep() is True and app.community.calls == 1)
        check("and once a run, not every tick", app.want_own_sweep() is False and app.community.calls == 1)
        app.watcher.cmdr = "Second Commander"
        check("another commander on this PC is asked for too",
              app.want_own_sweep() is True and app.community.calls == 2)
        app.watcher.cmdr = ME
        app2 = new_app()
        app2.community.can_read = False
        check("no map to ask: not asked", app2.want_own_sweep() is False and app2.community.calls == 0)

        answer = {"deposits": [wire(1), wire(2, system=B_SYS, planet=B_BODY, commodity="Bauxite",
                                              lat=-3.0, lon=44.0),
                               wire(3, cmdr="Somebody Else", lat=11.0)],
                  "count": 3, "complete": True}
        got = app.take_own_sweep(True, json.dumps(answer))
        mine = sorted((d["body"], d["commodity"]) for d in app.store.deposits)
        check("both of yours are in the records, on their own bodies",
              got == 2 and mine == [(A_BODY, "Monazite"), (B_BODY, "Bauxite")], (got, mine))
        check("dated when first marked, and saying where they came back from",
              all(d["recorded"].startswith("2026-10-03") and OF.NOTE in d["notes"] for d in app.store.deposits))
        check("one line says so", len(app.lines) == 1 and "2 finds" in app.lines[0]
              and "2 bodies" in app.lines[0], app.lines)
        check("the lists are drawn again", "deposits" in app.drawn)
        again = app.take_own_sweep(True, json.dumps(answer))
        check("the same answer a second time brings nothing more and says nothing",
              again == 0 and len(app.store.deposits) == 2 and len(app.lines) == 1, app.lines)
        fresh = SV.Survey(app.store.folder if hasattr(app.store, "folder") else os.path.dirname(app.store.deposits_path))
        check("they are on disk", len(fresh.deposits) == 2)
        quiet = new_app()
        check("a failed answer changes nothing and says nothing",
              quiet.take_own_sweep(False, "HTTP 500") == 0 and not quiet.store.deposits and not quiet.lines)
        check("nor does one that is not an answer",
              quiet.take_own_sweep(True, "not json") == 0 and quiet.take_own_sweep(True, "[]") == 0
              and not quiet.lines, quiet.lines)
        late = new_app(cmdr="")
        check("an answer with no name known brings nothing", late.take_own_sweep(True, json.dumps(answer)) == 0)
        gone = new_app()
        OF.LetGo(gone.settings).add(own())
        check("one you deleted stays out of the sweep too",
              gone.take_own_sweep(True, json.dumps({"deposits": [wire(1)]})) == 0 and not gone.store.deposits)

    src = open(os.path.join(REPO, "edsmt.py"), encoding="utf-8").read()
    check("the answer is collected under its tag", "EDO.OWN_SWEEP_TAG" in src and "self.take_own_sweep(ok, message)" in src)
    check("and asked for from the tick's follow-ups", "self.want_own_sweep()" in src)

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
