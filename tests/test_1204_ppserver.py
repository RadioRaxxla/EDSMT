"""1.204: Powerplay systems from the community map join the record.

The map's rows fill in systems the journal has not been to. Each is flagged
as coming from the map, with when it was seen. A row never takes the place
of a journal reading as new as it or newer, a row over a week old is not
used, and the record drops map rows once they pass a week. The network call
is handed in, so no server is needed here.

    python tests/test_1204_ppserver.py
"""
import json
import os
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-ppserver-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

import powerplay as PW    # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


NOW = 1797000000.0            # a fixed "now"


def stamp(days=0.0, hours=0.0):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ",
                         time.gmtime(NOW - days * 86400 - hours * 3600))


def jump(system, when, power="Aisling Duval", state="Fortified", pos=(0.0, 0.0, 0.0)):
    return PW.system_note({"event": "FSDJump", "timestamp": when, "StarSystem": system,
                           "SystemAddress": 42, "StarPos": list(pos),
                           "ControllingPower": power, "PowerplayState": state,
                           "Powers": [power]})


def server_row(system, when, power="Zemina Torval", state="Stronghold", **extra):
    row = {"system": system, "x": 10.0, "y": 0.0, "z": 0.0,
           "controlling_power": power, "state": state, "powers": [power],
           "progress": 0.5, "reinforcement": 100, "undermining": 7,
           "updated_at": when}
    row.update(extra)
    return row


print("\n-- a map row read --")
entry = PW.server_entry(server_row("Col 285 Sector AB-C", "2026-12-10T10:00:00+00:00"))
check("flagged as from the map", entry and entry["source"] == PW.SERVER, entry)
check("power, state, figures and position kept",
      entry["power"] == "Zemina Torval" and entry["state"] == "Stronghold"
      and entry["progress"] == 0.5 and entry["reinforcement"] == 100
      and entry["undermining"] == 7 and (entry["x"], entry["y"], entry["z"]) == (10.0, 0.0, 0.0),
      entry)
check("the map's time read as a journal time", entry["seen"] == "2026-12-10T10:00:00Z", entry)
check("a row with no system is not used", PW.server_entry({"power": "X"}) is None)
check("a row with nothing of Powerplay is not used",
      PW.server_entry({"system": "Sol", "x": 0, "y": 0, "z": 0}) is None)
check("a position as a list is read",
      PW.server_entry({"system": "A", "power": "Yuri Grom", "pos": [1, 2, 3],
                       "seen": "2026-12-10T10:00:00Z"})["z"] == 3.0)

print("\n-- never over a newer journal reading --")
book = PW.PowerBook(os.path.join(TMP, "one"))
book.observe(jump("Shared", stamp(hours=1)))
before = book.entry("Shared")
got = PW.merge_server(book, [server_row("Shared", stamp(hours=5))], NOW)
check("an older map row leaves the journal reading alone",
      got == 0 and book.entry("Shared") == before, book.entry("Shared"))
got = PW.merge_server(book, [server_row("Shared", stamp(hours=1))], NOW)
check("one of the same age does too", got == 0 and book.entry("Shared") == before)
got = PW.merge_server(book, [server_row("Shared", stamp(hours=0.5))], NOW)
now_entry = book.entry("Shared")
check("a newer map row replaces it, flagged",
      got == 1 and now_entry["power"] == "Zemina Torval" and PW.is_server(now_entry), now_entry)
book.observe(jump("Shared", stamp(hours=2)))
check("an older journal reading read later does not undo the newer map row",
      book.entry("Shared")["power"] == "Zemina Torval")
book.observe(jump("Shared", stamp(hours=0.1)))
check("a newer journal reading takes over, and is the journal's again",
      book.entry("Shared")["power"] == "Aisling Duval"
      and not PW.is_server(book.entry("Shared")), book.entry("Shared"))

print("\n-- an undated journal reading is kept --")
book.systems["undated"] = {"system": "Undated", "power": "Yuri Grom", "state": "Exploited",
                           "seen": ""}
check("a map row does not replace it",
      PW.merge_server(book, [server_row("Undated", stamp(hours=1))], NOW) == 0
      and book.entry("Undated")["power"] == "Yuri Grom")

print("\n-- age --")
book2 = PW.PowerBook(os.path.join(TMP, "two"))
got = PW.merge_server(book2, [server_row("Old", stamp(days=8)),
                              server_row("Undated row", ""),
                              server_row("Fresh", stamp(days=2)),
                              server_row("Ahead", "2099-01-01T00:00:00Z")], NOW)
