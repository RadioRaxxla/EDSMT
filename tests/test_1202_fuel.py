"""1.202: SRV fuel reads the Rhino's own tank.

STATUS said "SRV fuel 0.00 t" in a Rhino with fuel in it. In the Rhino the
game writes the fuel to Status.json as

    "Fuel": {"FuelMain": 0.000000, "FuelReservoir": 0.465703}

and the line read FuelMain alone. The line now reads the tank the fuel is
in: FuelMain where the game puts it there, FuelReservoir where it does not.

    xvfb-run -a -s "-screen 0 1920x1200x24" python3.12 tests/test_1202_fuel.py
"""
import faulthandler
import io
import json
import os
import sys
import tempfile
import types

faulthandler.dump_traceback_later(300, exit=True)
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-fuel1202-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["XDG_DATA_HOME"] = os.path.join(TMP, "xdg")
os.environ["HOME"] = TMP

import statuslines as STL    # noqa: E402
import journal as JN         # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


def read(*parts):
    with io.open(os.path.join(REPO, *parts), encoding="utf-8") as handle:
        return handle.read()


print("== which tank ==")
check("the Rhino: nothing in FuelMain, the fuel in FuelReservoir",
      STL.srv_fuel(0.0, 0.465703) == 0.465703, STL.srv_fuel(0.0, 0.465703))
check("a buggy that reports in FuelMain is read from there",
      STL.srv_fuel(0.4, 0.0) == 0.4, STL.srv_fuel(0.4, 0.0))
check("an empty tank is nought, not nothing", STL.srv_fuel(0.0, 0.0) == 0.0, STL.srv_fuel(0.0, 0.0))
check("FuelMain alone, as older builds of the game wrote it", STL.srv_fuel(0.3, None) == 0.3)
check("FuelReservoir alone", STL.srv_fuel(None, 0.2) == 0.2)
check("the game has not said", STL.srv_fuel(None, None) is None)
check("rubbish is not a reading", STL.srv_fuel("x", {}) is None)
check("and the line says it", STL.fuel_line(True, STL.srv_fuel(0.0, 0.465703)) == ("0.47 t", False),
      STL.fuel_line(True, STL.srv_fuel(0.0, 0.465703)))

print("== the reader takes both from Status.json ==")
GAME = os.path.join(TMP, "journal")
os.makedirs(GAME)
with open(os.path.join(GAME, "Journal.2026-11-25T170000.01.log"), "w", encoding="utf-8") as handle:
    handle.write(json.dumps({"timestamp": "2026-11-25T17:00:00Z", "event": "Fileheader", "part": 1}) + "\n")
    handle.write(json.dumps({"timestamp": "2026-11-25T17:00:01Z", "event": "Commander",
                             "FID": "F1", "Name": "Tester"}) + "\n")
IN_SRV = JN.FLAG_IN_SRV | (1 << 21)          # in the SRV, with a position
RHINO = {"timestamp": "2026-11-25T17:22:00Z", "event": "Status", "Flags": IN_SRV, "Flags2": 0,
         "Fuel": {"FuelMain": 0.000000, "FuelReservoir": 0.465703},
         "Latitude": -37.9387, "Longitude": -143.4447, "Heading": 10, "Altitude": 2,
         "BodyName": "HIP 29200 3 a", "PlanetRadius": 1200000.0}
with open(os.path.join(GAME, "Status.json"), "w", encoding="utf-8") as handle:
    handle.write(json.dumps(RHINO))
reader = JN.JournalWatcher(GAME)
reader.poll()
check("in the SRV", reader.in_srv is True, reader.in_srv)
check("FuelMain as written", reader.fuel_main == 0.0, reader.fuel_main)
check("FuelReservoir as written", reader.fuel_reservoir == 0.465703, getattr(reader, "fuel_reservoir", "missing"))
low = dict(RHINO, Flags=IN_SRV | JN.FLAG_LOW_FUEL, Fuel={"FuelMain": 0.0, "FuelReservoir": 0.04})
with open(os.path.join(GAME, "Status.json"), "w", encoding="utf-8") as handle:
    handle.write(json.dumps(low))
reader.poll()
check("a later rewrite is read", reader.fuel_reservoir == 0.04 and reader.low_fuel is True,
      (reader.fuel_reservoir, reader.low_fuel))
with open(os.path.join(GAME, "Status.json"), "w", encoding="utf-8") as handle:
    handle.write(json.dumps({"timestamp": "t", "event": "Status", "Flags": 0}))
reader.poll()
check("a Status.json with no Fuel is no reading", reader.fuel_main is None and reader.fuel_reservoir is None,
      (reader.fuel_main, reader.fuel_reservoir))

print("== the app's STATUS line, in the Rhino ==")
import edsmt as E            # noqa: E402

watcher = types.SimpleNamespace(in_srv=True, fuel_main=0.0, fuel_reservoir=0.465703, low_fuel=False, power="")
app = types.SimpleNamespace(settings={"overlay_status_tph": False, "overlay_status_merits": False,
                                      "overlay_status_fill": False},
                            watcher=watcher, earnings=None)
app.fill_lines = lambda run=None, now=None: {}
app.best_status_text = lambda now=None: None      # the Best to mine line (1.204)
lines = E.EDSMT.status_lines(app)
check("0.47 t, not 0.00 t", lines.get("fuel") == ("0.47 t", False), lines)
watcher.fuel_reservoir, watcher.low_fuel = 0.04, True
check("LOW when the game's own flag is up", E.EDSMT.status_lines(app).get("fuel") == ("0.04 t  LOW", True),
      E.EDSMT.status_lines(app))
watcher.in_srv = False
check("no line out of the SRV", "fuel" not in E.EDSMT.status_lines(app), E.EDSMT.status_lines(app))

print("== the guide ==")
check("the guide says where the figure comes from in plain words",
      "the Rhino's own tank" in read("docs", "GUIDE.md"), "docs/GUIDE.md")

print("FAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
