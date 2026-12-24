"""1.202: the tick is cheap when nothing has changed, and says so when it is not.

From play, 2 December: the window's one thread used a third to half of a core
for two hours with nothing unusual going on. The tick drew the map and every
overlay box from scratch every 700 ms, measuring each word on the screen
through Tk again each time, and put the survey's thousands of swept points
through the projection again as well. Now a box is drawn again only when what
it is drawn from has changed, words are measured once, and the survey picture
is worked out again only when the map or the commander has moved.

What this checks:
 - on a made-up data folder of about the size of a long-time user's (300
   finds on 20 bodies, a 600 KB journal, the big files at their sizes, a
   survey of 2,000 points), the median of 60 ticks is well under a tenth of
   what it was;
 - on a tick in which nothing changed, the big data files are not read or
   written and nothing is drawn; when one thing changes, only what is drawn
   from it is drawn again; any other way into redraw() still draws;
 - which things each overlay box is drawn from is what the code reads (the
   table PANEL_USES is checked against the code itself);
 - the same checks of the small pieces: measured words, survey stamp, the
   market read, the finds of one body;
 - a tick over a quarter of a second writes one line to the app's log naming
   its slowest stage, and not another within a minute.

    xvfb-run -a -s "-screen 0 1920x1200x24" python3.12 tests/test_1202_ticktime.py
"""
import ast
import csv
import faulthandler
import json
import os
import random
import statistics
import sys
import tempfile
import time

faulthandler.dump_traceback_later(600, exit=True)
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-ticktime-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["XDG_DATA_HOME"] = os.path.join(TMP, "xdg")
os.environ["HOME"] = TMP

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else "   <-- %s" % (extra,)))
    if not cond:
        fails.append(label)


try:
    import tkinter
    root = tkinter.Tk()
    root.destroy()
except Exception as exc:     # noqa: BLE001
    print("  SKIP  needs a display (%s). Run it under xvfb-run." % exc)
    sys.exit(0)

import coverage as CV        # noqa: E402
import overlay as OV         # noqa: E402
import survey as SV          # noqa: E402

OV.foreground_is_game = lambda: None
import edsmt as A            # noqa: E402

try:
    import tickcache as TC   # noqa: E402
except ImportError as exc:
    TC = None
    check("tickcache.py is there", False, exc)

# The median of 60 ticks may not be over this. The fixed code takes a few
# milliseconds here; the code before took most of a second.
LIMIT_MS = 100.0

random.seed(1202)


# -- the small pieces ---------------------------------------------------------

print("== the small pieces ==")
if TC is not None:
    check("equal values, equal signature", TC.signature([1, {"a": 2}], "x") == TC.signature([1, {"a": 2}], "x"))
    check("a changed value, a changed signature", TC.signature([1, {"a": 2}]) != TC.signature([1, {"a": 3}]))
    held = {"a": [1]}
    before = TC.signature(held)
    held["a"].append(2)
    check("a dictionary changed in place is a changed signature", TC.signature(held) != before)
    stamped = {"points": list(range(5000)), "picture_stamp": ("s", 1)}
    other = {"points": [0], "picture_stamp": ("s", 1)}
    check("a picture with a stamp stands for itself by the stamp",
          TC.signature(stamped) == TC.signature(other))
    check("and a new stamp is a new signature",
          TC.signature(stamped) != TC.signature({"points": [], "picture_stamp": ("s", 2)}))

    mark = TC.Unchanged(max_age=10.0)
    check("nothing drawn yet is not 'drawn'", not mark.same(1, now=0.0))
    mark.drawn(1, now=0.0)
    check("the same signature soon after is drawn", mark.same(1, now=5.0))
    check("another signature is not", not mark.same(2, now=5.0))
    check("the same one long after is drawn again", not mark.same(1, now=10.5))
    mark.forget()
    check("forgotten, it is drawn again", not mark.same(1, now=5.0))

    clock = [0.0]
    laps = TC.Laps("Journal", clock=lambda: clock[0])
    clock[0] = 0.05
    laps.enter("Earnings")
    clock[0] = 0.40
    laps.enter("Display")
    clock[0] = 0.45
    total, stages = laps.done()
    check("a tick's laps add up", abs(total - 0.45) < 1e-9 and abs(sum(stages.values()) - 0.45) < 1e-9, (total, stages))
    slow = TC.SlowTick()
    line = slow.line(total, stages, now=100.0)
    check("a slow tick is one line naming the slowest stage",
          bool(line) and "Earnings" in line and "350 ms" in line and "450 ms" in line, line)
    check("none again inside a minute", slow.line(0.6, stages, now=150.0) is None)
    check("one more after a minute", bool(slow.line(0.6, stages, now=161.0)))
    check("a tick under a quarter of a second says nothing", TC.SlowTick().line(0.24, stages, now=1.0) is None)

