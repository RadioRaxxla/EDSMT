"""1.204: crew credit - a streamer's week as counts, for the weekly page.
Off unless switched on; counted only while live and mining; numbers and the
channel's login only, never a viewer's name. Nothing here uses the network.

    python tests/test_1204_crewcredit.py
"""
import calendar
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-crew-")

import crewcredit as CC   # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


def at(year, month, day, hour=12):
    return calendar.timegm((year, month, day, hour, 0, 0))


MON, SUN, NEXT = at(2026, 12, 21), at(2026, 12, 27, 23), at(2026, 12, 28, 0)

print("== the week ==")
check("Monday to Sunday is one week", CC.week_of(MON) == CC.week_of(SUN) == "2026-W52", CC.week_of(MON))
check("the next Monday is the next", CC.week_of(NEXT) == "2026-W53", CC.week_of(NEXT))
check("a week at the turn of the year keeps its own year",
      CC.week_of(at(2027, 1, 1)) == "2026-W53", CC.week_of(at(2027, 1, 1)))

print("== only when asked, live and mining ==")
on, off = {CC.SETTING: True}, {CC.SETTING: False}
check("on, live and mining counts", CC.counting(on, True, True))
check("switched off does not", not CC.counting(off, True, True))
check("not live does not", not CC.counting(on, False, True))
check("not mining does not", not CC.counting(on, True, False))
check("no settings at all does not", not CC.counting(None, True, True))

print("== counting ==")
book = CC.CrewLedger(TMP)
check("a new book has nothing", book.week(MON) == {"followers": 0, "subs": 0, "raids": 0, "sessions": 0})
check("a session is counted", book.note_session("s1", MON))
check("once, however often it is told", not book.note_session("s1", MON + 60))
check("the next one is another", book.note_session("s2", MON + 7200))
for kind in ("follow", "follow", "sub", "resub", "raid"):
    book.note(kind, MON)
book.note("gift", MON, amount=5)
check("followers, subscriptions and raids each have a count",
      book.week(MON) == {"followers": 2, "subs": 7, "raids": 1, "sessions": 2}, book.week(MON))
check("a cheer is not crew", not book.note("cheer", MON) and book.week(MON)["subs"] == 7)
check("nor anything unknown", not book.note("anything", MON) and not book.note(None, MON))
check("a gift of none still counts one", book.note("gift", MON, amount=0) and book.week(MON)["subs"] == 8)
check("next week starts from nothing", book.week(NEXT)["followers"] == 0)

print("== what is kept ==")
check("it saves", book.save() and os.path.isfile(os.path.join(TMP, CC.FILE)))
with open(os.path.join(TMP, CC.FILE), encoding="utf-8") as handle:
    text = handle.read()
kept = json.loads(text)
check("only weeks of numbers and the session counted",
      set(kept) == {"weeks", "session"}
      and all(isinstance(v, int) for row in kept["weeks"].values() for v in row.values()), text)
again = CC.CrewLedger(TMP)
check("and reads back the same", again.week(MON) == book.week(MON))
check("a session counted before a restart is not counted again", not again.note_session("s2", MON + 9000))
check("nothing to save, nothing written", not again.save())
for n in range(6):
    again.note("follow", MON + n * 7 * 86400)
again.save()
check("old weeks are dropped", len(CC.CrewLedger(TMP).weeks) == CC.KEEP_WEEKS)
with open(os.path.join(TMP, CC.FILE), "w", encoding="utf-8") as handle:
    handle.write("{ not json")
check("a broken file is an empty book, not an error", CC.CrewLedger(TMP).week(MON)["followers"] == 0)
with open(os.path.join(TMP, CC.FILE), "w", encoding="utf-8") as handle:
    json.dump({"weeks": {"2026-W52": {"followers": "9", "subs": -4, "raids": None, "names": ["x"]},
                         "rubbish": {"followers": 1}}}, handle)
odd = CC.CrewLedger(TMP)
check("odd values are made whole numbers and anything else is left out",
      odd.weeks == {"2026-W52": {"followers": 9, "subs": 0, "raids": 0, "sessions": 0}}, odd.weeks)

print("== what is sent ==")
figures = CC.build("TheStreamer", book, MON)
check("the week, the channel and the counts",
      figures == {"week": "2026-W52", "login": "thestreamer", "sessions": 2,
                  "crew": {"followers": 2, "subs": 8, "raids": 1}}, figures)
check("nothing else", set(figures) == {"week", "login", "sessions", "crew"}
      and set(figures["crew"]) == set(CC.COUNTS))
for bad in ("", None, "has space", "x" * 26, "semi;colon", "https://twitch.tv/x"):
    check("no credit for a login like %r" % (bad,), CC.build(bad, book, MON) is None)
check("the line the weekly page shows",
      CC.line(figures) == "on stream: twitch.tv/thestreamer - 2 sessions, 11 new crew", CC.line(figures))
check("one session reads as one",
      CC.line({"login": "a", "sessions": 1, "crew": {}}) == "on stream: twitch.tv/a - 1 session, 0 new crew")
check("no line without a channel", CC.line({}) == "" and CC.line(None) == "")

print("== when ==")
fresh = CC.CrewLedger(None)
check("nothing counted, nothing to send", not CC.due(fresh, MON))
fresh.note("follow", MON)
check("something counted is due", CC.due(fresh, MON))
fresh.sent, fresh.unsent = MON, False
check("not again until something new", not CC.due(fresh, MON + 3600))
fresh.note("raid", MON + 60)
check("and then not more often than the gap", not CC.due(fresh, MON + 61)
      and CC.due(fresh, MON + CC.SEND_EVERY_S))

