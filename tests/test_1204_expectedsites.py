"""1.204: a body's own count of mining locations beside the ones logged, and
the session and its split between two Rhinos as the journal alone tells them.

    python tests/test_1204_expectedsites.py
"""
import json
import os
import sys
import tempfile
import types

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-expected-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

import journal as JN      # noqa: E402
import survey as SV       # noqa: E402
import edsmt as APP       # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


folder = os.path.join(TMP, "journals")
os.makedirs(folder)
PATH = os.path.join(folder, "Journal.2026-12-20T200000.01.log")


def emit(clock, name, **fields):
    with open(PATH, "a", encoding="utf-8") as handle:
        handle.write(json.dumps(dict({"timestamp": "2026-12-20T%sZ" % clock, "event": name}, **fields)) + "\n")


emit("20:00:00", "Fileheader", part=1, gameversion="4.4.1.1")
emit("20:00:01", "LoadGame", Commander="Jameson", Ship="PantherClipper", ShipID=7)
emit("20:00:02", "Location", StarSystem="Ega", SystemAddress=9, Body="Ega 1", BodyType="Planet",
     Docked=False, StarPos=[1, 2, 3])
reader = JN.JournalWatcher(folder)
reader.no_log = True
books = SV.Earnings(os.path.join(TMP, "books"))


def poll():
    for _ in range(3):
        reader.poll()
        for note in reader.drain_runs():
            books.observe(note)


class App:
    expected_sites = APP.EDSMT.expected_sites
    mining_count = APP.EDSMT.mining_count
    follow_body = APP.EDSMT.follow_body

    def __init__(self):
        self.watcher, self.drawn, self._known_body, self._known_world = reader, 0, ("Ega", "Ega 1"), ""

    def here(self):
        return "Ega", "Ega 1"

    def planet_class(self):
        return ""

    def refresh_locations(self):
        self.drawn += 1

    refresh_deposits = refresh_commodities = remember_body = lambda self, *_a: None


print("\n-- how many the game counted --")
poll()
app = App()
rows = [{"location": "1"}, {"location": "2"}, {"location": " 2"}]
check("not mapped: nothing is said", app.expected_sites("Ega 1", rows) == "")
app.follow_body()
check("and nothing is redrawn", app.drawn == 0)
emit("20:01:00", "SAASignalsFound", BodyName="Ega 1", SystemAddress=9, BodyID=1, Signals=[
    {"Type": "$PlanetaryMiningLocation_Name;", "Type_Localised": "Emplacement minier", "Count": 7},
    {"Type": "$SAA_SignalType_Geological;", "Type_Localised": "Geological", "Count": 3}])
poll()
check("the count is the mining locations only, by the symbol", app.expected_sites("Ega 1", rows)
      == "2 of 7 mining locations logged - 5 still to find", app.expected_sites("Ega 1", rows))
app.follow_body()
app.follow_body()
check("the list is redrawn once when the count comes in", app.drawn == 1, app.drawn)
check("nothing logged yet", app.expected_sites("Ega 1", []).startswith("0 of 7"))
check("all of them", SV.expected_line(7, 7) == "7 of 7 mining locations logged - that is all of them")
check("one of one", SV.expected_line(1, 1).startswith("1 of 1 mining location logged"))
check("more logged than counted is said plainly", SV.expected_line(8, 7) == "8 logged - the game counts 7 mining locations here")
check("another body: nothing", app.expected_sites("Ega 2", []) == "")
check("no reader: nothing, no crash", types.MethodType(APP.EDSMT.mining_count, object())("Ega 1") == 0)

print("\n-- the session, and which Rhino dug what --")
emit("20:10:00", "LaunchSRV", SRVType="mev_rhino", SRVType_Localised="SRV Rhino", ID=98, PlayerControlled=True)
poll()
check("the Rhino out is not a session yet", books.rhino is None)
emit("20:20:00", "MiningRefined", Type="$platinum_name;", Type_Localised="Platin")
emit("20:20:01", "MiningRefined", Type="$platinum_name;", Type_Localised="Platin")
poll()
check("the first tonne starts it", books.rhino is not None and books.rhino["started"] == "2026-12-20T20:20:00Z"
      and books.rhino["started_by"] == "refined", books.sessions)
emit("20:30:00", "Disembark", SRV=True, ID=98, OnPlanet=True)
emit("20:31:00", "LaunchSRV", SRVType="mev_rhino", SRVType_Localised="SRV Rhino", ID=99, PlayerControlled=True)
emit("20:40:00", "MiningRefined", Type="$osmium_name;", Type_Localised="Osmium")
emit("20:50:00", "DockSRV", SRVType="mev_rhino", ID=99)
poll()
got = [(p["id"], p["mined"]) for p in SV.rhino_split(books.sessions[-1])]
check("each Rhino by its own ID", got == [("98", {"Platinum": 2}), ("99", {"Osmium": 1})], got)

with open(os.path.join(REPO, "edsmt.py"), encoding="utf-8") as handle:
    source = handle.read()
check("the signals list shows it", "expected = self.expected_sites(body, rows)" in source)
print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