print("== the finds of one body: the same answer, found faster ==")


def at_before(store, system, body, location=None):
    """What Survey.at answered before 1.202, for comparison."""
    out = [d for d in store.deposits if SV._same(d["system"], system) and SV._same(d["body"], body)]
    if location is not None:
        out = [d for d in out if SV._same(d["location"], location)]
    return out


store = SV.Survey(tempfile.mkdtemp(prefix="store-", dir=TMP))
for system, body, location in (("Ega", "Ega 1", "1"), ("EGA ", " ega 1", "01"), ("Ega", "Ega 2", "1"),
                               ("Ega", "Ega 1", " 1 "), ("", "", ""), ("Ega", "Ega 1", "2")):
    store.deposits.append({"system": system, "body": body, "location": location, "id": "x%d" % len(store.deposits)})
same = True
for system, body, location in (("ega", "EGA 1", None), ("Ega", "Ega 1", "1"), ("Ega ", "ega 2", "1"),
                               ("", "", None), (None, None, ""), ("Ega", "Ega 1", "3")):
    if store.at(system, body, location) != at_before(store, system, body, location):
        same = False
check("the finds on a body are the same ones as before, whatever the case and spaces", same)

print("== measured words ==")
canvas = tkinter.Canvas(tkinter.Tk())
box = OV.Overlay.__new__(OV.Overlay)
box.canvas = canvas
calls = []
import tkinter.font as tkfont      # noqa: E402

real_measure = tkfont.Font.measure
tkfont.Font.measure = lambda self, text, *a, **k: calls.append(text) or real_measure(self, text, *a, **k)
try:
    first = box._font_box("RADAR 1.2 km", 9, True)
    after_first = len(calls)
    again = box._font_box("RADAR 1.2 km", 9, True)
    check("a word measured twice is asked of Tk once", again == first and len(calls) == after_first,
          (first, again, len(calls), after_first))
    box._font_box("RADAR 1.2 km", 10, True)
    check("another size is another measure", len(calls) > after_first)
    n = len(calls)
    box._font_box("RADAR 1.2 km", 9, True)
    box.check_scaling(canvas)
    check("the same scaling keeps what was measured", len(calls) == n, (len(calls), n))
    canvas.tk.call("tk", "scaling", float(canvas.tk.call("tk", "scaling")) * 1.5)
    box.check_scaling(canvas)
    box._font_box("RADAR 1.2 km", 9, True)
    check("a changed scaling measures afresh", len(calls) > n, (len(calls), n))
finally:
    tkfont.Font.measure = real_measure

print("== what each box is drawn from, against the code ==")
source = open(os.path.join(REPO, "overlay.py"), encoding="utf-8").read()
tree = ast.parse(source)
klass = [n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "Overlay"][0]
methods = {n.name: n for n in klass.body if isinstance(n, ast.FunctionDef)}
HELD = {"_cargo": "cargo", "_lines": "lines", "_zone": "zone", "_hazard": "hazard", "_wing": "wing",
        "_plan": "rigplan", "_guide": "guide", "_survey": "survey", "_rigs": "rigs", "_target_id": "target"}
ROOTS = {"radar": "draw_radar", "strip": "draw_strip", "targets": "draw_targets",
         "status": "draw_status", "deposit": "draw_deposit", "guide": "draw_guide"}