print("== switched off ==")
book.forget()
check("the counts go", book.week(MON)["followers"] == 0 and not book.weeks)
check("and the file", not os.path.exists(os.path.join(TMP, CC.FILE)))
check("with no folder it keeps nothing on disk", CC.CrewLedger(None).save() is False)

print("== the switch, the counts and the sending ==")
sent = []
crew = CC.Crew(TMP, send=lambda cmdr, figures: (sent.append((cmdr, figures)), True)[1])
OFF, ON = {CC.SETTING: False}, {CC.SETTING: True}
check("switched off: nothing counted, sent or written",
      crew.step(OFF, "Jay", "jay_live", True, True, "s1", MON) == "" and not sent
      and not crew.event("follow", None, MON) and not os.path.exists(os.path.join(TMP, CC.FILE)))
check("switched on but not live: nothing counts",
      crew.step(ON, "Jay", "jay_live", False, True, "s1", MON) == "" and not crew.event("follow", None, MON)
      and not sent)
check("live but not mining: nothing counts",
      crew.step(ON, "Jay", "jay_live", True, False, "s1", MON) == "" and not crew.event("raid", 30, MON))
check("live and mining: the session is counted and the figures go up",
      crew.step(ON, "Jay", "jay_live", True, True, "s1", MON) == "sent"
      and sent[-1] == ("Jay", {"week": "2026-W52", "login": "jay_live", "sessions": 1,
                               "crew": {"followers": 0, "subs": 0, "raids": 0}}), sent)
check("events count now", crew.event("follow", None, MON + 5) and crew.event("gift", 5, MON + 6)
      and crew.event("raid", 30, MON + 7) and not crew.event("cheer", 100, MON + 8))
check("not sent again inside the gap", crew.step(ON, "Jay", "jay_live", True, True, "s1", MON + 60) == ""
      and len(sent) == 1)
check("and sent after it, with the new counts",
      crew.step(ON, "Jay", "jay_live", True, True, "s1", MON + CC.SEND_EVERY_S) == "sent"
      and sent[-1][1]["crew"] == {"followers": 1, "subs": 5, "raids": 1} and sent[-1][1]["sessions"] == 1,
      sent[-1])
check("nothing new, nothing sent", crew.step(ON, "Jay", "jay_live", True, True, "s1", MON + 5000) == ""
      and len(sent) == 2)
check("the counts are in the file", os.path.exists(os.path.join(TMP, CC.FILE)))
check("no commander's name yet, nothing sent",
      (crew.event("follow", None, MON + 6000), crew.step(ON, "", "jay_live", True, True, "s1", MON + 6000))[1] == ""
      and len(sent) == 2)
check("no channel signed in, nothing sent", crew.step(ON, "Jay", "", True, True, "s1", MON + 6000) == ""
      and len(sent) == 2)
check("switched off: the counts go and the figures are taken down",
      crew.step(OFF, "Jay", "jay_live", True, True, "s1", MON + 7000) == "cleared"
      and sent[-1] == ("Jay", None) and not os.path.exists(os.path.join(TMP, CC.FILE))
      and not crew.ledger.weeks)
check("once", crew.step(OFF, "Jay", "jay_live", True, True, "s1", MON + 7010) == "" and len(sent) == 3)
with open(os.path.join(TMP, CC.FILE), "w", encoding="utf-8") as handle:
    json.dump({"weeks": {"2026-W52": {"followers": 3}}}, handle)
late = CC.Crew(TMP, send=lambda cmdr, figures: (sent.append((cmdr, figures)), True)[1])
check("found off at start with counts left: they go, and are taken down once the commander is known",
      late.step(OFF, "", "", False, False, "", MON) == "cleared" and len(sent) == 3
      and late.step(OFF, "Jay", "", False, False, "", MON + 5) == "" and sent[-1] == ("Jay", None)
      and len(sent) == 4)

print("== a map with no place for it yet ==")
quiet = CC.Crew(None, send=lambda cmdr, figures: (sent.append((cmdr, figures)), True)[1])
quiet.step(ON, "Jay", "jay_live", True, True, "s2", MON)
count = len(sent)
check("an answer that is fine says nothing", quiet.answer(True, "{}") == "")
check("trouble that is not a missing page says nothing and is tried again",
      quiet.answer(False, "the map is having trouble at its end (HTTP 503)") == "" and not quiet.missing)
said = quiet.answer(False, "the map replied HTTP 404.")
check("a missing page: one plain line", said == CC.MISSING and "404" not in said and "HTTP" not in said, said)
check("said once", quiet.answer(False, "the map replied HTTP 404.") == "")
quiet.event("follow", None, MON + 5)
check("and nothing more is sent, on or off",
      quiet.step(ON, "Jay", "jay_live", True, True, "s2", MON + 9000) == ""
      and quiet.step(OFF, "Jay", "jay_live", True, True, "s2", MON + 9001) == "cleared"
      and len(sent) == count, len(sent) - count)

print("== the rules ==")
with open(os.path.join(REPO, "crewcredit.py"), encoding="utf-8") as handle:
    source = handle.read()
check("it has nowhere to keep a name", "user_name" not in source and "user_login" not in source)
check("no window and no network of its own",
      not any(word in source for word in ("import tkinter", "customtkinter", "import urllib", "import socket")))

print("\nFAILURES: %d" % len(fails))
raise SystemExit(1 if fails else 0)
