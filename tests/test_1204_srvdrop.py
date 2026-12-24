"""1.204: the reader keeps the targeted mining location across an SRV drop
from a hover, and works from a journal folder that is a network share.

Two checks on the real reader, with made-up journal and status files in a
temporary folder (never the game's):

  1. The ship hovers with a mining location targeted, and the Rhino is
     dropped from the hover. No Touchdown is written. The location stays
     targeted from the ship to the SRV, a new target replaces it, and nothing
     is invented from a Touchdown that never came.
  2. The journal folder reached through a share's kind of path: the path is
     used as given, files that all carry the same stamp are put in order by
     their names, a share that goes away for a moment is waited out without
     a fault or a line read twice, and a line cut in half by a slow share is
     joined up when the rest arrives.

A real UNC path (\\\\server\\share) is a Windows path. The folder is first
reached through a link, which exercises the same open, list and stat calls.
It is then named by a \\\\server\\share string, with Windows' own path rules
and a stand-in for the share behind them, so no real share is needed.

    python tests/test_1204_srvdrop.py
"""
import json
import ntpath
import os
import sys
import tempfile
import types

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-srvdrop-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["XDG_DATA_HOME"] = os.path.join(TMP, "xdg")
os.environ["HOME"] = TMP

import journal as JN      # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


SYS, BODY = "Test Sector AB-C d1", "Test Sector AB-C d1 2 e"
HOVER = {"Latitude": 30.10, "Longitude": -172.50, "Heading": 90, "Altitude": 40.0,
         "PlanetRadius": 1200000.0, "BodyName": BODY}
SHIP_HOVERING = JN.FLAG_IN_MAIN_SHIP | JN.FLAG_HAS_LATLONG
IN_SRV = JN.FLAG_IN_SRV | JN.FLAG_HAS_LATLONG


