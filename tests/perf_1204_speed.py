"""1.204: how long the slow things take, measured, with a budget on each.

Five things are timed on a made-up data folder with 300 finds in it: 100 in
the signal the Rhino is standing in, 50 in another signal on the same body,
the rest on other bodies:

 - starting: importing the app and building the main window to its first idle;
 - opening Settings;
 - opening Find;
 - opening Earnings;
 - drawing the map again, every find on the body in view.

Each has a budget in seconds, set generously so a slower computer still
passes; a figure over its budget means something has become slow again. The
budgets are a guard, not a claim about any one computer.

Windows draws the main window's widgets more slowly than the machine the
budgets were first set on, so starting and resizing have budgets of their own
there, set just above what was measured on Windows: 1.203 started in 6.2 s
and resized twice in 1.7 s, 1.204 in 6.4 s and 2.1 s (the middle of three
runs each). Getting slower than that fails; the other budgets are the same
everywhere.

Beside the timings are exact checks that do not depend on the clock: one for
each thing that was made quicker in 1.204, which fails if that work is undone.

    xvfb-run -a -s "-screen 0 1920x1200x24" python3.12 tests/perf_1204_speed.py

With EDSMT_PERF_PROFILE=1 each timed step also prints where its time went;
set to a folder, each step's profile is kept there as well.
"""
import cProfile
import csv
import faulthandler
import io
import json
import os
import pstats
import random
import socket
import sys
import tempfile
import time

faulthandler.dump_traceback_later(600, exit=True)
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-speed-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["XDG_DATA_HOME"] = os.path.join(TMP, "xdg")
os.environ["HOME"] = TMP
os.environ["EDSMT_BACKUP_DIR"] = os.path.join(TMP, "backup")
os.environ["EDSMT_DOCUMENTS_DIR"] = os.path.join(TMP, "documents")
PROFILE = os.environ.get("EDSMT_PERF_PROFILE", "")

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from waitlib import settled   # noqa: E402
import budgets                # noqa: E402

# On a shared machine the timings are printed, not judged (tests/budgets.py).
SHARED = budgets.shared_machine(os.environ)


fails = []
timings = {}


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else "   <-- %s" % (extra,)))
    if not cond:
        fails.append(label)


def timed(name, fn, times=1):
    """Run fn `times` times; keep the quickest, and say where the time went
    when asked to. The quickest, because anything else the computer was
    doing only ever adds."""
    profiler = cProfile.Profile() if PROFILE else None
    took, result = None, None
    for _ in range(times):
        began = time.perf_counter()
        if profiler:
            profiler.enable()
        try:
            result = fn()
        finally:
            if profiler:
                profiler.disable()
        lap = time.perf_counter() - began
        took = lap if took is None else min(took, lap)
    timings[name] = took
    print("  TIME  %-30s %.3f s" % (name, took))
    if profiler:
        out = io.StringIO()
        pstats.Stats(profiler, stream=out).sort_stats("cumulative").print_stats(45)
        print(out.getvalue())
        if os.path.isdir(PROFILE):
            profiler.dump_stats(os.path.join(PROFILE, name.replace(" ", "_").replace(",", "") + ".prof"))
    return result


def budget(name, seconds):
    took = timings.get(name)
    if SHARED:
        print("  INFO  %s took %s s (budget %.2f s, not judged on a shared machine)"
              % (name, "?" if took is None else "%.3f" % took, seconds))
        return
    check("%s is within its budget of %.2f s" % (name, seconds),
          budgets.within(took, seconds), took)


try:
    import tkinter
    root = tkinter.Tk()
    root.destroy()
except Exception as exc:
    print("  SKIP  the timings need a display (%s). Run it under xvfb-run." % exc)
    print("FAILURES: 0")
    sys.exit(0)

# -- a made-up data folder -------------------------------------------------------

random.seed(1204)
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
FINDS, AT_SIGNAL, AT_OTHER = 300, 100, 50
# The second signal on the body is some way off: about 20 km to the north.
OTHER_LAT = LAT + 1.04


def stamp(n):
    return "2026-11-%02dT%02d:%02d:00Z" % (1 + n % 28, n % 24, n % 60)


