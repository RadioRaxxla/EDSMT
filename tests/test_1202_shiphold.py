"""1.202: EDSMT never tells anyone to board the ship while mining.

From play, 26 November: the Ship full card said "capacity out of date - board
the ship". Boarding the ship takes every rig left on the surface with it, and
the rigs are lost. The journal already says what moved to the ship without
anyone boarding (CargoTransfer, "to ship: Iridium:72"), so the card is kept
from that, and when it cannot give a figure it says so and says when it will.

    xvfb-run -a -s "-screen 0 1920x1200x24" python3.12 tests/test_1202_shiphold.py
"""
import faulthandler
import io
import json
import os
import re
import sys
import tempfile

faulthandler.dump_traceback_later(300, exit=True)
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-shiphold1203-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["XDG_DATA_HOME"] = os.path.join(TMP, "xdg")
os.environ["HOME"] = TMP

import journal as JN         # noqa: E402
import journalrows as JR     # noqa: E402
import shiphold as SH       # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


def at(h, m, s):
    return "2026-11-26T%02d:%02d:%02dZ" % (h, m, s)


def world(name, events):
    folder = os.path.join(TMP, name)
    os.makedirs(folder)
    with open(os.path.join(folder, "Journal.2026-11-26T020000.01.log"), "w", encoding="utf-8") as fh:
        for event in events:
            fh.write(json.dumps(event) + "\n")
    return folder


HEAD = [{"timestamp": at(2, 0, 0), "event": "Fileheader", "part": 1, "gameversion": "4.4.1.1"},
        {"timestamp": at(2, 0, 0), "event": "Commander", "Name": "Raxxla One", "FID": "F1"},
        {"timestamp": at(2, 0, 0), "event": "LoadGame", "Ship": "panthermkii", "ShipID": 5}]
LOADOUT = {"timestamp": at(2, 0, 1), "event": "Loadout", "Ship": "panthermkii", "ShipID": 5,
           "CargoCapacity": 1239}
LAUNCH = {"timestamp": at(2, 10, 0), "event": "LaunchSRV", "SRVType": "mev_rhino",
          "SRVType_Localised": "SRV Rhino", "ID": 105, "PlayerControlled": True}


def transfer(when, tonnes):
    return {"timestamp": when, "event": "CargoTransfer", "Transfers": [
        {"Type": "iridium", "Type_Localised": "Iridium", "Count": tonnes, "Direction": "toship"}]}


def card_of(folder):
    reader = JN.JournalWatcher(folder)
    reader.poll()
    return reader, SH.hold_card(reader, SH.CapacityBook())


print("== transfers raise the ship's figure, with no boarding ==")
known = world("known", HEAD + [LOADOUT,
              {"timestamp": at(2, 5, 0), "event": "Cargo", "Vessel": "Ship", "Count": 300},
              LAUNCH, transfer(at(2, 20, 0), 72), transfer(at(2, 30, 0), 50)])
reader, card = card_of(known)
check("300 t aboard when the Rhino was dropped, then 72 and 50 moved: 422 t",
      card["known"] and card["tonnes"] == 422 and card["title"] == "SHIP 422/1239 t", card)
check("no DockSRV was needed", reader.rhino_out is True)

print("== the card never asks for boarding ==")
unseen = world("unseen", HEAD + [LOADOUT, LAUNCH, transfer(at(2, 20, 0), 51)])
_r, card_u = card_of(unseen)
check("a total never stated reads as counted, not as an order",
      card_u["title"] == "SHIP +51 t this trip" and card_u["detail"] == SH.HOLD_COUNTED, card_u)
nothing = world("nothing", HEAD + [LOADOUT, LAUNCH])
_r, card_n = card_of(nothing)
check("with nothing moved yet it says so plainly", card_n["detail"] == SH.HOLD_NOT_SEEN, card_n)
nocap = world("nocap", HEAD + [{"timestamp": at(2, 5, 0), "event": "Cargo", "Vessel": "Ship", "Count": 300}, LAUNCH])
_r, card_c = card_of(nocap)
check("a capacity not known says so and says when it will be read",
      card_c["detail"] == SH.CAPACITY_LATER and "next time the game reports the ship's loadout" in card_c["detail"], card_c)
reader_s, _x = card_of(known)
reader_s.ship_total = 5000
card_s = SH.hold_card(reader_s)
check("a figure past the capacity is the same: capacity said unknown, no boarding",
      card_s["stale"] and card_s["detail"] == SH.CAPACITY_LATER, card_s)

