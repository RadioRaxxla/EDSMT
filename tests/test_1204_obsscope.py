"""1.204: the overlay itself as one OBS source - the scope page.

Asked for: one overlay for OBS that shows the overlay. /scope is the
overlay's scope - you in the middle, the deposits round you by distance and
direction, your heading up - with the session's figures under it, all on one
Browser Source and with no screen capture. It reads the same /state.json,
which now lists what is on the scope: a commodity, a distance and a
direction for each, never a position on the body and never who found it.

Every commander, system and figure here is made up.

    python tests/test_1204_obsscope.py
"""
import json
import os
import re
import sys
import tempfile
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-obsscope-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

import streamout as SO     # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


def near(metres, bearing, commodity="Platinum", amount="High", **more):
    deposit = {"commodity": commodity, "amount": amount, "lat": 12.5, "lon": -45.5,
               "cmdr": "Someone Else"}
    deposit.update(more)
    return {"range_m": metres, "bearing": bearing, "deposit": deposit}


print("== what is on the scope ==")
view = getattr(SO, "scope_view", lambda *a, **k: None)
rows = [near(420, 72), near(180, 300, "Gold", "Medium"), near(900, 185, "Osmium", "Depleted"),
        near(3900, 10, "Iridium"), near(9000, 200, "Rhodium"), {"range_m": "x", "bearing": 1}, None]
scope = view(rows, heading=90.4) or {}
marks = scope.get("marks") or []
check("the deposits round you, nearest first", [m["commodity"] for m in marks] == ["Gold", "Platinum"],
      marks)
check("each a commodity, a distance and a direction, and whether it is worked out - nothing else",
      all(set(m) == {"commodity", "distance_m", "distance", "bearing", "spent"} for m in marks), marks[:1])
check("as whole numbers and as words", marks and marks[0]["distance_m"] == 180 and marks[0]["distance"] == "180 m"
      and marks[0]["bearing"] == 300 and marks[0]["spent"] is False, marks[:1])
check("the ring is the smallest that puts the nearest one you can still mine halfway out or nearer",
      scope.get("range_m") == 500 and scope.get("range") == "500 m", scope.get("range_m"))
check("what is past the ring is left off, and what is not a deposit is passed over",
      marks and all(m["distance_m"] <= 500 for m in marks))
wide = view([near(900, 185, "Osmium", "Depleted"), near(1400, 20)], heading=None) or {}
check("a worked-out deposit inside the ring is shown as worked out",
      [(m["commodity"], m["spent"]) for m in wide.get("marks") or []] == [("Osmium", True), ("Platinum", False)]
      and wide.get("range_m") == 5000, wide)
check("with no heading from the game, north is up", wide.get("heading") is None and scope.get("heading") == 90)
check("nothing near: an empty scope, never missing",
      view([], heading=10) == {"heading": 10, "range_m": 250, "range": "250 m", "marks": [],
                               "rings": True, "border": None, "planning": None, "waypoints": [],
                               "arrive_m": 0, "rigs": [], "markers": []})
many = view([near(100 + n, n) for n in range(60)], heading=0) or {}
check("never more than a scope can show", 0 < len(many.get("marks") or []) <= getattr(SO, "SCOPE_SHOWN", 0))
check("rubbish never raises", view("nonsense", heading="x") is not None and view(None) is not None)

print("== in the page's data ==")
try:
    state = SO.stream_state(cmdr="Bea Quarry", system="Made Up 1", body="Made Up 1 A 2",
                            mined={"Platinum": 96}, seconds=4360, running=True, near=rows,
                            heading=90.4, version="1.204")
except TypeError as problem:
    state = {}
    check("stream_state takes the heading", False, problem)
text = json.dumps(state)
check("/state.json has the scope", (state.get("scope") or {}).get("marks") == marks and marks != [])
check("and still no position on the body and nobody else's name",
      not re.search(r'"(lat|lon|latitude|longitude)"', text) and "Someone Else" not in text, text[:200])