def find_row(n):
    """Find number n: the first hundred in the signal the Rhino is at, the
    next fifty in another signal on the same body, the rest on other bodies."""
    row = dict.fromkeys(HEADER, "")
    here, other = n < AT_SIGNAL, AT_SIGNAL <= n < AT_SIGNAL + AT_OTHER
    if here or other:
        lat = (LAT if here else OTHER_LAT) + random.uniform(-0.03, 0.03)
        lon = LON + random.uniform(-0.03, 0.03)
    else:
        lat, lon = random.uniform(-60, 60), random.uniform(-170, 170)
    row.update(id="%x%03d" % (0x1a0000 + n, n),
               system=SYSTEM if here or other else "Raxxla Test %d" % (2 + n % 19),
               body=BODY if here or other else "Raxxla Test %d A %d" % (2 + n % 19, 1 + n % 3),
               location="1" if here else "2" if other else str(1 + n % 4),
               commodity=random.choice(COMMODITIES), rigs=str(1 + n % 4),
               density=random.choice(["Low", "Medium", "High"]),
               lat="%.6f" % lat, lon="%.6f" % lon, recorded=stamp(n), cmdr="Raxxla One")
    return row


with open(os.path.join(DATA, "deposits.csv"), "w", encoding="utf-8", newline="") as handle:
    writer = csv.writer(handle)
    writer.writerow(HEADER)
    for n in range(FINDS):
        row = find_row(n)
        writer.writerow([row[k] for k in HEADER])
with open(os.path.join(DATA, "locations.csv"), "w", encoding="utf-8", newline="") as handle:
    writer = csv.writer(handle)
    writer.writerow("id,system,body,location,lat,lon,radius_m,commodities,depleted,temperature_k,planet_class,"
                    "gravity,atmosphere,volcanism,recorded,cmdr,notes".split(","))
    writer.writerow(["1a000001", SYSTEM, BODY, "1", "%.6f" % LAT, "%.6f" % LON, int(RADIUS),
                     "Iridium;Platinum", "", "", "", "", "", "", stamp(1), "Raxxla One", ""])
    writer.writerow(["1a000002", SYSTEM, BODY, "2", "%.6f" % OTHER_LAT, "%.6f" % LON, int(RADIUS),
                     "Painite", "", "", "", "", "", "", stamp(2), "Raxxla One", ""])

# A short journal that ends in the Rhino on that body, and the status to match.
lines = ['{ "timestamp":"2026-12-02T18:00:00Z", "event":"LoadGame", "Commander":"Raxxla One", "Ship":"asp", '
         '"GameMode":"Solo" }',
         '{ "timestamp":"2026-12-02T19:00:00Z", "event":"Location", "Latitude":%.6f, "Longitude":%.6f, '
         '"DistFromStarLS":1465.6, "Docked":false, "InSRV":true, "StarSystem":"%s", "SystemAddress":3932344554146, '
         '"StarPos":[111.6,-23.1,-264.0], "Body":"%s", "BodyID":5, "BodyType":"Planet" }'
         % (LAT, LON, SYSTEM, BODY)]
with open(os.path.join(GAME, "Journal.2026-12-02T180000.01.log"), "w", encoding="utf-8") as handle:
    handle.write("\n".join(lines) + "\n")


def write_status(lat=LAT, lon=LON, heading=123):
    with open(os.path.join(GAME, "Status.json"), "w", encoding="utf-8") as handle:
        json.dump({"timestamp": "2026-12-02T19:00:05Z", "event": "Status", "Flags": 71303176, "Flags2": 0,
                   "Pips": [4, 8, 0], "FireGroup": 0, "GuiFocus": 0, "Fuel": {"FuelMain": 0.5, "FuelReservoir": 0.1},
                   "Cargo": 12.0, "Latitude": lat, "Longitude": lon, "Heading": heading, "Altitude": 0,
                   "BodyName": BODY, "PlanetRadius": RADIUS}, handle)


write_status()

# -- starting ---------------------------------------------------------------------

print("== starting the app ==")
import overlay as OV    # noqa: E402
OV.foreground_is_game = lambda: None
# Nothing here goes out: every request is refused before it leaves.
import urllib.error     # noqa: E402
import urllib.request   # noqa: E402