print("== logging in aboard the Rhino does not forget the ship ==")
# From play, 28 November: a relog with the Rhino out. The game's LoadGame
# then names the Rhino as the "ship" (its own ID), there is no Loadout, and
# Cargo is the Rhino's. That was read as another ship, the hold was
# forgotten, and the card asked for boarding - which loses every rig out.


def second_file(folder, events):
    path = os.path.join(folder, "Journal.2026-11-26T030000.01.log")
    with open(path, "w", encoding="utf-8") as fh:
        for event in events:
            fh.write(json.dumps(event) + "\n")
    later = os.path.getmtime(os.path.join(folder, "Journal.2026-11-26T020000.01.log")) + 60
    os.utime(path, (later, later))


def relog(name, login, location, extra=()):
    folder = world(name, HEAD + [LOADOUT,
                   {"timestamp": at(2, 5, 0), "event": "Cargo", "Vessel": "Ship", "Count": 300},
                   LAUNCH, transfer(at(2, 20, 0), 72)])
    reader = JN.JournalWatcher(folder)
    reader.poll()
    second_file(folder, [
        {"timestamp": at(3, 0, 0), "event": "Fileheader", "part": 1, "gameversion": "4.4.1.1"},
        {"timestamp": at(3, 0, 0), "event": "Commander", "Name": "Raxxla One", "FID": "F1"},
        dict(login, timestamp=at(3, 0, 1), event="LoadGame"),
        dict(location, timestamp=at(3, 0, 2), event="Location", StarSystem="Ega", Body="Ega 1"),
    ] + list(extra))
    for _ in range(3):
        reader.poll()
    return reader


RHINO_LOGIN = {"Ship": "MEV_Rhino", "Ship_Localised": "SRV Rhino", "ShipID": 120, "ShipName": "", "ShipIdent": ""}
back = relog("relog-rhino", RHINO_LOGIN, {"InSRV": True, "Docked": False},
             [{"timestamp": at(3, 0, 3), "event": "Cargo", "Vessel": "SRV", "Count": 4},
              transfer(at(3, 10, 0), 50)])
card_b = SH.hold_card(back, SH.CapacityBook())
check("the second journal was read", back.srv_total == 4, back.srv_total)
check("the ship is still the ship, not the Rhino", back.ship_id == 5 and back.ship_type == "panthermkii",
      (back.ship_id, back.ship_type))
check("its hold is still known and the next transfer is added: 300 + 72 + 50",
      card_b["known"] and card_b["tonnes"] == 422, card_b)
check("against the ship's own capacity", card_b["title"] == "SHIP 422/1239 t", card_b["title"])
# The name alone is not relied on: the game's Location says where you are.
odd = relog("relog-odd", dict(RHINO_LOGIN, Ship="SomeNewRover", ShipID=121), {"InSRV": True, "Docked": False})
check("an SRV the app has no name for is known by the game saying you are in one",
      odd.ship_id == 5 and odd.ship_total == 372, (odd.ship_id, odd.ship_total))
foot = relog("relog-foot", {"Ship": "UtilitySuit_Class1", "ShipID": 4293000001}, {"OnFoot": True, "Docked": False})
check("logging in on foot keeps it too", foot.ship_id == 5 and foot.ship_total == 372, (foot.ship_id, foot.ship_total))
other = relog("relog-ship", {"Ship": "anacondamkii", "ShipID": 116}, {"Docked": True, "Taxi": False},
              [{"timestamp": at(3, 0, 4), "event": "Loadout", "Ship": "anacondamkii", "ShipID": 116,
                "CargoCapacity": 96}])
check("logging in aboard another ship is another ship: its hold is not the old one's",
      other.ship_id == 116 and other.ship_total is None, (other.ship_id, other.ship_total))
check("SRV names are matched by the game's symbol, not its words",
      JR.login_is_ship({"Ship": "mev_rhino"}) is False and JR.login_is_ship({"Ship": "MEV_Rhino"}) is False
      and JR.login_is_ship({"Ship": "TestBuggy"}) is False and JR.login_is_ship({"Ship": "panthermkii"}) is True
      and JR.login_is_ship({"Ship": "TacticalSuit_Class3"}) is False and JR.login_is_ship({}) is True)

print("== nothing in the tree says it ==")
PATTERN = re.compile(r"\b(re-?)?board(ing)?\s+(the|your|my)?\s*ship\b|\bBOARD SHIP\b"
                     r"|\b(dock|return|go back|fly back|get back)\b[^\"'\n]{0,20}\bto (the|your) ship\b", re.I)
