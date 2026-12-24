"""1.204: deposits are matched by the game's system address and body id.

A body was known by its system and body names alone. Now a deposit also
keeps the game's own numbers for the system and the body, read from the
journal, and with both in hand they decide: two systems that share a name
are two systems, and a deposit recorded before keeps being found by name.

    python tests/test_1204_bodyid.py
"""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-bodyid-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

import journal as JN     # noqa: E402
import survey as SV      # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


print("\n-- the numbers read --")
check("an address as text or number", SV.game_id("123") == 123 and SV.game_id(7) == 7)
check("nothing, a blank, junk or a bool is no number",
      SV.game_id(None) is None and SV.game_id("") is None and SV.game_id("x") is None
      and SV.game_id(True) is None)
check("kept as digits, or blank", SV.id_text(42) == "42" and SV.id_text(None) == "")
check("the deposit file has the two columns",
      "system_address" in SV.DEPOSIT_FIELDS and "body_id" in SV.DEPOSIT_FIELDS)

print("\n-- the same body --")
a = {"system": "Col 285 Sector AB-C", "body": "A 1", "system_address": "100", "body_id": "5"}
check("both numbers decide, whatever the names say",
      SV.same_body(a, {"system": "renamed", "body": "other", "system_address": 100, "body_id": 5}))
check("the same names under two addresses are two bodies",
      not SV.same_body(a, dict(a, system_address="101")))
check("another body id in the same system is another body", not SV.same_body(a, dict(a, body_id="6")))
check("an old record with no numbers is matched by name",
      SV.same_body({"system": "col 285 sector ab-c", "body": "a 1"}, a))

print("\n-- the store --")
store = SV.Survey(os.path.join(TMP, "store"))
old = store.add_deposit(system="Twin", body="Twin 1", commodity="Bauxite", lat="1", lon="1")
new = store.add_deposit(system="Twin", body="Twin 1", commodity="Gallite", lat="2", lon="2",
                        system_address="900", body_id="3")
other = store.add_deposit(system="Twin", body="Twin 1", commodity="Iridium", lat="3", lon="3",
                          system_address="901", body_id="3")
check("a deposit keeps the numbers it was recorded with",
      new["system_address"] == "900" and new["body_id"] == "3")
found = [d["commodity"] for d in store.at("Twin", "Twin 1", address=900, body_id=3)]
check("with the numbers: the deposit that has them, and the old one by name, not the other system's",
      sorted(found) == ["Bauxite", "Gallite"], found)
found = [d["commodity"] for d in store.at("Twin", "Twin 1")]
check("without them: every deposit by name, as before", len(found) == 3, found)

print("\n-- the journal --")
folder = os.path.join(TMP, "journal")
os.makedirs(folder)
events = [
    {"timestamp": "2026-12-21T10:00:00Z", "event": "Fileheader", "part": 1, "gameversion": "4.4"},
    {"timestamp": "2026-12-21T10:00:01Z", "event": "FSDJump", "StarSystem": "Twin",
     "SystemAddress": 900, "StarPos": [0, 0, 0]},
    {"timestamp": "2026-12-21T10:05:00Z", "event": "ApproachBody", "StarSystem": "Twin",
     "SystemAddress": 900, "Body": "Twin 1", "BodyID": 3},
]
with open(os.path.join(folder, "Journal.2026-12-21T100000.01.log"), "w", encoding="utf-8") as fh:
    for event in events:
        fh.write(json.dumps(event) + "\n")
reader = JN.JournalWatcher(folder)
reader.poll()
check("the reader has the system address", reader.system_address == 900, reader.system_address)
check("and the body id of the body we are at", reader.body_id == 3,
      (reader.body, getattr(reader, "body_ids", None)))

with open(os.path.join(REPO, "edsmt.py"), encoding="utf-8") as handle:
    src = handle.read()
check("a deposit is recorded with both numbers",
      'system_address=SV.id_text(getattr(state, "system_address", None))' in src
      and 'body_id=SV.id_text(getattr(state, "body_id", None))' in src)

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
