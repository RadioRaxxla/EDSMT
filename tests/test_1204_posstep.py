"""1.204: how finely the game writes a position is measured, not assumed.

Status.json gives latitude and longitude in steps, and the step need not be
the same in the Rhino as in the ship. EDSMT works the step out from the
readings themselves as they arrive, for each of the Rhino, the ship and on
foot. A position that only comes in coarse steps is not marked as a deposit,
and the ship's touchdown point from the journal is not replaced by one.

Made-up Status.json files in the shape the game writes; the real reader.

    python tests/test_1204_posstep.py
"""
import json
import math
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-posstep-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

import posstep as PS      # noqa: E402
import journal as JN      # noqa: E402
import inputmix as IM     # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


def near(a, b, slack=1e-9):
    return a is not None and abs(a - b) <= slack


print("\n-- the meter --")
meter = PS.StepMeter()
check("nothing read: no figure", meter.step_deg("srv") is None)
for i in range(4):
    meter.feed("srv", 10.0 + i * 0.0005, -20.0)
check("a few readings are not enough", meter.step_deg("srv") is None, meter.step_deg("srv"))
# Uneven strides, as a Rhino at speed gives: 3, 1, 4, 2 ... steps at a time.
lat = 10.0
for stride in (3, 1, 4, 2, 5, 1, 3, 2, 7, 1, 2, 3, 1, 4):
    lat += stride * 0.0005
    meter.feed("srv", lat, -20.0)
check("steps of 0.0005 are found whatever the speed", near(meter.step_deg("srv"), 0.0005),
      meter.step_deg("srv"))
check("the ship has no figure from the Rhino's readings", meter.step_deg("ship") is None)
lon = 45.0
for stride in (2, 5, 1, 3, 9, 4, 1, 6, 2, 3, 1, 8, 5, 1, 2):
    lon -= stride * 0.02
    meter.feed("ship", 3.0, lon)
check("steps of 0.02 are found on the other axis", near(meter.step_deg("ship"), 0.02),
      meter.step_deg("ship"))
check("0.02 degrees on a 1,000 km body is about 350 m",
      abs(meter.step_m("ship", 1_000_000.0) - 0.02 * math.pi / 180 * 1_000_000.0) < 0.01,
      meter.step_m("ship", 1_000_000.0))
check("that is coarse", meter.coarse("ship", 1_000_000.0) is True)
check("the Rhino's is not, there", meter.coarse("srv", 1_000_000.0) is False,
      meter.step_m("srv", 1_000_000.0))
fine = PS.StepMeter()
value = 7.0
for i in range(30):
    value += 0.000137 + (i % 5) * 0.000011
    fine.feed("ship", value, 1.0 + value / 3)
check("a ship written finely is found fine", fine.step_deg("ship") is not None
      and fine.step_deg("ship") <= 0.00001 and fine.coarse("ship", 1_000_000.0) is False,
      fine.step_deg("ship"))
# The figure follows what is being written now, not the finest ever seen.
turn = PS.StepMeter()
value = 0.0
for i in range(40):
    value += 0.0005 * (1 + i % 3)
    turn.feed("ship", value, 0.0)
for i in range(PS.WINDOW + 4):
    value = round(value / 0.02) * 0.02 + 0.02 * (1 + i % 3)
    turn.feed("ship", value, 0.0)
check("a change of step is followed", near(turn.step_deg("ship"), 0.02), turn.step_deg("ship"))
meter.feed("ship", None, None)
meter.feed("ship", "x", 1)
check("a reading with no position is passed over", near(meter.step_deg("ship"), 0.02))

print("\n-- the reader --")
folder = os.path.join(TMP, "saved")
os.makedirs(folder)
log = os.path.join(TMP, "journal-mining-events.log")
JN.EVENT_LOG = log
journal = os.path.join(folder, "Journal.2026-12-01T100000.01.log")
with open(journal, "w", encoding="utf-8") as fh:
    fh.write(json.dumps({"timestamp": "2026-12-01T10:00:00Z", "event": "Fileheader",
                         "part": 1, "language": "English/UK", "gameversion": "4.0.0.1"}) + "\n")

SRV, SHIP, LANDED, LATLONG = 1 << 26, 1 << 24, 1 << 1, 1 << 21


def status(flags, lat, lon, radius=1_000_000.0):
    with open(os.path.join(folder, "Status.json"), "w", encoding="utf-8") as fh:
        json.dump({"timestamp": "2026-12-01T10:00:01Z", "event": "Status",
                   "Flags": flags | LATLONG, "Flags2": 0, "Pips": [4, 4, 4], "FireGroup": 0,
                   "GuiFocus": 0, "Fuel": {"FuelMain": 16.0, "FuelReservoir": 0.5},
                   "Cargo": 0.0, "LegalState": "Clean", "Latitude": lat, "Longitude": lon,
                   "Heading": 90, "Altitude": 0, "BodyName": "Made Up 1 a",
                   "PlanetRadius": radius, "Balance": 1}, fh)


def event(**fields):
    with open(journal, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(fields) + "\n")