def no_network(*args, **kwargs):
    raise urllib.error.URLError("no network in this check")


urllib.request.urlopen = no_network


def no_socket(*args, **kwargs):
    raise OSError("no network in this check")


socket.create_connection = no_socket
socket.getaddrinfo = no_socket

A = timed("import", lambda: __import__("edsmt"))
A.DATA_DIR = DATA
A.SETTINGS_FILE = os.path.join(DATA, "settings.json")
settings = {"asked_to_share": True, "tour_done": True, "journal_dir": GAME,
            "welcome_seen_version": A.APP_VERSION}
for name in ("community_enabled", "community_auto_share", "share_market_prices", "eddn_upload", "leaderboard_optin",
             "verify_my_finds", "auto_download_updates", "squadron_share", "discord_presence", "stream_enabled"):
    settings[name] = False
with open(A.SETTINGS_FILE, "w", encoding="utf-8") as handle:
    json.dump(settings, handle)

box = {}


def pump(times=4):
    settled(box["app"], times)


def start():
    box["app"] = A.EDSMT()
    box["app"].geometry("1400x900+0+0")
    box["app"].updates.check = lambda *args, **kwargs: None
    box["app"].speak = lambda *args, **kwargs: None
    pump()
    return box["app"]


app = timed("main window", start)
timings["start"] = timings["import"] + timings["main window"]
print("  TIME  %-30s %.3f s" % ("start (both together)", timings["start"]))

end = time.time() + 30
while time.time() < end:
    pump(1)
    if not getattr(app, "_catch_up", None) and getattr(app.game, "in_srv", False) and \
            getattr(app.game, "has_position", False):
        break
    time.sleep(0.05)
pump(6)
check("the Rhino is on the surface with the finds in view",
      bool(getattr(app.game, "in_srv", False) and getattr(app.game, "has_position", False)
           and len(app.store.near(SYSTEM, BODY, LAT, LON, RADIUS)) >= AT_SIGNAL),
      (getattr(app.game, "in_srv", None), getattr(app.game, "has_position", None)))

# The ticks are called by hand from here on; nothing else is to start more.
real_after, real_cancel = app.after, app.after_cancel
app.after = lambda *a, **k: "speed"
app.after_cancel = lambda *a, **k: None

# What the targets are with every commodity worked out each time it is
# asked for - the way it was done before 1.204 - to hold the quicker way to.
import ownfinds as OF   # noqa: E402
import onespot as ONE0  # noqa: E402


def targets_the_long_way(rows, cmdr):
    """The rows that stand for their spots, each spot once."""
    groups = []
    for row in rows:
        deposit = row["deposit"]
        joined = [g for g in groups
                  if ONE0._commodity(g[0]["deposit"]) == ONE0._commodity(deposit)
                  and any(OF.one_spot(deposit, other["deposit"]) for other in g)]
        if not joined:
            groups.append([row])
            continue
        joined[0].append(row)
        for extra in joined[1:]:
            joined[0].extend(extra)
            groups.remove(extra)
    chosen = set()
    for group in groups:
        best = group[0]
        for row in group[1:]:
            if ONE0._rank(row, cmdr) > ONE0._rank(best, cmdr):
                best = row
        chosen.add(id(best))
    return [row for row in rows if id(row) in chosen]


before_once = targets_the_long_way(app.store.near(SYSTEM, BODY, LAT, LON, RADIUS), "Raxxla One")

# -- the map ----------------------------------------------------------------------

print("== drawing the map ==")


def draw_map():
    app.redraw()
    pump(2)


draw_map()
timed("map redraw", draw_map, times=5)
check("the map shows the finds in this signal", len(app.plan.find_all()) > AT_SIGNAL,
      len(app.plan.find_all()))


def one_tick():
    app.tick()
    pump(2)


one_tick()
timed("tick, nothing changed", one_tick, times=5)

steps = iter(range(1, 1000))


