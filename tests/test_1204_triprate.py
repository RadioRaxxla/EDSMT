"""1.204: the whole-trip rate beside the mining one - credits and merits an
hour from leaving the station (or the login), search and flight included.

    python tests/test_1204_triprate.py
"""
import faulthandler
import os
import sys
import tempfile

faulthandler.dump_traceback_later(300, exit=True)
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-trip1204-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["XDG_DATA_HOME"] = os.path.join(TMP, "xdg")
os.environ["HOME"] = TMP

import survey as SV        # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


check("the session file has a trip_from column", "trip_from" in SV.SESSION_FIELDS)

# The figures alone.
row = {"started": "2026-12-16T10:00:00Z", "ended": "2026-12-16T11:00:00Z",
       "trip_from": "2026-12-16T09:00:00Z", "paused": "0"}
check("an hour mining in a two-hour trip: trip is 2 h", abs(SV.trip_hours(row) - 2.0) < 1e-6, SV.trip_hours(row))
check("the mining hours are unchanged", abs(SV.session_hours(row) - 1.0) < 1e-6)
paused = dict(row, paused="1800")
check("a pause is left out of the trip too", abs(SV.trip_hours(paused) - 1.5) < 1e-6, SV.trip_hours(paused))
old = dict(row, trip_from="")
check("an old row with no trip start: trip = session", SV.trip_hours(old) == SV.session_hours(old))
odd = dict(row, trip_from="2026-12-16T10:30:00Z")
check("a trip start after the session start never shortens it", SV.trip_hours(odd) >= SV.session_hours(odd))

# The books: an undocking, then the session opened on the planet.
book = SV.Earnings(os.path.join(TMP, "books"))
book._track("Location", {"event": "Location", "when": "2026-12-16T08:00:00Z", "docked": True})
check("the login starts a trip", book._trip_from == "2026-12-16T08:00:00Z", book._trip_from)
book._track("Undocked", {"event": "Undocked", "when": "2026-12-16T09:00:00Z"})
check("leaving the station starts the trip again", book._trip_from == "2026-12-16T09:00:00Z", book._trip_from)
book._track("Location", {"event": "Location", "when": "2026-12-16T09:40:00Z"})
check("a relog in the middle of the trip keeps the trip", book._trip_from == "2026-12-16T09:00:00Z", book._trip_from)
run = book.start("Sys", "Sys 1 a", "CMDR Test", when="2026-12-16T10:00:00Z")
check("a session opened in the trip keeps its start", run.get("trip_from") == "2026-12-16T09:00:00Z", run)
late = SV.Earnings(os.path.join(TMP, "books2"))
late._track("Undocked", {"event": "Undocked", "when": "2026-12-15T09:00:00Z"})
run2 = late.start("Sys", "Sys 1 a", "CMDR Test", when="2026-12-16T10:00:00Z")
check("an undocking a day before is not this trip", not run2.get("trip_from"), run2)
late._track("Location", {"event": "Location", "when": "2026-12-16T11:00:00Z"})
check("the next day's login starts a new trip", late._trip_from == "2026-12-16T11:00:00Z", late._trip_from)

# The words on the Earnings window.
try:
    import edsmt as A
except Exception as exc:   # noqa: BLE001
    print("  FAIL  the app did not load: %s" % exc)
    sys.exit(1)
est = {"hours": 1.0, "trip_hours": 2.0, "value": 2_000_000.0, "cr_hr": 2_000_000.0,
       "trip_cr_hr": 1_000_000.0, "trip_merits_hr": 50.0}
words = A.trip_rate_words(est)
check("the whole-trip rate is shown beside the mining one",
      "Whole trip" in words and A.credits_text(1_000_000.0) in words and "50 merits/hr" in words, words)
check("no value: nothing said", A.trip_rate_words(dict(est, value=0)) == "")
check("a trip no longer than the mining: nothing said",
      A.trip_rate_words(dict(est, trip_hours=1.0)) == "")
check("no merits: no merits words", "merits" not in A.trip_rate_words(dict(est, trip_merits_hr=None)))
src = open(os.path.join(REPO, "edsmt.py"), encoding="utf-8").read()
check("the session estimate works out the trip", "SV.trip_hours(run)" in src and "trip_cr_hr=" in src)
check("the Earnings line carries it", "value += trip_rate_words(est)" in src)

print("Everything passed." if not fails else "%d FAILED" % len(fails))
raise SystemExit(1 if fails else 0)