def steps():
    if not os.path.exists(log):
        return []
    with open(log, encoding="utf-8") as fh:
        rows = [json.loads(x) for x in fh.read().splitlines() if x.strip().startswith("{")]
    return [r for r in rows if r.get("event") == "PositionStep"]


jw = JN.JournalWatcher(folder)
jw.poll()
status(SHIP, 3.0, 45.0)
jw.poll_status()
check("no figure at first", jw.position_step_m() is None and jw.position_coarse() is False)
lon = 45.0
for stride in (2, 5, 1, 3, 9, 4, 1, 6, 2, 3, 1, 8, 5, 1, 2):
    lon = round(lon - stride * 0.02, 2)
    status(SHIP, 3.0, lon)
    jw.poll_status()
check("the ship's step is measured from Status.json", jw.position_step_m() is not None
      and abs(jw.position_step_m() - 349.07) < 0.1, jw.position_step_m())
check("in the ship the position is coarse", jw.position_coarse() is True)
rows = steps()
check("the figure goes in the mining event log once", len(rows) == 1
      and rows[0].get("vehicle") == "ship" and near(rows[0].get("step_deg"), 0.02), rows)
check("the log line carries no position", not any(k.lower().startswith(("lat", "lon"))
                                                  for k in rows[0]) if rows else False, rows)

# The ship lands: the journal's Touchdown has the fine position.
event(timestamp="2026-12-01T10:05:00Z", event="Touchdown", PlayerControlled=True,
      Body="Made Up 1 a", Latitude=3.012345, Longitude=lon + 0.004321, OnPlanet=True)
jw.poll()
down = dict(jw.ship_down or {})
check("Touchdown gives where the ship is", near(down.get("lat"), 3.012345), down)
status(SHIP | LANDED, 3.02, lon)
jw.poll_status()
jw.poll()
check("the coarser Status.json position does not replace it",
      near((jw.ship_down or {}).get("lat"), 3.012345), jw.ship_down)

# Out in the Rhino.
lat = 3.0125
status(SRV, lat, lon)
jw.poll_status()
check("the Rhino starts with no figure of its own", jw.position_step_m() is None
      and jw.position_coarse() is False, jw.position_step_m())
for stride in (3, 1, 4, 2, 5, 1, 3, 2, 7, 1, 2, 3, 1, 4):
    lat = round(lat + stride * 0.0005, 4)
    status(SRV, lat, lon)
    jw.poll_status()
check("the Rhino's step is measured", jw.position_step_m() is not None
      and abs(jw.position_step_m() - 8.727) < 0.01, jw.position_step_m())
check("in the Rhino the position is never called coarse", jw.position_coarse() is False)
status(SRV, lat, lon, radius=9_000_000.0)
jw.poll_status()
check("not even on a very large body", jw.position_coarse() is False, jw.position_step_m())
check("each has its own line in the log", [r.get("vehicle") for r in steps()] == ["ship", "srv"],
      steps())
check("the ship's touchdown point is still the journal's",
      near((jw.ship_down or {}).get("lat"), 3.012345), jw.ship_down)
event(timestamp="2026-12-01T10:30:00Z", event="Liftoff", PlayerControlled=True,
      Body="Made Up 1 a", Latitude=3.012345, Longitude=lon)
status(SHIP, 3.02, lon)
jw.poll()
check("Liftoff ends it", jw.ship_down is None, jw.ship_down)
status(SHIP | LANDED, 3.04, lon)
jw.poll()
check("with no Touchdown position, Status.json's is used as before",
      near((jw.ship_down or {}).get("lat"), 3.04), jw.ship_down)

print("\n-- marking --")


class Game:
    has_position = True
    lat, lon, radius_m = 3.02, 44.0, 1_000_000.0
    detected_type = "Alexandrite"

    def __init__(self, coarse):
        self._coarse = coarse

    def position_coarse(self):
        return self._coarse

    def position_step_m(self):
        return 349.07 if self._coarse else 8.7


class App:
    def __init__(self, coarse):
        self.game = Game(coarse)
        self.said = []


IM.reply = lambda app, kind, title, detail="", text=None, via="": app.said.append((kind, text))
app = App(True)
words = IM.coarse_words(app.game)
check("a coarse position is said in plain words, with the figure",
      "350 m" in words and "Rhino" in words, words)
check("it never says to board anything", "board" not in words.lower(), words)
check("a fine position says nothing", IM.coarse_words(Game(False)) == "")
check("a reader with no meter says nothing", IM.coarse_words(object()) == "")
got = IM.mark(app, {"commodity": "Alexandrite", "amount": "High", "density": "High", "rigs": "3"})
check("a deposit is not marked at a coarse position", got is None and app.said
      and app.said[-1][0] == "warn" and "350 m" in (app.said[-1][1] or ""), app.said)
with open(os.path.join(REPO, "edsmt.py"), encoding="utf-8") as handle:
    source = handle.read()
check("MARK DEPOSIT asks the same", "IM.coarse_words(state)" in source)

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