check("with none handed in it is an empty scope", (SO.stream_state().get("scope") or {}).get("marks") == [])
check("the schema number is as it was", SO.SCHEMA == 1 and state.get("schema") == 1)
doc = open(os.path.join(REPO, "docs", "LOCAL-DATA.md"), encoding="utf-8").read()
check("the data's page says what scope is", "`scope`" in doc)

print("== the rest of the overlay's scope ==")
import math                # noqa: E402
import types               # noqa: E402
import freemarks as FM     # noqa: E402
import planring as PRG     # noqa: E402
import survey as SV        # noqa: E402

LAT, LON, RADIUS = 12.5, -45.5, 1.0e6


def at(east, north):
    return SV.destination(LAT, LON, math.degrees(math.atan2(east, north)) % 360.0,
                          math.hypot(east, north), RADIUS)


def fake_app(**over):
    """The parts of the app the scope reads, and nothing else."""
    ring = PRG.make("Made Up 1", "Made Up 1 A 2", *at(0, -900))
    flags = []
    for n, (east, north, name) in enumerate(((60, 90, "Ship here"), (-120, -40, ""),
                                             (9000, 0, "Far off"), (30, -150, "CMDR Bea Quarry")), 1):
        lat, lon = at(east, north)
        flags.append({"system": "Made Up 1", "body": "Made Up 1 A 2", "n": n, "lat": lat,
                      "lon": lon, "name": name})
    rigs = []
    for n, (east, north, srv) in enumerate(((40, 30, "1"), (-700, 0, "1")), 1):
        lat, lon = at(east, north)
        rigs.append({"n": n, "lat": lat, "lon": lon, "commodity": "Gold", "srv": srv})
    settings = dict({"free_marks": flags, "planning_ring": ring, "rig_warn_m": 500}, **over)
    app = types.SimpleNamespace(settings=settings)
    app.game = types.SimpleNamespace(has_position=True, lat=LAT, lon=LON, radius_m=RADIUS)
    app.here = lambda: ("Made Up 1", "Made Up 1 A 2")
    cmap = types.SimpleNamespace(system="Made Up 1", body="Made Up 1 A 2", centre=at(100, 0),
                                 border_m=200.0)
    app._survey_map = lambda: cmap
    app.guidance_view = lambda state, centre, radius: {"wp": {
        "complete": False, "arrive_m": 250.0, "points": [
            {"n": 1, "east": 0.0, "north": -80.0, "state": "done", "landed": True},
            {"n": 2, "east": 150.0, "north": 150.0, "state": "current", "landed": False},
            {"n": 3, "east": -150.0, "north": 150.0, "state": "todo", "landed": False},
            {"n": 4, "east": 8000.0, "north": 0.0, "state": "todo", "landed": False}]}}
    app.planning_offset = lambda system, body, centre, radius: PRG.offset(
        app.settings.get("planning_ring"), system, body, centre[0], centre[1], radius)
    app._rigs_here = lambda: rigs
    app.rig_label = lambda rig: str(rig["n"])
    app.rig_limit = lambda: 500.0
    app._rhino_now = lambda: "1"
    app._same_rhino = lambda rig, rhino: rig["srv"] == rhino
    app.streamer_names = lambda now=None: []
    return app


gather = getattr(SO, "scope_over", lambda *a, **k: {})


def page_scope(app, rows=(), **more):
    try:
        return SO.stream_state(near=list(rows), over=gather(app), heading=0, **more)["scope"]
    except TypeError as problem:
        check("stream_state takes the rest of the scope", False, problem)
        return {}


full = page_scope(fake_app(), [near(400, 20)])
ring_m = full.get("range_m")
border = full.get("border") or {}
check("the survey border: its centre's distance and direction, and its radius",
      set(border) == {"distance_m", "distance", "bearing", "radius_m"}
      and abs(border["distance_m"] - 100) <= 1 and border["bearing"] == 90 and border["radius_m"] == 200, border)
plan = full.get("planning") or {}
check("the planning circle the same way, with the room left in it",
      set(plan) == {"distance_m", "distance", "bearing", "radius_m", "room_m", "words"}
      and abs(plan["distance_m"] - 900) <= 2 and plan["bearing"] == 180 and plan["radius_m"] == 4500
      and abs(plan["room_m"] - 3600) <= 2 and plan["words"].startswith("PLAN "), plan)