def reads(name):
    """Every argument of draw() that this method, or any method it reaches, reads."""
    seen, todo, found = set(), [name, "_rig_banner"], set()
    while todo:
        current = todo.pop()
        if current in seen or current not in methods:
            continue
        seen.add(current)
        fn = methods[current]
        if current == name:
            found |= {a.arg for a in fn.args.args if a.arg in OV.PANEL_USES["status"] or a.arg in
                      ("rows", "heading", "note", "body", "location", "site")}
        for node in ast.walk(fn):
            attr_name = None
            if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == "self":
                attr_name = node.attr
            elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "getattr" \
                    and len(node.args) >= 2 and isinstance(node.args[0], ast.Name) and node.args[0].id == "self" \
                    and isinstance(node.args[1], ast.Constant):
                attr_name = node.args[1].value
            if attr_name in methods:
                todo.append(attr_name)
            elif attr_name in HELD:
                found.add(HELD[attr_name])
    return found


for key, root_name in ROOTS.items():
    needed = reads(root_name)
    # The scope's rows are cut to the signal being worked, from rows,
    # location and site; the guide draws nothing from rows.
    if key == "radar":
        needed |= {"rows", "location", "site"}
    listed = set(OV.PANEL_USES[key])
    check("%s: everything it reads is in its list" % key, needed <= listed, sorted(needed - listed))

print("== the market file is parsed once while it says the same ==")
import journal as JN              # noqa: E402

folder = tempfile.mkdtemp(prefix="market-", dir=TMP)
market = {"timestamp": "2026-12-02T10:00:00Z", "event": "Market", "MarketID": 7, "StationName": "Test Station",
          "StarSystem": "Test Sys 1", "Items": []}
with open(os.path.join(folder, "Market.json"), "w", encoding="utf-8") as handle:
    json.dump(market, handle)
watcher = JN.JournalWatcher(folder)
loads = []
real_loads = JN.json.loads
JN.json.loads = lambda text, *a, **k: loads.append(1) or real_loads(text, *a, **k)
try:
    for _ in range(5):
        watcher._read_market()
    check("five reads of one market file, one parse", len(loads) == 1, len(loads))
    market["timestamp"] = "2026-12-02T10:05:00Z"
    with open(os.path.join(folder, "Market.json"), "w", encoding="utf-8") as handle:
        json.dump(market, handle)
    watcher._read_market()
    check("a market with a new time is parsed", len(loads) == 2, len(loads))
finally:
    JN.json.loads = real_loads


# -- a made-up data folder of about his size ------------------------------------

print("== the app on a data folder of about a long-time user's size ==")
DATA = os.path.join(TMP, "data")
GAME = os.path.join(TMP, "game")
os.makedirs(DATA, exist_ok=True)
os.makedirs(GAME, exist_ok=True)
SYSTEM, BODY = "Raxxla Test 1", "Raxxla Test 1 A 1"
LAT, LON, RADIUS = 14.2745, -80.1302, 1100000.0
COMMODITIES = ["Iridium", "Platinum", "Painite", "Monazite", "Bromellite", "Alexandrite"]
HEADER = ("id,system,body,location,commodity,rigs,density,amount,lat,lon,temperature_k,planet_class,gravity,"
          "atmosphere,volcanism,status,verified_by,verified_at,recorded,cmdr,notes,mined,cycles,rigs_fit,"
          "depleted_at,rechecks,mined_at,checked_at").split(",")


def stamp(n):
    return "2026-11-%02dT%02d:%02d:00Z" % (1 + n % 28, n % 24, n % 60)


with open(os.path.join(DATA, "deposits.csv"), "w", encoding="utf-8", newline="") as handle:
    writer = csv.writer(handle)
    writer.writerow(HEADER)
    for n in range(300):
        on_first = n < 60
        row = dict.fromkeys(HEADER, "")
        row.update(id="%x%03d" % (0x1a0000 + n, n), system=SYSTEM if on_first else "Raxxla Test %d" % (2 + n % 19),
                   body=BODY if on_first else "Raxxla Test %d A %d" % (2 + n % 19, 1 + n % 3),
                   location=str(1 + n % 4), commodity=random.choice(COMMODITIES), rigs=str(1 + n % 4),
                   density=random.choice(["Low", "Medium", "High"]),
                   lat="%.6f" % (LAT + random.uniform(-0.03, 0.03) if on_first else random.uniform(-60, 60)),
                   lon="%.6f" % (LON + random.uniform(-0.03, 0.03) if on_first else random.uniform(-170, 170)),
                   recorded=stamp(n), cmdr="Raxxla Two" if n % 3 else "Raxxla One")
        writer.writerow([row[k] for k in HEADER])