# The spoken hint for the phrase "Board the ship" is said only with every rig
# up (voicecues.py), when there is nothing left on the surface to lose.
# 1.203: voicewords.py holds the other voices' words of that same hint, said
# by the same cue; checked below to be that hint and nothing else.
ALLOWED = {"voice.py", "voicecues.py", "voicewords.py"}
# 1.204: with rigs still down EDSMT warns that going aboard removes them
# (CHANGELOG, "A warning before boarding with rigs down"). That warning and
# the comment over it name boarding without telling anyone to do it. These two
# lines, word for word, and no other.
WARNS = {("rigplan.py", "# Boarding the ship takes every rig off the ground. The game says nothing, so"),
         ("edsmt.py", 'self.say("Rig(s) %s still down. Boarding the ship removes every rig - "')}
hits = []
for root, dirs, files in os.walk(REPO):
    dirs[:] = [d for d in dirs if d not in ("tests", "tools", "build", "__pycache__", ".git")]
    for name in files:
        if not name.endswith(".py") or name in ALLOWED:
            continue
        with io.open(os.path.join(root, name), encoding="utf-8") as handle:
            for number, line in enumerate(handle, 1):
                if PATTERN.search(line) and (name, line.strip()) not in WARNS:
                    hits.append("%s:%d: %s" % (name, number, line.strip()[:90]))
check("no Python file tells the commander to board the ship", not hits, hits)
import voicewords as _VW   # noqa: E402
_boarding = sorted("%s %s" % (voice, name) for voice, files in _VW.WORDS.items()
                   for name, words in files.items() if PATTERN.search(words))
check("in the other voices only the Board the ship hint says it, said with every rig up",
      _boarding and all(n.split()[1].split("/")[-1].startswith("hint_board_ship") for n in _boarding)
      and all("rig" in _VW.WORDS[n.split()[0]][n.split()[1]].lower() for n in _boarding), _boarding)
with io.open(os.path.join(REPO, "voicecues.py"), encoding="utf-8") as handle:
    cues = handle.read()
check("the one spoken hint is only ever scheduled with the rigs up",
      cues.count('_schedule("hint_board_ship"') == 2
      and "self.rigs_up and self.ship_landed" in cues and 'cue == "rigs_all_up"' in cues)

print("== EDSMT started fresh, with the newest journal logged in aboard the Rhino ==")
# From play, 28 November: the game was started with the commander in the
# Rhino, then EDSMT. The newest journal names no ship (LoadGame says
# "MEV_Rhino", no Loadout, Cargo is the Rhino's), so a new reader knew
# neither the ship nor its hold. It reads the one journal before, once.
FRESH_FIRST = HEAD + [LOADOUT,
                      {"timestamp": at(2, 5, 0), "event": "Cargo", "Vessel": "Ship", "Count": 300},
                      LAUNCH, transfer(at(2, 20, 0), 72)]


def fresh(name, first=FRESH_FIRST, login=RHINO_LOGIN, location=None, extra=(), second=True):
    folder = world(name, first)
    if second:
        second_file(folder, [
            {"timestamp": at(3, 0, 0), "event": "Fileheader", "part": 1, "gameversion": "4.4.1.1"},
            {"timestamp": at(3, 0, 0), "event": "Commander", "Name": "Raxxla One", "FID": "F1"},
            dict(login, timestamp=at(3, 0, 1), event="LoadGame"),
            dict(location or {"InSRV": True, "Docked": False}, timestamp=at(3, 0, 2),
                 event="Location", StarSystem="Ega", Body="Ega 1"),
            {"timestamp": at(3, 0, 3), "event": "Cargo", "Vessel": "SRV", "Count": 4},
        ] + list(extra))
    reader = JN.JournalWatcher(folder)
    for _ in range(3):
        reader.poll()
    return reader


new = fresh("fresh", extra=[transfer(at(3, 10, 0), 50)])
card_f = SH.hold_card(new, SH.CapacityBook())
check("a new reader knows the ship: ID 5, a Panther",
      new.ship_id == 5 and new.ship_type == "panthermkii", (new.ship_id, new.ship_type))
check("and its capacity, 1239 t", new.cargo_capacity == 1239 and new.capacities.get(5, (0,))[0] == 1239,
      (new.cargo_capacity, new.capacities))