wps = {w["n"]: w for w in full.get("waypoints") or []}
check("the waypoints inside the ring, the current one marked",
      sorted(wps) == [1, 2, 3] and wps[2]["state"] == "current" and wps[1]["landed"] is True
      and wps[2]["bearing"] == 45 and full.get("arrive_m") == 250, (ring_m, wps))
rigs = full.get("rigs") or []
check("the rigs that are down, one past the warning distance said so",
      [r["label"] for r in rigs] == ["1", "2"] and [r["far"] for r in rigs] == [False, True]
      and rigs[0]["commodity"] == "Gold" and rigs[0]["distance_m"] == 50, rigs)
marks = {m["n"]: m for m in full.get("markers") or []}
check("the free markers inside the ring, by name or number",
      sorted(marks) == [1, 2, 4] and marks[1]["name"] == "Ship here" and marks[2]["name"] == "M2", marks)
check("a typed name that names a commander is left out", marks.get(4, {}).get("name") == "M4", marks.get(4))
check("the distance rings are on unless switched off", full.get("rings") is True)
whole = json.dumps(full)
check("no position anywhere in it",
      not re.search(r'"(lat|lon|latitude|longitude|east|north)"', whole)
      and "12.5" not in whole and "45.5" not in whole, whole[:200])
quiet = fake_app()
quiet.streamer_names = lambda now=None: [("Made Up 1", "a system")]
hushed = page_scope(quiet, [near(400, 20)])
check("while streamer mode hides names, a marker's typed name is left out",
      sorted(m["name"] for m in hushed.get("markers") or []) == ["M1", "M2", "M4"]
      and "Ship here" not in json.dumps(hushed), hushed.get("markers"))
off = page_scope(fake_app(map_show_border=False, map_show_waypoints=False, map_show_rings=False),
                 [near(400, 20)])
check("a layer switched off on the overlay stays off: border, waypoints, distance rings",
      off.get("border") is None and off.get("waypoints") == [] and off.get("rings") is False
      and off.get("rigs") and off.get("markers"), off)
sifted = page_scope(fake_app(map_filter_commodities=["Gold"]), [near(400, 20), near(120, 9, "Gold")])
check("and the overlay's marker filter holds on the page too",
      [m["commodity"] for m in sifted.get("marks") or []] == ["Gold"], sifted.get("marks"))
alone = page_scope(fake_app())
check("with no deposit to size it, the ring holds the rigs that are down",
      alone.get("range_m") == 1000 and alone.get("border"), alone.get("range_m"))
bare = view([], over={"border": (3000.0, 0.0, 800.0)})
check("and with no rigs or waypoint, the whole border", bare and bare["range_m"] == 5000 and bare["border"], bare)
away = fake_app()
away.game.has_position = False
gone = page_scope(away)
check("with no position there is nothing of it",
      gone.get("border") is None and gone.get("planning") is None and gone.get("rigs") == []
      and gone.get("waypoints") == [] and gone.get("markers") == [])
broken = fake_app()
broken.guidance_view = broken._survey_map = broken._rigs_here = lambda *a: 1 / 0
broken.settings["free_marks"] = "nonsense"
half = page_scope(broken)
check("a part that goes wrong is left out and the rest still comes",
      half.get("planning") and half.get("border") is None and half.get("rigs") == [], half)
check("rubbish handed in never raises",
      view(None, over={"border": ("x", 1, 2), "planning": 5, "rigs": [None, ("a",)],
                       "waypoints": "no", "markers": [(1,)]}) is not None
      and view([], over="nonsense") is not None and gather(None) == {})

print("== the page ==")
page = SO.PAGES.get("/scope", "")
check("/scope is a page of its own", page and page == getattr(SO, "SCOPE_PAGE", None)
      and page not in (SO.OVERLAY_PAGE, SO.PANEL_PAGE))