def drive(onto=None):
    """Put the Rhino somewhere new: a little further along, or on a find."""
    if onto is None:
        step = next(steps)
        write_status(LAT + 0.00002 * step, LON + 0.00002 * step, 140 + step)
    else:
        row = app.store.at(SYSTEM, BODY, "1")[onto]
        write_status(float(row["lat"]), float(row["lon"]), 140 + onto)
    app.watcher.poll_status()


def moved_tick():
    drive()
    app.tick()
    pump(2)


timed("tick, the Rhino moved", moved_tick, times=5)

arrivals = iter((3, 17, 42, 64, 88))


def arrival_tick():
    drive(onto=next(arrivals))
    app.tick()
    pump(2)


timed("tick, onto another deposit", arrival_tick, times=5)
check("driving onto a deposit of yours picks it",
      (app.selected or {}).get("id") == app.store.at(SYSTEM, BODY, "1")[88]["id"],
      (app.selected or {}).get("id"))


def moved_fast_tick():
    step = next(steps)
    write_status(LAT + 0.00002 * step, LON + 0.00002 * step, 140 + step)
    app.fast_tick()
    pump(2)


timed("fast tick, the Rhino moved", moved_fast_tick, times=5)

sizes = iter(("1500x950", "1400x900", "1450x920", "1400x900", "1500x950", "1400x900"))


def resize():
    app.geometry(next(sizes) + "+0+0")
    pump(3)
    app.geometry(next(sizes) + "+0+0")
    pump(3)


timed("window resized twice", resize, times=3)

# -- the scope after hours of driving ------------------------------------------------

print("== the scope with 2,400 places swept ==")
import math             # noqa: E402
import survey as SV     # noqa: E402

cmap = app._survey_map()
if cmap is None:
    app.survey_book.new(SYSTEM, BODY, RADIUS)
    cmap = app._survey_map()
kept_map = (list(cmap.points), cmap.centre, cmap.border_m) if cmap is not None else None
spot, heading = (0.0, 0.0), 0.0
cmap.points, cmap.centre, cmap.border_m = [], (LAT, LON), 5000.0
while len(cmap.points) < 2400:
    heading += random.gauss(0, 0.25)
    if math.hypot(*spot) > 6500:
        heading = math.atan2(-spot[0], -spot[1]) + random.gauss(0, 0.3)
    spot = (spot[0] + 100 * math.sin(heading), spot[1] + 100 * math.cos(heading))
    cmap.points.append(SV.destination(LAT, LON, math.degrees(math.atan2(*spot)), math.hypot(*spot), RADIUS))
for _ in range(30):
    moved_fast_tick()
timed("fast tick, 2,400 places swept", moved_fast_tick, times=5)
radar = app.overlay.panels.get("radar") if app.overlay.panels else None
drawn = len(radar.canvas.find_withtag("swept")) if radar is not None else None
check("the scope draws a small part of them", drawn is None or 0 < drawn < 450, drawn)
print("  INFO  discs on the scope: %s" % drawn)
cmap.points, cmap.centre, cmap.border_m = kept_map
moved_fast_tick()

# -- Settings and Find --------------------------------------------------------------

print("== opening Settings and Find ==")


def open_settings():
    win = app.open_settings()
    pump()
    return win


def open_find():
    win = app.open_find()
    pump()
    return win


def open_settings_again():
    """Shut Settings if it is open, then time opening it."""
    held = getattr(app, "settings_window", None)
    if held is not None and held.winfo_exists():
        held.destroy()
        pump()
    return open_settings()


settings_window = timed("open Settings", open_settings_again, times=3)
check("Settings opened", bool(settings_window.winfo_exists()))
find_window = timed("open Find", open_find)
check("Find opened", bool(find_window.winfo_exists()))


def open_earnings():
    app.open_earnings()
    pump(1)
    return app.ledger


earnings_window = timed("open Earnings", open_earnings)
check("Earnings opened", bool(earnings_window.winfo_exists()))
earnings_window.destroy()

# -- what was made quicker in 1.204, checked without a clock -----------------------

print("== each find's commodity is worked out once for a draw ==")
import onespot as ONE   # noqa: E402

near = app.store.near(SYSTEM, BODY, LAT, LON, RADIUS)
asked = []
real_commodity = ONE._commodity
ONE._commodity = lambda deposit: asked.append(1) or real_commodity(deposit)
try:
    once = ONE.one_target_each(near, "Raxxla One")
