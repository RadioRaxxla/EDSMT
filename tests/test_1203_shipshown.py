"""1.203: a ship's type is sent and shown by its name, never by the game's symbol.

Reported on 10 December 2026: the Twitch bot called the new Copperhead
"Mediumsmuggler01". The journal names a ship in words only in some events
(LoadGame, ShipyardSwap); after a new ship is bought the first event about it
is a Loadout, which gives the symbol alone ("mediumsmuggler01"). The live
status sent the game's words where it had them and otherwise the bare symbol.

The rule: wherever the app shows or sends a ship's type, it uses the game's
own words when the game gave some, else the app's own name for the symbol;
the bare symbol only for a ship neither knows. It applies to the live status
the bot shows and to the status strip; every place goes through
uichrome.ship_shown.

    python tests/test_1203_shipshown.py
"""
import ast
import json
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)

import journal as JN       # noqa: E402
import uichrome as UC      # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


shown = getattr(UC, "ship_shown", None)
print("== the name to show or send ==")
check("uichrome has ship_shown", callable(shown))
if callable(shown):
    check("the symbol alone, as a Loadout gives it, is the Copperhead",
          shown("mediumsmuggler01", "mediumsmuggler01") == "Copperhead", shown("mediumsmuggler01", "mediumsmuggler01"))
    check("in the case LoadGame writes it too",
          shown("MediumSmuggler01", "MediumSmuggler01") == "Copperhead", shown("MediumSmuggler01", "MediumSmuggler01"))
    check("no words at all: the app's name", shown("", "type9") == "Type-9 Heavy", shown("", "type9"))
    check("the game's own words win when it gave some",
          shown("Panther Clipper Mk II", "PantherMkII") == "Panther Clipper Mk II", shown("Panther Clipper Mk II", "PantherMkII"))
    check("a ship neither knows is shown as the journal names it",
          shown("", "futureship99") == "futureship99" and shown("futureship99", "futureship99") == "futureship99")
    check("nothing at all is nothing", shown("", "") == "" and shown(None, None) == "")

print("== through the journal reader: buying a Copperhead ==")
TMP = tempfile.mkdtemp(prefix="edsmt1203ship-")
try:
    events = [
        {"timestamp": "2026-12-09T21:39:53Z", "event": "Fileheader", "part": 1, "gameversion": "4.5.0.0"},
        {"timestamp": "2026-12-09T21:46:45Z", "event": "LoadGame", "Commander": "Tester", "FID": "F1",
         "Ship": "PantherMkII", "Ship_Localised": "Panther Clipper Mk II", "ShipID": 70, "ShipName": "Crusader"},
        {"timestamp": "2026-12-09T21:47:19Z", "event": "Loadout", "Ship": "panthermkii", "ShipID": 70,
         "ShipName": "Crusader", "CargoCapacity": 1243},
        {"timestamp": "2026-12-09T22:10:24Z", "event": "ShipyardBuy", "ShipType": "mediumsmuggler01",
         "ShipType_Localised": "Copperhead", "ShipPrice": 1, "StoreOldShip": "PantherMkII", "StoreShipID": 70},
        {"timestamp": "2026-12-09T22:10:25Z", "event": "ShipyardNew", "ShipType": "mediumsmuggler01",
         "ShipType_Localised": "Copperhead", "NewShipID": 123},
        {"timestamp": "2026-12-09T22:10:25Z", "event": "Loadout", "Ship": "mediumsmuggler01", "ShipID": 123,
         "ShipName": "", "CargoCapacity": 88},
    ]
    with open(os.path.join(TMP, "Journal.2026-12-09T213959.01.log"), "w", encoding="utf-8") as fh:
        for ev in events:
            fh.write(json.dumps(ev) + "\n")
    reader = JN.JournalWatcher(TMP)
    reader.poll()
    check("the reader has the new ship", str(reader.ship_type).lower() == "mediumsmuggler01", reader.ship_type)
    if callable(shown):
        check("and it is sent as the Copperhead", shown(reader.ship_label, reader.ship_type) == "Copperhead",
              (reader.ship_label, reader.ship_type))
finally:
    shutil.rmtree(TMP, ignore_errors=True)

print("== every place goes through it ==")
source = open(os.path.join(REPO, "edsmt.py"), encoding="utf-8").read()
tree = ast.parse(source)
follow = [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == "follow_now"]
check("the live status is built in one place", len(follow) == 1, len(follow))
if follow:
    text = ast.get_source_segment(source, follow[0]) or ""
    check("the live status sends the ship through ship_shown", "UC.ship_shown(" in text, "no UC.ship_shown in follow_now")
    check("and never the journal's label as it is", 'ship_type=self.journal_value("ship_label")' not in text)
chrome = open(os.path.join(REPO, "uichrome.py"), encoding="utf-8").read()
check("the status strip goes through it too", "ship_shown(" in chrome.split("def ship_shown", 1)[-1])

print()
print("FAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
