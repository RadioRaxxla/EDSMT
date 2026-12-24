"""1.204: mining missions - the tonnes still to mine, less what is delivered
and what is aboard, from journals in the shape the game writes them.

    python tests/test_1204_miningmissions.py
"""
import calendar
import json
import os
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-missions-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["XDG_DATA_HOME"] = os.path.join(TMP, "xdg")
os.environ["HOME"] = TMP

import miningmissions as MMS  # noqa: E402

fails = []
NOW = calendar.timegm((2026, 12, 23, 20, 0, 0))


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else "   <-- %r" % (extra,)))
    if not cond:
        fails.append(label)


def stamp(hours):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(NOW + hours * 3600))


def taken(number, symbol, count, at, ends=48, name="Mission_Mining_name", **more):
    return dict({"timestamp": stamp(at), "event": "MissionAccepted", "Faction": "Ega Mining",
                 "Name": name, "LocalisedName": "Mine", "Commodity": "$%s_Name;" % symbol,
                 "Commodity_Localised": symbol, "Count": count, "DestinationSystem": "Ega",
                 "DestinationStation": "Bell Port", "Expiry": stamp(ends), "Wing": False,
                 "Reward": 1000, "MissionID": number}, **more)


def depot(number, delivered, total, at, kind="Deliver", **more):
    return dict({"timestamp": stamp(at), "event": "CargoDepot", "MissionID": number,
                 "UpdateType": kind, "StartMarketID": 0, "EndMarketID": 1,
                 "ItemsCollected": 0, "ItemsDelivered": delivered,
                 "TotalItemsToDeliver": total, "Progress": 0.0}, **more)


def roster(at, *ids):
    return {"timestamp": stamp(at), "event": "Missions", "Failed": [], "Complete": [],
            "Active": [{"MissionID": n, "Name": name, "PassengerMission": False, "Expires": 9}
                       for n, name in ids]}


MINE = "Mission_Mining_name"
print("== the book ==")
book = MMS.Book()
for event in (taken(1, "Bertrandite", 120, -9), taken(2, "Bertrandite", 30, -8, ends=5),
              taken(3, "Monazite", 10, -8), taken(4, "Tea", 50, -8, name="Mission_Delivery_name"),
              depot(1, 40, 120, -5, CargoType="Bertrandite", Count=40)):
    book.see(event, "Bea")
rows, unknown = book.running("Bea", NOW)
got = MMS.lines(rows, {"Bertrandite": 25, "Water": 9})
check("a delivery mission is not a mining one", len(rows) == 3 and not unknown, rows)
check("one line a material, the most left first", [r["commodity"] for r in got] == ["Bertrandite", "Monazite"], got)
line = got[0]
check("asked for, delivered, aboard and left", (line["missions"], line["asked"], line["delivered"],
      line["aboard"], line["left"]) == (2, 150, 40, 25, 85), line)
check("the one ending first gives the time", MMS.time_left(line["expires"], NOW) == "5h 0m")
check("and where", line["where"] == ["Bell Port, Ega"])
check("another commander's are not shown", book.running("Jameson", NOW)[0] == [])
version = book.version
book.see(depot(1, 40, 120, -5, CargoType="Bertrandite", Count=40), "Bea")
book.see(depot(1, 10, 120, -7, CargoType="Bertrandite", Count=10), "Bea")
check("read twice, or an older one read later, changes nothing", book.version == version
      and book.missions["1"]["delivered"] == 40)
book.see(depot(1, 60, 120, -4, kind="WingUpdate"), "Bea")
check("a wingmate's delivery counts", book.missions["1"]["delivered"] == 60
      and book.missions["1"]["commodity"] == "Bertrandite")
check("enough aboard: nothing left to mine, hand it in",
      MMS.left_words(MMS.lines(rows, {"Monazite": 12})[-1]) == "none - hand in 10 t")
for number, event in ((1, "MissionCompleted"), (2, "MissionAbandoned"), (3, "MissionFailed")):
    book.see({"timestamp": stamp(-1), "event": event, "MissionID": number, "Name": MINE}, "Bea")
check("done, dropped and failed ones go", book.running("Bea", NOW)[0] == [])
book.see(taken(5, "Monazite", 10, -30, ends=-1), "Bea")
check("one that ran out goes", book.running("Bea", NOW)[0] == [])