check("a week-old and an undated row are not used; fresh and future ones are",
      got == 2 and book2.entry("Old") is None and book2.entry("Undated row") is None
      and book2.entry("Fresh") is not None and book2.entry("Ahead") is not None, book2.systems)
check("a row dated ahead of now counts as seen now",
      book2.entry("Ahead")["seen"] == stamp(), book2.entry("Ahead"))
later = NOW + 6 * 86400
check("map rows past a week are dropped", PW.drop_stale_server(book2, later) == 1
      and book2.entry("Fresh") is None and book2.entry("Ahead") is not None)
book2.observe(jump("Mine", stamp(days=300)))
check("journal entries are never dropped for age",
      PW.drop_stale_server(book2, NOW + 30 * 86400) == 1 and book2.entry("Mine") is not None)

print("\n-- the position is kept when the row has none --")
book3 = PW.PowerBook(os.path.join(TMP, "three"))
book3.observe(jump("Placed", stamp(days=3), pos=(5.0, 6.0, 7.0)))
row = server_row("Placed", stamp(hours=1))
for axis in "xyz":
    row.pop(axis)
PW.merge_server(book3, [row], NOW)
check("x, y, z from the journal", book3.position("Placed") == (5.0, 6.0, 7.0),
      book3.entry("Placed"))
check("and the address", book3.entry("Placed").get("address") == 42)

print("\n-- the ranges use map systems --")
book4 = PW.PowerBook(os.path.join(TMP, "four"))
book4.observe({"kind": "pledge", "event": "Powerplay", "power": "Zemina Torval",
               "when": stamp(days=1)})
book4.observe(jump("Target", stamp(hours=3), power="", state="Unoccupied",
                   pos=(15.0, 0.0, 0.0)))
book4.systems["target"]["powers"] = []
PW.merge_server(book4, [server_row("Anchor", stamp(hours=2))], NOW)
anchor, gap, covered = book4.nearest_anchor("Target")
check("a Stronghold known only from the map covers a system 5 Ly away",
      anchor and anchor["system"] == "Anchor" and covered and round(gap, 1) == 5.0,
      (anchor, gap, covered))

print("\n-- the answer and the table --")
book5 = PW.PowerBook(os.path.join(TMP, "five"))
message = json.dumps({"count": 1, "systems": [server_row("Answered", stamp(hours=1))]})
check("a failure merges nothing", PW.take_server_answer(book5, False, message, NOW) == 0)
check("junk merges nothing", PW.take_server_answer(book5, True, "not json", NOW) == 0)
rev = book5.revision
check("the answer is merged, and the record says it changed",
      PW.take_server_answer(book5, True, message, NOW) == 1 and book5.revision > rev
      and book5.dirty)
rows = PW.system_rows(book5, "Answered")
check("the row says where it came from", rows and rows[0]["source"] == PW.SERVER, rows)
note = PW.row_note(rows[0], NOW)
check("and the table says so with its age", note.startswith("community map, seen"), note)
check("a line under the table counts them", "1 from the community map" in PW.server_line(rows))
book5.save()
again = PW.PowerBook(os.path.join(TMP, "five"))
check("the flag survives a save", PW.is_server(again.entry("Answered")))

print("\n-- asking, handed the call --")
asked = []


def call(**kw):
    asked.append(kw)
    return True


last = PW.ask_server(call, (1.0, 2.0, 3.0), 0.0, NOW)
check("asked once, near here, under the tag the app routes",
      last == NOW and asked and asked[0]["tag"] == PW.SERVER_TAG
      and asked[0]["near"] == (1.0, 2.0, 3.0), asked)
check("not again within a quarter of an hour",
      PW.ask_server(call, (1.0, 2.0, 3.0), last, NOW + 60) == last and len(asked) == 1)
check("nowhere to ask from: not asked", PW.ask_server(call, None, 0.0, NOW) == 0.0)
check("not connected: the time is not moved on",
      PW.ask_server(lambda **kw: False, "Sol", 0.0, NOW) == 0.0)

print("\n-- the app routes the answer --")
src = open(os.path.join(REPO, "edsmt.py"), encoding="utf-8").read()
check("the app takes the tag and merges", "tag == PW.SERVER_TAG" in src
      and "PW.take_server_answer(" in src and "app.ask_power_server()" in src)

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