with open(os.path.join(DATA, "locations.csv"), "w", encoding="utf-8", newline="") as handle:
    writer = csv.writer(handle)
    writer.writerow("id,system,body,location,lat,lon,radius_m,commodities,depleted,temperature_k,planet_class,"
                    "gravity,atmosphere,volcanism,recorded,cmdr,notes".split(","))
    writer.writerow(["1a000001", SYSTEM, BODY, "1", "%.6f" % LAT, "%.6f" % LON, int(RADIUS),
                     "Iridium;Platinum", "", "", "", "", "", "", stamp(1), "Raxxla One", ""])

# The big files, at about the sizes of a long-time user's, in the shape the
# app keeps them in, with made-up content.
names = ["Journal.19%02d%02d%02d%06d.01.log" % (n % 12, n % 28, n % 24, n) for n in range(1480)]
files = {name: random.randint(300, 100000) for name in names}
with open(os.path.join(DATA, "powerplay.json"), "w", encoding="utf-8") as handle:
    json.dump({"me": {"power": "Test Power", "rank": 443, "merits": 3526307, "when": "2026-12-02T20:15:14Z"},
               "systems": {"sys %d" % n: {"system": "Sys %d" % n, "address": 3000000000 + n, "power": "Test Power",
                                          "state": "Fortified", "powers": ["Test Power"], "progress": 0.16,
                                          "reinforcement": n, "undermining": 0, "seen": stamp(n),
                                          "x": n * 0.5, "y": -n * 0.25, "z": 100.0 - n} for n in range(1820)},
               "files": files, "range_rule": True}, handle)
with open(os.path.join(DATA, "markets.json"), "w", encoding="utf-8") as handle:
    json.dump({"stations": {"sys%d|station%d" % (n, n): {
        "system": "Sys %d" % n, "station": "Station %d" % n, "when": stamp(n), "read": stamp(n),
        "station_type": "Coriolis",
        "items": {c.lower() + str(k): {"commodity": c + str(k), "sell": random.randint(1000, 90000),
                                       "demand": random.randint(0, 30000), "seen": stamp(k)}
                  for k in range(60) for c in COMMODITIES[:3]}} for n in range(20)},
               "sales": []}, handle)
with open(os.path.join(DATA, "session_extras.json"), "w", encoding="utf-8") as handle:
    json.dump({"sessions": {"1a17%04x" % n: {"materials": {"tin": 5, "iron": 6}, "wages": 1649632,
                                                  "wage_events": 4, "merits": n} for n in range(22)},
               "seen": {"w|%s|%d|0|1" % (stamp(n), n): 1792533861.0 + n for n in range(2800)}}, handle)
with open(os.path.join(DATA, "ship_capacity.json"), "w", encoding="utf-8") as handle:
    json.dump({"ships": {str(n): {"capacity": 16 + n, "when": stamp(n), "ship": "asp"} for n in range(63)},
               "files": files}, handle)
with open(os.path.join(DATA, "merits.json"), "w", encoding="utf-8") as handle:
    json.dump({"pairs": [{"when": stamp(n), "credits": 98210000 + n, "merits": 56073 + n,
                          "commodity": random.choice(COMMODITIES)} for n in range(146)],
               "files": files, "rates": {c: {"per_credit": 0.0007, "pairs": 3} for c in COMMODITIES},
               "pairing": 2}, handle)

# A survey of 2,000 points with a border, on the body being worked.
cmap = CV.CoverageMap(SYSTEM, BODY, RADIUS)
here_m = 180.0 / (3.141592653589793 * RADIUS)
cmap.points = [(LAT + random.uniform(-1500, 1500) * here_m, LON + random.uniform(-1500, 1500) * here_m)
               for _ in range(2000)]
