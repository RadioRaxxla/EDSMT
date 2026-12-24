"""1.204: the journal counts behind the badges.

    python tests/test_1204_badgetally.py
"""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-tally-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

import badgetally as BT     # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


def ev(name, t="12:00:00", **kw):
    return json.dumps(dict({"timestamp": "2024-03-01T%sZ" % t, "event": name}, **kw)).encode()


def write(folder, name, lines, torn=b""):
    with open(os.path.join(folder, name), "wb") as handle:
        handle.write(b"".join(line + b"\n" for line in lines) + torn)


FOLDER, STORE = os.path.join(TMP, "journals"), os.path.join(TMP, BT.FILE)
os.makedirs(FOLDER)
ONE = "Journal.2024-03-01T120000.01.log"
scan = ev("Scan", PlanetClass="Icy body", SystemAddress=1, BodyID=4, BodyName="Secret Place 1")
write(FOLDER, ONE, [
    ev("Fileheader", part=1), ev("Commander", Name="Example"), ev("LoadGame", Commander="Example"),
    ev("FSDJump", StarSystem="Secret Place"), ev("FSDJump", StarSystem="Secret Place"),
    ev("Touchdown", PlayerControlled=True), ev("Touchdown", PlayerControlled=False), ev("Touchdown"),
    scan, scan, ev("Scan", StarType="M", SystemAddress=1, BodyID=0),
    ev("WingJoin", "12:10:00", Others=[{"Name": "A Friend"}]), ev("WingAdd", "12:11:00", Name="Another"),
    ev("WingLeave", "12:20:00"), ev("SRVDestroyed"), ev("EjectCargo", Type="gold", Type_Localised="FSDJump"),
    ev("PowerplayDefect", FromPower="X", ToPower="Y"),
    ev("Powerplay", Power="Y", Rank=57, Merits=1, TimePledged=3000000), ev("PowerplayRank", Power="Y", Rank=58),
], torn=ev("FSDJump"))

got = BT.tally(FOLDER, STORE, "Example")
check("jumps, and a torn last line held back", got["jumps"] == 2, got)
check("your own landings only", got["landings"] == 2, got)
check("planets only, one body once", got["scans"] == 1, got)
check("wing joins, and the time in the wing", got["wing_joins"] == 1 and got["wing"] ==
      [["2024-03-01T12:10:00Z", "2024-03-01T12:20:00Z"]], got)
check("wrecks, ejects, defects", (got["wrecks"], got["ejects"], got["defects"]) == (1, 1, 1), got)
check("rank and time pledged: the highest", (got["rank"], got["pledged_s"]) == (58, 3000000), got)
with open(STORE, encoding="utf-8") as handle:
    kept = handle.read()
check("no name and no place is kept", not any(w in kept for w in
      ("Example", "Secret", "Friend", "Another", "Icy", "gold")), kept)
check("again: nothing counted twice", BT.tally(FOLDER, STORE, "Example") == got)

with open(os.path.join(FOLDER, ONE), "ab") as handle:
    handle.write(b"\n")
check("the torn line, once whole, is counted", BT.tally(FOLDER, STORE, "Example")["jumps"] == 3)

# A later part names nobody: it is the part before's. It began in a wing.
write(FOLDER, "Journal.2024-03-01T120000.02.log",
      [ev("Fileheader", "13:00:00", part=2), ev("FSDJump", "13:01:00"), ev("WingLeave", "13:05:00")])
write(FOLDER, "Journal.2024-03-02T120000.01.log",
      [ev("Fileheader", part=1), ev("LoadGame", Commander="Alt"), ev("FSDJump"), ev("FSDJump"),
       ev("FSDJump"), ev("FSDJump")])
got = BT.tally(FOLDER, STORE, "CMDR example")
check("two commanders: only your own journals", got["jumps"] == 4, got)
check("a wing carried over a part ends at the leave",
      ["2024-03-01T13:00:00Z", "2024-03-01T13:05:00Z"] in got["wing"], got["wing"])
check("the other commander gets theirs", BT.tally(FOLDER, STORE, "Alt")["jumps"] == 4)
check("not knowing who you are, none of two", BT.tally(FOLDER, STORE, "")["jumps"] == 0)
os.remove(os.path.join(FOLDER, "Journal.2024-03-02T120000.01.log"))
check("a journal tidied away still counts", BT.tally(FOLDER, STORE, "Alt")["jumps"] == 4)
check("no folder is no trouble", BT.tally(None, os.path.join(TMP, "none.json"), "x")["jumps"] == 0)

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