check("it is one of the layouts the app offers, with a size for its Browser Source",
      any(row[0] == "/scope" and len(row) == 4 and all(str(p).strip() for p in row) for row in SO.LAYOUTS))
check("it draws the scope from the data: rings, you, a mark for each deposit, heading up",
      all(part in page for part in ("s.scope", "scope.marks", "scope.heading", "border-radius: 50%", '"ring"', '"mark')))
check("with the session's figures under it, the goal bar among them",
      all(part in page for part in ("s.tonnes_total", "s.cr_hr", "goalBar(s)", "s.nearest")))
check("and draws the rest, clipped to the scope",
      all(part in page for part in ("scope.border", "scope.planning", "scope.waypoints", "scope.rigs",
                                    "scope.markers", "scope.rings", '"clip"', "overflow: hidden")))
check("it writes what it is sent as text, never as markup", "innerHTML" not in page and "textContent" in page)
check("clear behind, like the other OBS pages", "background: transparent" in page)
check("in the one look, coloured by the theme",
      "font-family: var(--words)" in page and "theme(s," in page and "var(--orange)" in page)
sizes = [int(n) for n in re.findall(r"font-size\s*:\s*(\d+)px", page)]
check("no words under 20 px", sizes and min(sizes) >= 20, sorted(set(sizes)))
own = re.compile(r'url\("/font/([a-z-]+\.ttf)"\) format\("truetype"\)')
rest = own.sub(lambda found: "" if found.group(1) in SO.CL.FONT_FILES else found.group(0), page)
check("it asks for nothing outside this server",
      not re.search(r"https?://|@import|url\(|<link|<iframe|<img|\bsrc\s*=|\bhref\s*=", rest, re.I),
      re.findall(r"https?://|@import|url\(|<link|<iframe|<img|\bsrc\s*=|\bhref\s*=", rest, re.I)[:5])
check("and holds no address at all", not re.search(r"https?:|//[a-z0-9]", rest, re.I))

print("== served ==")
server = SO.StreamServer(port=0)
ok, why = server.start()
check("a server on a free port", ok, why)
try:
    with urllib.request.urlopen("http://127.0.0.1:%d/scope" % server.port, timeout=5) as answer:
        body = answer.read().decode("utf-8")
        policy = answer.headers.get("Content-Security-Policy", "")
    check("/scope is served, and the browser told it may fetch from here only",
          body == page and page and "default-src 'none'" in policy)
except Exception as problem:
    check("/scope is served", False, problem)
finally:
    server.stop()
check("another device is not given it", not SO.lan_path_ok("/scope"))

print("== the app ==")
src = open(os.path.join(REPO, "edsmt.py"), encoding="utf-8").read()
check("the app hands the page your heading", re.search(r"heading=[^\n]*heading", src.split("def stream_now", 1)[1][:3000]) is not None)
check("Settings lists it with Copy and Preview, from the one list of layouts",
      "for path, name, note, size in SO.LAYOUTS:" in src)
check("and the overlay's scope for the rest", "over=SO.scope_over(self" in src.split("def stream_now", 1)[1][:4000])
fields = ("border", "planning", "waypoints", "arrive_m", "rigs", "markers", "rings", "radius_m",
          "room_m", "words", "state", "landed", "label", "far", "name")
check("every new field is written up", not [f for f in fields if "`%s`" % f not in doc],
      [f for f in fields if "`%s`" % f not in doc])
import edsmt as A            # noqa: E402
asked = ("_survey_map", "guidance_view", "planning_offset", "_rigs_here", "rig_label",
         "rig_limit", "_rhino_now", "_same_rhino", "streamer_names", "here")
check("everything the scope asks of the app, the app has", all(hasattr(A.EDSMT, n) for n in asked),
      [n for n in asked if not hasattr(A.EDSMT, n)])
guide = open(os.path.join(REPO, "docs", "GUIDE.md"), encoding="utf-8").read()
check("the guide names the page", "/scope" in guide)

print("\nFAILURES:", len(fails))
for f in fails:
    print("  -", f)
sys.exit(1 if fails else 0)