def at(second):
    return "2026-12-01T10:%02d:%02dZ" % (second // 60, second % 60)


def line(event, second):
    return json.dumps(dict(event, timestamp=at(second))) + "\n"


def target(index):
    return {"Name": "$SAA_Unknown_Signal:#index=%d;" % index, "System": 1, "Body": 2}


def status(folder, flags, destination=None, place=HOVER):
    data = dict(place, Flags=flags, Flags2=0)
    if destination:
        data["Destination"] = destination
    with open(os.path.join(folder, "Status.json"), "w", encoding="utf-8") as handle:
        json.dump(data, handle)


def append(path, text):
    with open(path, "a", encoding="utf-8") as handle:
        handle.write(text)


START = (line({"event": "Fileheader", "part": 1, "gameversion": "4.4.1.1"}, 0)
         + line({"event": "LoadGame", "Commander": "Tester", "FID": "F1"}, 1)
         + line({"event": "Location", "StarSystem": SYS, "Body": BODY, "Docked": False,
                 "Latitude": 30.10, "Longitude": -172.50}, 2)
         + line({"event": "SupercruiseExit", "StarSystem": SYS, "Body": BODY,
                 "BodyType": "Planet", "BodyID": 30}, 3))
DROP = line({"event": "LaunchSRV", "SRVType": "mev_rhino", "SRVType_Localised": "SRV Rhino",
             "Loadout": "galactic", "ID": 98, "PlayerControlled": True}, 20)

print("\n-- the SRV dropped from a hover, no Touchdown --")
GAME = os.path.join(TMP, "game")
os.makedirs(GAME)
JOURNAL = os.path.join(GAME, "Journal.2026-12-01T100000.01.log")
with open(JOURNAL, "w", encoding="utf-8") as handle:
    handle.write(START)
check("the made-up journal holds no Touchdown", "Touchdown" not in START and "Touchdown" not in DROP)
status(GAME, SHIP_HOVERING, target(4))
reader = JN.JournalWatcher(GAME)
reader.poll()
check("hovering: the location targeted from the ship is read", reader.target_signal == "4", reader.target_signal)
check("hovering: the ship is not in the SRV", not reader.in_srv and reader.in_ship)

append(JOURNAL, DROP)
reader.poll()
check("the Rhino is out", reader.rhino_out, reader.rhino_out)
status(GAME, IN_SRV, target(4), dict(HOVER, Altitude=2.0))
reader.poll()
check("in the SRV: still in the SRV", reader.in_srv)
check("the location stays targeted", reader.target_signal == "4" and reader.destination_signal == "4",
      (reader.target_signal, reader.destination_signal))
check("no Touchdown, so no touchdown guess and nothing waiting to be reported",
      reader.touchdown_signal == "" and reader.pending_land is None,
      (reader.touchdown_signal, reader.pending_land))
check("the hover is kept as where the ship is",
      (reader.ship_down or {}).get("lat") == HOVER["Latitude"], reader.ship_down)

status(GAME, IN_SRV, None, dict(HOVER, Altitude=2.0))
reader.poll()
check("the game drops the target in the SRV: the choice is kept, and it says nothing is targeted now",
      reader.target_signal == "4" and reader.destination_signal == "", (reader.target_signal, reader.destination_signal))
status(GAME, IN_SRV, target(7), dict(HOVER, Altitude=2.0))
reader.poll()
check("a new target takes over", reader.target_signal == "7" and reader.destination_signal == "7", reader.target_signal)

print("\n-- the Status.json written before the journal says so --")
GAME2 = os.path.join(TMP, "game2")
os.makedirs(GAME2)
JOURNAL2 = os.path.join(GAME2, "Journal.2026-12-01T100000.01.log")
with open(JOURNAL2, "w", encoding="utf-8") as handle:
    handle.write(START)
status(GAME2, SHIP_HOVERING, target(9))
second = JN.JournalWatcher(GAME2)
second.poll()
status(GAME2, IN_SRV, target(9), dict(HOVER, Altitude=2.0))
second.poll()
append(JOURNAL2, DROP)
second.poll()
check("either order, the target holds", second.target_signal == "9" and second.in_srv, second.target_signal)

print("\n-- a journal folder that is a network share --")
SHARE_REAL = os.path.join(TMP, "server", "share", "Frontier Developments", "Elite Dangerous")
os.makedirs(SHARE_REAL)
MOUNT = os.path.join(TMP, "mnt-share")
os.symlink(os.path.join(TMP, "server", "share"), MOUNT)
SHARE = os.path.join(MOUNT, "Frontier Developments", "Elite Dangerous") + os.sep
found = JN.find_journal_dir(SHARE)
check("the folder is used as given, not rewritten", found == SHARE, found)

old = os.path.join(SHARE_REAL, "Journal.2026-12-01T090000.01.log")
new = os.path.join(SHARE_REAL, "Journal.2026-12-01T100000.01.log")
with open(old, "w", encoding="utf-8") as handle:
    handle.write(line({"event": "LoadGame", "Commander": "Old Session", "FID": "F0"}, 1))
with open(new, "w", encoding="utf-8") as handle:
    handle.write(START)
# A share that reports every file with the same stamp.
for path in (old, new):
    os.utime(path, (1_800_000_000, 1_800_000_000))
status(SHARE_REAL, SHIP_HOVERING, target(3))
remote = JN.JournalWatcher(SHARE)
remote.poll()
check("the newest journal is told by its name when the stamps are all alike",
      remote._journal and remote._journal.endswith("T100000.01.log"), remote._journal)
check("the commander comes from that journal", getattr(remote, "cmdr", "") == "Tester", getattr(remote, "cmdr", ""))
check("Status.json is read over the share", remote.target_signal == "3" and remote.running, remote.target_signal)

# A line cut in half by a slow share is joined when the rest arrives.
half = line({"event": "FSDJump", "StarSystem": "Share System", "StarPos": [1, 2, 3],
             "SystemAddress": 77}, 30)
cut = len(half) // 2
append(new, half[:cut])
remote.poll()
check("half a line changes nothing yet", remote.system != "Share System", remote.system)
append(new, half[cut:])
remote.poll()
check("the rest of the line joins it", remote.system == "Share System", remote.system)

# The share goes away for a poll, and comes back.
real_listdir, real_open = os.listdir, open
state = {"down": True}


def listdir(path="."):
    if state["down"] and str(path).startswith(MOUNT):
        raise OSError(53, "The network path was not found")
    return real_listdir(path)


os.listdir = listdir
try:
    fault = None
    try:
        remote.poll()
    except Exception as exc:   # noqa: BLE001
        fault = exc
    check("a share that is gone for a moment is no fault", fault is None, fault)
    state["down"] = False
finally:
    os.listdir = real_listdir
append(new, line({"event": "FSDJump", "StarSystem": "Second System", "StarPos": [4, 5, 6],
                  "SystemAddress": 78}, 40))
remote.poll()
check("it carries on when the share is back", remote.system == "Second System", remote.system)
pos_before = remote._pos
remote.poll()
check("nothing is read twice", remote._pos == pos_before and remote.system == "Second System")

print("\n-- a \\\\server\\share path, by Windows' rules --")
UNC_ROOT = "\\\\server\\share"
UNC = UNC_ROOT + "\\Saved Games\\Elite Dangerous"
BEHIND = os.path.join(TMP, "behind-the-share")
os.makedirs(os.path.join(BEHIND, "Saved Games", "Elite Dangerous"))
asked = []


def behind(path):
    """The local folder or file standing in for a path on the share."""
    text = ntpath.normpath(str(path))
    asked.append(str(path))
    if text != UNC_ROOT and not text.startswith(UNC_ROOT + "\\"):
        raise FileNotFoundError(2, "not on the share", str(path))
    return os.path.join(BEHIND, *[p for p in text[len(UNC_ROOT):].split("\\") if p])


def on_share(path):
    return str(path).startswith("\\\\") or str(path).startswith("//")


def there(test):
    def answer(path):
        try:
            return test(behind(path))
        except OSError:
            return False
    return answer


share_path = types.SimpleNamespace(**{n: getattr(ntpath, n) for n in ntpath.__all__ if hasattr(ntpath, n)})
share_path.isdir, share_path.isfile = there(os.path.isdir), there(os.path.isfile)
share_path.getsize = lambda path: os.path.getsize(behind(path))
share_path.getmtime = lambda path: os.path.getmtime(behind(path))
share_os = types.SimpleNamespace(**{n: getattr(os, n) for n in dir(os) if not n.startswith("__")})
share_os.path = share_path
share_os.listdir = lambda path: os.listdir(behind(path))
share_os.stat = lambda path: os.stat(behind(path))


def share_open(path, *args, **kwargs):
    return open(behind(path) if on_share(path) else path, *args, **kwargs)


folder = os.path.join(BEHIND, "Saved Games", "Elite Dangerous")
with open(os.path.join(folder, "Journal.2026-12-01T090000.01.log"), "w", encoding="utf-8") as handle:
    handle.write(line({"event": "LoadGame", "Commander": "Old Session", "FID": "F0"}, 1))
with open(os.path.join(folder, "Journal.2026-12-01T100000.01.log"), "w", encoding="utf-8") as handle:
    handle.write(START)
status(folder, SHIP_HOVERING, target(5))
real_os = JN.os
JN.os, JN.open = share_os, share_open
try:
    check("a \\\\server\\share folder is used as given", JN.find_journal_dir(UNC) == UNC, JN.find_journal_dir(UNC))
    unc = JN.JournalWatcher(UNC)
    unc.poll()
    check("its newest journal is read", unc._journal == UNC + "\\Journal.2026-12-01T100000.01.log", unc._journal)
    check("and its Status.json", unc.target_signal == "5" and unc.system == SYS and unc.running,
          (unc.target_signal, unc.system, unc.running))
    check("the journal before it is found, both names in share form",
          JN.previous_journal(UNC, unc._journal) == UNC + "\\Journal.2026-12-01T090000.01.log",
          JN.previous_journal(UNC, unc._journal))
    check("with a slash on the end the server and share are not lost",
          JN.previous_journal(UNC + "\\", unc._journal).startswith(UNC + "\\Journal."),
          JN.previous_journal(UNC + "\\", unc._journal))
    check("nothing is asked for off the share", asked and all(on_share(p) for p in asked),
          [p for p in asked if not on_share(p)][:3])
finally:
    JN.os = real_os
    del JN.open

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