finally:
    ONE._commodity = real_commodity
check("one look at each find's commodity, however many spots there are",
      0 < len(asked) <= len(near), (len(asked), len(near)))
check("and the targets are the same as working it out each time gives",
      [row["deposit"]["id"] for row in once] == [row["deposit"]["id"] for row in before_once]
      and len(once) > 0, (len(once), len(before_once)))

print("== picking another deposit recolours two rows and builds none ==")
import customtkinter as ctk     # noqa: E402

mine = app.store.at(SYSTEM, BODY, "1")
app.pick_deposit(mine[5], guide=False)
pump(2)
made = []
real_button = ctk.CTkButton


class CountedButton(real_button):
    def __init__(self, *args, **kwargs):
        made.append(1)
        super().__init__(*args, **kwargs)


def lit_rows():
    """The ids of the rows drawn as the picked one."""
    kept = app.__dict__.get("_deposit_rows") or {}
    return [row_id for row_id, button in kept.get("buttons", [])
            if button.cget("fg_color") == A.BTN_PRIMARY["fg_color"]]


rows_before = list(app.deposit_list.winfo_children())
A.ctk.CTkButton = CountedButton
try:
    app.pick_deposit(mine[9], guide=False)
    pump(2)
    check("no row is built again for a new pick", made == [], len(made))
    check("the rows on screen are the ones that were there",
          list(app.deposit_list.winfo_children()) == rows_before and len(rows_before) >= AT_SIGNAL,
          len(rows_before))
    check("the picked row is lit, and only that one", lit_rows() == [mine[9]["id"]], lit_rows())
    app.store.update_deposit(mine[9]["id"], rigs="6")
    app.refresh_deposits()
    pump(2)
    check("a row that reads differently has the list built again", len(made) >= AT_SIGNAL, len(made))
    check("and the picked row is still the lit one", lit_rows() == [mine[9]["id"]], lit_rows())
    words = [child.cget("text") for line in app.deposit_list.winfo_children()
             for child in line.winfo_children() if isinstance(child, real_button)]
    check("with the new figure on it", any(text.endswith("6R") or "  6R" in text for text in words),
          words[:4])
finally:
    A.ctk.CTkButton = real_button

print("== the tab strip and the status strip measure each word once ==")
import tickcache as TC  # noqa: E402

for name in ("tab_strip", "status_strip"):
    strip = getattr(app, name)
    if not isinstance(getattr(strip, "_measure", None), TC.Measured):
        check("%s: drawn twice more, nothing measured again" % name, False, "measures every time")
        continue
    strip.redraw()
    measured = []
    font_measure = strip._measure.measure
    strip._measure.measure = lambda text, real=font_measure: measured.append(text) or real(text)
    try:
        strip.redraw()
        strip.redraw()
    finally:
        strip._measure.measure = font_measure
    check("%s: drawn twice more, nothing measured again" % name, measured == [], measured[:5])
counts = []
once_each = getattr(TC, "Measured", lambda measure: measure)(lambda text: counts.append(text) or 7 * len(text))
check("a width is asked for once and is the font's own",
      [once_each("Map"), once_each("Find"), once_each("Map")] == [21, 28, 21]
      and counts == ["Map", "Find"], counts)

print("== the budgets ==")
WINDOWS = sys.platform == "win32"
budget("start", 7.5 if WINDOWS else 3.0)
budget("open Settings", 10.0)
budget("open Find", 1.5)
budget("open Earnings", 1.5)
budget("map redraw", 0.25)
budget("tick, nothing changed", 0.2)
budget("tick, the Rhino moved", 0.4)
budget("tick, onto another deposit", 0.6)
budget("fast tick, the Rhino moved", 0.15)
budget("window resized twice", 2.5 if WINDOWS else 0.6)
budget("fast tick, 2,400 places swept", 0.2)


print("FAILURES: %d" % len(fails))
try:
    app.after, app.after_cancel = real_after, real_cancel
    app.destroy()
except Exception:
    pass
sys.exit(1 if fails else 0)