book = MMS.Book()
book.see(taken(1, "Monazite", 10, -9), "Bea")
book.see(roster(-2, (7, MINE), (8, "Mission_Courier_name")), "Bea")
rows, unknown = book.running("Bea", NOW)
check("not in the game's list at login: gone; one with no details is counted", not rows and unknown == 1)
check("and said", "1 more mining mission is running" in MMS.unknown_words(unknown))
book.see(depot(7, 5, 50, -1, CargoType="Monazite", Count=5), "Bea")
rows, unknown = book.running("Bea", NOW)
check("its first delivery fills it in", unknown == 0 and MMS.lines(rows, {})[0]["left"] == 45, rows)
book.see(depot(9, 5, 50, -1, CargoType="Tea", Count=5), "Bea")
check("a delivery for some other mission is not shown", len(book.running("Bea", NOW)[0]) == 1)

print("== older journals, and the file ==")
folder = os.path.join(TMP, "journals")
os.makedirs(folder)


def write(name, events, when):
    path = os.path.join(folder, name)
    with open(path, "w", encoding="utf-8") as handle:
        handle.writelines(json.dumps(event) + "\r\n" for event in events)
    os.utime(path, (when, when))


who = {"timestamp": stamp(-40), "event": "Commander", "FID": "F1", "Name": "Bea"}
write("Journal.2026-12-22T040000.01.log", [who, taken(1, "Monazite", 100, -39)], NOW - 39 * 3600)
write("Journal.2026-12-23T100000.01.log", [who, roster(-10, (1, MINE)), depot(1, 30, 100, -9)],
      NOW - 9 * 3600)
write("Journal.2026-01-01T100000.01.log", [who, taken(2, "Ruby", 5, -39)], NOW - 200 * 86400)
data = os.path.join(TMP, "data")
book = MMS.Book(data)
book.learn_folder(folder, now=NOW)
left = MMS.lines(book.running("Bea", NOW)[0], {})
check("taken on one evening, delivered on another", [(r["commodity"], r["left"]) for r in left] == [("Monazite", 70)], left)
again = MMS.Book(data)
check("kept for the next start", again.missions == book.missions and again.rosters == book.rosters)
before = again.version
again.learn_folder(folder, now=NOW)
check("a journal is read once", again.version == before)
with open(os.path.join(data, MMS.FILE), "w", encoding="utf-8") as handle:
    handle.write("{broken")
check("a damaged file is read as empty", MMS.Book(data).missions == {})

print("== the reader and the page ==")
now = time.time()
NOW = int(now)
write("Journal.2027-01-01T100000.01.log",
      [who, {"timestamp": stamp(-1), "event": "LoadGame", "Commander": "Bea", "Ship": "Type9"},
       taken(11, "Monazite", 60, -1), depot(11, 20, 60, -0.5)], now)
import edsmt as A  # noqa: E402

os.makedirs(os.path.dirname(A.SETTINGS_FILE), exist_ok=True)
with open(A.SETTINGS_FILE, "w", encoding="utf-8") as handle:
    json.dump({"asked_to_share": True, "welcome_seen_version": A.APP_VERSION,
               "journal_dir": folder}, handle)
app = A.EDSMT()
app.updates.check = lambda *a, **k: None
app.share = lambda record, tonnes=None: None
said = []
app.say = lambda text, colour=None: said.append(text)
app.tick = lambda: None
app.watcher.set_directory(folder)
app.watcher.poll()
app.hold_now = lambda: {"Monazite": 15}
lines, note = app.mining_missions()
check("the live journal's mission, with what is aboard taken off",
      [(r["commodity"], r["asked"], r["delivered"], r["left"]) for r in lines] == [("Monazite", 60, 20, 25)], (lines, note))
window = A.EarningsWindow(app)
window.live()
table = window.missions_table
check("Earnings lists it", window.missions_box.winfo_manager() and table.row_count() == 1
      and [c[0] for c in window._mission_cells(table.payload(0))][:6]
      == ["Monazite", "1", "60 t", "20 t", "15 t", "25 t"], window._mission_cells(lines[0]))
app.mission_book.see({"timestamp": stamp(0), "event": "MissionCompleted", "MissionID": 11}, "Bea")
window.live()
check("handed in: the section goes", not window.missions_box.winfo_manager())
app.destroy()
print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
