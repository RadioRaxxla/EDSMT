"""1.204: a signal's centre from the bearing and distance to it, read from
where you are.

    python tests/test_1204_bearingcentre.py
"""
import io
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-bearing-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["XDG_DATA_HOME"] = os.path.join(TMP, "xdg")
os.environ["HOME"] = TMP

import survey as SV  # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else "   <-- %r" % (extra,)))
    if not cond:
        fails.append(label)


def refused(call, *args):
    try:
        call(*args)
    except ValueError as exc:
        return str(exc)
    return ""


try:
    import bearingcentre as BC
except ImportError as exc:
    print("  FAIL  bearingcentre is there   <-- %s" % exc)
    print("\nFAILURES: 1")
    sys.exit(1)

R = 1500000.0

print("== what can be typed ==")
check("a bearing", BC.bearing("045") == 45.0 and BC.bearing(" 270.5 ") == 270.5)
check("360 is north", BC.bearing("360") == 0.0 and BC.bearing("0") == 0.0)
for bad in ("", "north", "-1", "361", "nan", "inf"):
    check("bearing %r is refused" % bad, "0 to 360" in refused(BC.bearing, bad))
for text, metres in (("850 m", 850), ("850m", 850), ("1.2 km", 1200), ("1.2KM", 1200),
                     ("12 km", 12000), ("1,200 m", 1200)):
    check("distance %r" % text, BC.distance(text, R) == metres, BC.distance(text, R) if not refused(BC.distance, text, R) else "refused")
for bad in ("", "1.2", "850", "far km", "-3 km", "0 m", "nan km", "1,2 km"):
    check("distance %r is refused, saying how" % bad, "km or m" in refused(BC.distance, bad, R), refused(BC.distance, bad, R))
check("further than half round the body is refused", "further than" in refused(BC.distance, "900 km", 200000.0))
check("further than 2,000 km is refused anywhere", "further than" in refused(BC.distance, "2500 km", 6.0e6))


class Game:
    has_position = True
    lat, lon, radius_m = 10.0, 20.0, R
    target_signal = "4"
    cmdr = "Bea Quarry"
    in_srv = True
    detected_type = "Platinum"

    def body_temperature(self):
        return 180.0


print("== the point ==")
at = BC.point(Game(), 45.0, 1200.0)
check("1.2 km away", abs(SV.surface_range_m(10.0, 20.0, at.lat, at.lon, R) - 1200) < 0.01)
check("on 045", abs(SV.bearing_deg(10.0, 20.0, at.lat, at.lon) - 45) < 0.01)
check("it carries the body, the target and the commander",
      (at.radius_m, at.target_signal, at.cmdr, at.body_temperature()) == (R, "4", "Bea Quarry", 180.0))
check("nobody is driving there, and nothing was scanned there", not at.in_srv and at.detected_type == "")

print("== the app ==")
import edsmt as A  # noqa: E402

os.makedirs(os.path.dirname(A.SETTINGS_FILE), exist_ok=True)
with open(A.SETTINGS_FILE, "w", encoding="utf-8") as handle:
    json.dump({"asked_to_share": True, "welcome_seen_version": A.APP_VERSION,
               "journal_dir": TMP}, handle)
app = A.EDSMT()
app.updates.check = lambda *a, **k: None
app.share = lambda record, tonnes=None: None
said = []
app.say = lambda text, colour=None: said.append(text)
app.here = lambda: ("Ega", "Ega 1")
app.tick = lambda: None
app.redraw = lambda: None


class Own(Game):
    target_signal = ""
    system, body = "Ega", "Ega 1"
    heading = 0

    def mining_signals(self, body=None):
        return 6


check("there is a button for it on the signals panel",
      "bearing" in str(app.bearing_button.cget("text")).lower())

app.game = None
check("no position: refused", app.signal_from_bearing("45", "1 km") is False
      and "position" in said[-1], said[-1:])
lost = Own()
lost.radius_m = None
app.game = lost
check("no body size: refused", app.signal_from_bearing("45", "1 km") is False
      and "size" in said[-1], said[-1:])
app.game = Own()
check("a bad bearing: refused", app.signal_from_bearing("400", "1 km") is False and "0 to 360" in said[-1], said[-1:])
check("nothing was logged by any of those", app.store.location("Ega", "Ega 1", "1") is None)

app.location_box.set("1")
check("logged", app.signal_from_bearing("045", "1.2 km") is True, said[-2:])
row = app.store.location("Ega", "Ega 1", "1") or {}
check("the signal is at the point, not where you are",
      row and abs(SV.surface_range_m(10.0, 20.0, float(row["lat"]), float(row["lon"]), R) - 1200) < 1, row)
check("on the bearing", row and abs(SV.bearing_deg(10.0, 20.0, float(row["lat"]), float(row["lon"])) - 45) < 0.1, row)
centre = app.cmap.centre if app.cmap else None
check("the survey centre is that point too",
      centre and row and SV.surface_range_m(centre[0], centre[1], float(row["lat"]), float(row["lon"]), R) < 1, centre)
check("no ground is painted as swept", app.cmap is not None and not app.cmap.points)
check("nothing scanned here is put on that signal", "Platinum" not in str(row.get("commodities")), row)
check("the line says where from", "045" in said[-1] and "1.20 km" in said[-1], said[-1:])

before = (row["lat"], row["lon"])
app.location_box.set("1")
app.signal_from_bearing("045", "1.3 km")
now = app.store.location("Ega", "Ega 1", "1")
check("a logged signal keeps its centre, as LOG SIGNAL does",
      (now["lat"], now["lon"]) == before and "already logged" in said[-1], said[-1:])
targeted = Own()
targeted.target_signal = "6"
app.game = targeted
app.signal_from_bearing("90", "3 km")
check("the signal the game has targeted is the one logged", app.store.location("Ega", "Ega 1", "6") is not None)

app.destroy()
with io.open(os.path.join(HERE, "run_all.py"), encoding="utf-8") as handle:
    check("this file is in the list", "test_1204_bearingcentre.py" in handle.read())
print("\nFAILURES: %d" % len(fails))
for label in fails:
    print("  - " + label)
sys.exit(1 if fails else 0)