cmap.centre = (LAT, LON)
cmap.border_m = 2500.0
CV.CoverageBook(DATA).save(cmap)

# A journal of about 600 KB ending in the Rhino, and the Status.json to match.
lines = ['{ "timestamp":"2026-12-02T18:00:00Z", "event":"LoadGame", "Commander":"Raxxla One", "Ship":"asp", '
         '"GameMode":"Solo" }']
chatter = ['{ "timestamp":"2026-12-02T18:%02d:%02dZ", "event":"Music", "MusicTrack":"Exploration" }',
           '{ "timestamp":"2026-12-02T18:%02d:%02dZ", "event":"ReceiveText", "From":"Raxxla Two", "Message":"%s", '
           '"Channel":"wing" }',
           '{ "timestamp":"2026-12-02T18:%02d:%02dZ", "event":"Friends", "Status":"Online", "Name":"Raxxla Two" }',
           '{ "timestamp":"2026-12-02T18:%02d:%02dZ", "event":"MiningRefined", "Type":"$Iridium_Name;", '
           '"Type_Localised":"Iridium" }']
for n in range(4700):
    template = chatter[n % len(chatter)]
    text = ("x" * 120) if "%s" in template else ""
    lines.append(template % ((n // 60 % 60, n % 60, text) if "%s" in template else (n // 60 % 60, n % 60)))
lines.append('{ "timestamp":"2026-12-02T19:00:00Z", "event":"Location", "Latitude":%.6f, "Longitude":%.6f, '
             '"DistFromStarLS":1465.6, "Docked":false, "InSRV":true, "StarSystem":"%s", "SystemAddress":3932344554146, '
             '"StarPos":[111.6,-23.1,-264.0], "Body":"%s", "BodyID":5, "BodyType":"Planet" }'
             % (LAT, LON, SYSTEM, BODY))
with open(os.path.join(GAME, "Journal.2026-12-02T180000.01.log"), "w", encoding="utf-8") as handle:
    handle.write("\n".join(lines) + "\n")
with open(os.path.join(GAME, "Status.json"), "w", encoding="utf-8") as handle:
    json.dump({"timestamp": "2026-12-02T19:00:05Z", "event": "Status", "Flags": 71303176, "Flags2": 0,
               "Pips": [4, 8, 0], "FireGroup": 0, "GuiFocus": 0, "Fuel": {"FuelMain": 0.5, "FuelReservoir": 0.1},
               "Cargo": 12.0, "Latitude": LAT, "Longitude": LON, "Heading": 123, "Altitude": 0,
               "BodyName": BODY, "PlanetRadius": RADIUS}, handle)
check("the journal is about 600 KB",
      500000 < os.path.getsize(os.path.join(GAME, "Journal.2026-12-02T180000.01.log")) < 800000,
      os.path.getsize(os.path.join(GAME, "Journal.2026-12-02T180000.01.log")))

A.DATA_DIR = DATA
A.SETTINGS_FILE = os.path.join(DATA, "settings.json")
settings = {"asked_to_share": True, "tour_done": True, "journal_dir": GAME,
            "welcome_seen_version": A.APP_VERSION}
for name in ("community_enabled", "community_auto_share", "share_market_prices", "eddn_upload", "leaderboard_optin",
             "verify_my_finds", "auto_download_updates", "squadron_share", "discord_presence", "stream_enabled"):
    settings[name] = False
with open(A.SETTINGS_FILE, "w", encoding="utf-8") as handle:
    json.dump(settings, handle)

app = A.EDSMT()
app.geometry("1400x900+0+0")
app.updates.check = lambda *args, **kwargs: None
end = time.time() + 40
while time.time() < end:
    app.update_idletasks()
    app.update()
    if not getattr(app, "_catch_up", None) and getattr(app.game, "in_srv", False) and \
            getattr(app.game, "has_position", False) and time.time() > end - 34:
        break
    time.sleep(0.05)
for _ in range(10):
    app.update()
    time.sleep(0.05)
check("the Rhino is on the surface, with the survey and the finds in view",
      bool(getattr(app.game, "in_srv", False) and getattr(app.game, "has_position", False)
           and app._survey_map() is not None and len(app.store.near(SYSTEM, BODY, LAT, LON, RADIUS)) >= 50),
      (getattr(app.game, "in_srv", None), getattr(app.game, "has_position", None), app._survey_map()))

# The ticks are called by hand; nothing else is to start more of them.
app.after = lambda *a, **k: "ticktime"
app.after_cancel = lambda *a, **k: None

# Pointed at by the checks below: what was drawn, and which files were touched.
drawn = {"plan": 0, "radar": 0, "strip": 0, "status": 0, "targets": 0, "deposit": 0, "guide": 0}


def counting(owner, name, key):
    real = getattr(owner, name)

    def wrapper(*a, **k):
        drawn[key] += 1
        return real(*a, **k)
    setattr(owner, name, wrapper)


counting(app.plan, "redraw", "plan")
for key, fn in (("radar", "draw_radar"), ("strip", "draw_strip"), ("status", "draw_status"),
                ("targets", "draw_targets"), ("deposit", "draw_deposit"), ("guide", "draw_guide")):
    counting(app.overlay, fn, key)

import builtins                   # noqa: E402

opened = {}
real_open = builtins.open


def spying_open(file, mode="r", *a, **k):
    if isinstance(file, (str, bytes, os.PathLike)):
        name = os.path.basename(os.fsdecode(file))
        if os.path.commonpath([os.path.abspath(os.fsdecode(file)), DATA]) == DATA:
            opened.setdefault(name, []).append(mode)
    return real_open(file, mode, *a, **k)


BIG = ("powerplay.json", "markets.json", "session_extras.json", "ship_capacity.json", "merits.json",
       "deposits.csv", "locations.csv", "sessions.csv", "price-trends.json", "waypoints.json")

for _ in range(3):
    app.tick()
millis = []
for _ in range(60):
    started = time.perf_counter()
    app.tick()
    millis.append((time.perf_counter() - started) * 1000.0)
median = statistics.median(millis)
print("        60 ticks: median %.1f ms, mean %.1f ms, worst %.1f ms" % (median, statistics.fmean(millis), max(millis)))
check("the median tick is under %d ms (before: most of a second)" % LIMIT_MS, median < LIMIT_MS, median)
check("and no tick is over 250 ms", max(millis) < 250.0, max(millis))

print("== a tick in which nothing has changed ==")
app.tick()
for key in drawn:
    drawn[key] = 0
builtins.open = spying_open
try:
    for _ in range(3):
        app.tick()
finally:
    builtins.open = real_open
check("the map is not drawn again", drawn["plan"] == 0, drawn)
check("no overlay box is drawn again", sum(v for k, v in drawn.items() if k != "plan") == 0, drawn)
touched = sorted(set(opened) & set(BIG))
check("the big data files are not opened, to read or to write", not touched, {k: opened[k] for k in touched})

print("== when one thing changes, what is drawn from it is drawn again ==")
for key in drawn:
    drawn[key] = 0
app.store.add_deposit(system=SYSTEM, body=BODY, location="1", commodity="Iridium", rigs="2", density="High",
                      amount="", lat="%.6f" % (LAT + 20 * here_m), lon="%.6f" % LON, recorded=stamp(5))
app.tick()
check("a new find draws the map", drawn["plan"] >= 1, drawn)
check("and the scope", drawn["radar"] >= 1, drawn)
for key in drawn:
    drawn[key] = 0
app.tick()
check("... draws nothing", sum(drawn.values()) == 0, drawn)

# Only the box whose figures changed: STATUS alone is handed new lines.
for key in drawn:
    drawn[key] = 0
real_lines = app.status_lines
app.status_lines = lambda: dict(real_lines(), **{"fake": "t/hr 12345"})
panels = list(app.overlay.panels)
app.tick()
app.status_lines = real_lines
if "status" in panels:
    check("new STATUS lines draw the STATUS box", drawn["status"] >= 1, drawn)
    check("and not the scope or the compass", drawn["radar"] == 0 and drawn["strip"] == 0, drawn)
else:
    check("the STATUS box is not on, so no box is drawn for its lines", sum(drawn.values()) == 0, drawn)
app.tick()

# The window may still be placing the cards that new find brought, and its map
# is rightly drawn when it changes size: let that end before counting.
quiet_since = until = time.monotonic()
while time.monotonic() - quiet_since < 1.0 and time.monotonic() - until < 20.0:
    seen_drawn = drawn["plan"]
    app.update()
    app.tick()
    if drawn["plan"] != seen_drawn:
        quiet_since = time.monotonic()

print("== any other way in still draws ==")
for key in drawn:
    drawn[key] = 0
app.redraw()
check("redraw() from anywhere but the tick draws the map", drawn["plan"] == 1, drawn)
check("and the boxes", drawn["radar"] >= 1 or not app.overlay.panels, drawn)
for key in drawn:
    drawn[key] = 0
app.tick()
check("then the tick leaves them", sum(drawn.values()) == 0, drawn)
app.plan._zoom_by(1.25)
check("the wheel on the map draws it at once", drawn["plan"] == 1, drawn)
for key in drawn:
    drawn[key] = 0
mark = app.plan._drawn
real_age = mark.max_age
mark.max_age = 0.0
app.tick()
mark.max_age = real_age
check("a picture left alone long enough is drawn again", drawn["plan"] == 1, drawn)
for key in drawn:
    drawn[key] = 0
if app.overlay.panels:
    key = next(iter(app.overlay.panels))
    app.overlay.redraw(key)
    check("a box asked to be drawn again is drawn again", sum(v for k, v in drawn.items() if k != "plan") >= 1, drawn)

print("== the survey picture, the market read ==")
here = (LAT, LON)
first = app.survey_view(SYSTEM, BODY, here, RADIUS)
second = app.survey_view(SYSTEM, BODY, here, RADIUS)
check("parked, the survey picture is the one already worked out", first is not None and first is second)
moved = app.survey_view(SYSTEM, BODY, (LAT + here_m, LON), RADIUS)
check("a step on gives a new one", moved is not first and moved["points"] != first["points"])
cmap_live = app._survey_map()
cmap_live.add_fix(LAT + 400 * here_m, LON + 400 * here_m)
swept = app.survey_view(SYSTEM, BODY, (LAT + here_m, LON), RADIUS)
check("ground swept since gives a new one", swept is not moved and len(swept["points"]) == len(moved["points"]) + 1)
quick = app.survey_view(SYSTEM, BODY, (LAT + 2 * here_m, LON), RADIUS, quick=True)
check("the fast loop's picture carries a stamp of its own", quick is not None and "picture_stamp" in quick)

prices_a = app.market_prices()
check("the prices asked for twice in a tick are the same", app.market_prices() == prices_a)
app.market_prices()["fake"] = 1
check("and a caller cannot change what is kept", "fake" not in app.market_prices())

print("== a slow tick is one line in the log ==")
said = []


class Log:
    def write(self, text):
        said.append(text)


class Clock:
    """The time the tick's stages are measured on, moved by hand: how long a
    stage really takes on the machine running this must not decide which
    stage the line names. (A build stopped on this check when a busy PC took
    longer over a real stage than the wait put into this one.)"""

    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now


clock = Clock()
real_laps = A.TC.Laps
A.TC.Laps = lambda first: real_laps(first, clock=clock)
app.applog = Log()
real_squad = app.squad_sweep
app.squad_sweep = lambda *a, **k: setattr(clock, "now", clock.now + 0.32)
app._slow_tick = None
app.tick()
app.tick()
app.squad_sweep = real_squad
slow_lines = [s for s in said if "Slow tick" in s]
check("one line for two slow ticks inside a minute", len(slow_lines) == 1, said)
check("it names the stage", bool(slow_lines) and "slowest stage Squadron, 320 ms" in slow_lines[0],
      slow_lines)
check("and the time", bool(slow_lines) and slow_lines[0].startswith("Slow tick: 320 ms"), slow_lines)
said.clear()
app._slow_tick = None
app.tick()
check("a quick tick says nothing", not any("Slow tick" in s for s in said), said)
A.TC.Laps = real_laps
check("the tick is measured on the real clock again",
      A.TC.Laps("Journal").clock is time.perf_counter)

try:
    app.destroy()
except Exception:      # noqa: BLE001
    pass
print("FAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