check("and its hold with the 50 t moved since: 300 + 72 + 50 = 422", new.ship_total == 422, new.ship_total)
check("so the card reads it, with no boarding", card_f["known"] and card_f["title"] == "SHIP 422/1239 t", card_f)
check("the Rhino's own hold is the newest journal's", new.srv_total == 4, new.srv_total)
only = fresh("fresh-once")
check("without a transfer yet the hold is the earlier journal's 372", only.ship_total == 372, only.ship_total)
odd_f = fresh("fresh-odd", login=dict(RHINO_LOGIN, Ship="SomeNewRover", ShipID=121))
check("an SRV the app has no name for, told by Location, is the same",
      odd_f.ship_id == 5 and odd_f.ship_total == 372, (odd_f.ship_id, odd_f.ship_total))
foot_f = fresh("fresh-foot", login={"Ship": "UtilitySuit_Class1", "ShipID": 4293000001},
               location={"OnFoot": True, "Docked": False})
check("and on foot", foot_f.ship_id == 5 and foot_f.ship_total == 372, (foot_f.ship_id, foot_f.ship_total))

swapped = fresh("fresh-swap", first=FRESH_FIRST + [
    {"timestamp": at(2, 40, 0), "event": "Loadout", "Ship": "python", "ShipID": 9, "CargoCapacity": 200}])
check("the earlier journal ends in another ship: that ship, its capacity, the hold unknown",
      swapped.ship_id == 9 and swapped.cargo_capacity == 200 and swapped.ship_total is None,
      (swapped.ship_id, swapped.cargo_capacity, swapped.ship_total))
nocargo = fresh("fresh-nocargo", first=HEAD + [LOADOUT, LAUNCH])
check("the earlier journal has no Cargo for the ship: the ship is known, the hold is not",
      nocargo.ship_id == 5 and nocargo.cargo_capacity == 1239 and nocargo.ship_total is None,
      (nocargo.ship_id, nocargo.cargo_capacity, nocargo.ship_total))
alone = JN.JournalWatcher(world("fresh-alone", [
    {"timestamp": at(3, 0, 0), "event": "Fileheader", "part": 1, "gameversion": "4.4.1.1"},
    dict(RHINO_LOGIN, timestamp=at(3, 0, 1), event="LoadGame"),
    {"timestamp": at(3, 0, 2), "event": "Location", "InSRV": True, "StarSystem": "Ega"}]))
for _ in range(3):
    alone.poll()
check("with no journal before, nothing is invented", alone.ship_id is None and alone.ship_total is None, (alone.ship_id, alone.ship_total))

# Only the one journal before is read: a third, older journal is never opened.
three = world("fresh-three", [
    {"timestamp": at(1, 0, 0), "event": "Fileheader", "part": 1, "gameversion": "4.4.1.1"},
    {"timestamp": at(1, 0, 0), "event": "Commander", "Name": "Raxxla One", "FID": "F1"},
    {"timestamp": at(1, 0, 1), "event": "LoadGame", "Ship": "panthermkii", "ShipID": 5},
    LOADOUT, {"timestamp": at(1, 5, 0), "event": "Cargo", "Vessel": "Ship", "Count": 999}])
middle = os.path.join(three, "Journal.2026-11-26T025000.01.log")
with open(middle, "w", encoding="utf-8") as fh:
    for event in [{"timestamp": at(2, 50, 0), "event": "Fileheader", "part": 1, "gameversion": "4.4.1.1"},
                  dict(RHINO_LOGIN, timestamp=at(2, 50, 1), event="LoadGame"),
                  {"timestamp": at(2, 50, 2), "event": "Location", "InSRV": True, "StarSystem": "Ega"}]:
        fh.write(json.dumps(event) + "\n")
base_t = os.path.getmtime(os.path.join(three, "Journal.2026-11-26T020000.01.log"))
os.utime(middle, (base_t + 30, base_t + 30))
second_file(three, [
    {"timestamp": at(3, 0, 0), "event": "Fileheader", "part": 1, "gameversion": "4.4.1.1"},
    dict(RHINO_LOGIN, timestamp=at(3, 0, 1), event="LoadGame"),
    {"timestamp": at(3, 0, 2), "event": "Location", "InSRV": True, "StarSystem": "Ega"}])
deep = JN.JournalWatcher(three)
for _ in range(3):
    deep.poll()
check("never more than the one journal before: it names no ship, so none is known",
      deep.ship_id is None and deep.ship_total is None, (deep.ship_id, deep.ship_total))
check("previous_journal names the one before, by modification time",
      JN.previous_journal(three, os.path.join(three, "Journal.2026-11-26T030000.01.log")) == os.path.abspath(middle))

print("FAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
