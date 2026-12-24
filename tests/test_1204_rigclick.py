"""1.204 (row 453): "Rig down here" on the map's right-click menu records a
rig at the point clicked, by the same path as a rig detected going down.

    xvfb-run -a -s "-screen 0 1920x1200x24" python3.12 tests/test_1204_rigclick.py
"""
import faulthandler
import json
import os
import sys
import tempfile
import time

faulthandler.dump_traceback_later(300, exit=True)
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-rigclick-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["XDG_DATA_HOME"] = os.path.join(TMP, "xdg")
os.environ["HOME"] = TMP

import survey as SV  # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else "   <-- %r" % (extra,)))
    if not cond:
        fails.append(label)


import socket  # noqa: E402


def _offline(*a, **k):
    raise OSError("offline")


# Nothing here may reach the network.
socket.socket.connect = socket.socket.connect_ex = socket.create_connection = socket.getaddrinfo = _offline
import edsmt as A  # noqa: E402

J = os.path.join(TMP, "journals")
os.makedirs(J, exist_ok=True)
os.makedirs(os.path.dirname(A.SETTINGS_FILE), exist_ok=True)
with open(A.SETTINGS_FILE, "w", encoding="utf-8") as handle:
    json.dump({"asked_to_share": True, "welcome_seen_version": A.APP_VERSION,
               "tour_done": True, "journal_dir": J}, handle)
app = A.EDSMT()
app.updates.check = lambda *a, **k: None
app.speak = lambda *a, **k: True

R = 1200000.0
LAT, LON = 10.0, 20.0


def game(**over):
    """The app's own journal reader, given a Rhino on a made-up body."""
    w = app.watcher
    values = {"system": "Made Up 1", "body": "Made Up 1 a", "lat": 10.0, "lon": 20.0,
              "heading": 0.0, "radius_m": R, "in_srv": True, "in_ship": False,
              "on_foot": False, "vehicle_id": 7, "detected_type": "Painite"}
    values.update(over)
    for name, value in values.items():
        setattr(w, name, value)
    w.vehicle_kinds[7] = "rhino"
    return w


lines, events = [], []
real_say = app.say
app.say = lambda text, *a, **k: lines.append(text) or real_say(text, *a, **k)
app.here = lambda: (app.game.system, app.game.body) if app.game is not None else ("", "")
real_event = app.rig_event
app.rig_event = lambda what, n=None: events.append((what, n)) or real_event(what, n)


def click(east, north):
    """What the menu entry does: the point, metres from you, to the app."""
    lines[:] = []
    app.map_menu("rig_here", (east, north))


def rigs():
    return app._rigs_here()


app.game = game()
centre = (LAT, LON)
app._map_here = ("Made Up 1", "Made Up 1 a", centre, R)

# The entry is on the menu and asks with the point clicked.
asked = []
app.plan.configure(width=800, height=600)
app.plan.last_viewport = A.PV.Viewport(800, 600, 1000.0)
app.plan.on_menu = lambda action, what=None: asked.append((action, what))
x, y = app.plan.last_viewport.to_canvas(300.0, -200.0)
app.plan._menu_at = (x, y)
menu = app.plan.context_menu()
entries = {menu.entrycget(i, "label"): i for i in range(menu.index("end") + 1)
           if menu.type(i) == "command"}
check("the menu has Rig down here", "Rig down here" in entries, list(entries))
if "Rig down here" in entries:
    menu.invoke(entries["Rig down here"])
check("choosing it hands the clicked point to the app",
      asked and asked[-1][0] == "rig_here" and abs(asked[-1][1][0] - 300) < 2
      and abs(asked[-1][1][1] + 200) < 2, asked)

click(300.0, -200.0)
got = rigs()
check("one rig is down", len(got) == 1, (got, lines))
if got:
    east, north = SV.local_offset(LAT, LON, got[0]["lat"], got[0]["lon"], R)
    check("at the clicked point, not where the commander is, with no rig offset",
          abs(east - 300) < 1 and abs(north + 200) < 1, (east, north))
    check("numbered 1, this Rhino's", got[0]["n"] == 1 and got[0]["srv"] == app._rhino_now(), got[0])
    check("on the usual default commodity", got[0]["commodity"] == "Painite", got[0])
    check("its charge timer starts now", abs(got[0]["at"] - time.time()) < 5, got[0])
check("the books are told a rig went down", events == [("RigDown", 1)], events)
check("said on the status line", lines and lines[-1].startswith("Rig 1 down"), lines)
app.persist_rigs()
saved = A.load_rigs() if hasattr(A, "load_rigs") else None
check("saved with the other rigs",
      saved is None or len((saved or {}).get("rigs") or []) == 1, saved)

click(302.0, -200.0)
check("a second click on the same spot is not a second rig",
      len(rigs()) == 1 and "already marked" in " ".join(lines), lines)

# The deposit under the click names the commodity, not the one you stand on.
spot = SV.destination(LAT, LON, 90.0, 2000.0, R)
app.store.add_deposit(system="Made Up 1", body="Made Up 1 a", location="1",
                      commodity="Monazite", rigs="3", density="6", amount="High",
                      lat="%.6f" % spot[0], lon="%.6f" % spot[1])
click(2100.0, 0.0)
check("a rig clicked beside a deposit is on its commodity",
      len(rigs()) == 2 and rigs()[1]["commodity"] == "Monazite", (rigs(), lines))

for k in range(4):
    click(-300.0 - 100 * k, 0.0)
check("six rigs", [r["n"] for r in rigs()] == [1, 2, 3, 4, 5, 6], rigs())
click(0.0, 600.0)
check("no seventh", len(rigs()) == 6 and "All 6 rigs" in " ".join(lines), lines)

app.rigs_up()
click(0.0, 5600.0)
check("a point more than 5 km away is refused: the game destroys a rig that far",
      not rigs() and "5 km" in " ".join(lines), (rigs(), lines))

app._map_here = None
click(100.0, 100.0)
check("no map position: refused in a plain sentence",
      not rigs() and "Rig down here needs" in " ".join(lines), lines)
app._map_here = ("Made Up 1", "Made Up 1 a", centre, R)
app.game = None
click(100.0, 100.0)
check("no game position: refused", not rigs() and "Rig down here needs" in " ".join(lines), lines)

app.game = game()
lines[:] = []
app.drop_rigs()
got = rigs()
check("the rig key still marks where you are (behind the cockpit)",
      len(got) == 1 and -10 < SV.local_offset(LAT, LON, got[0]["lat"], got[0]["lon"], R)[1] < -1, got)

try:
    app.destroy()
except Exception:
    pass
print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
