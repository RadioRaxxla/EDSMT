"""1.202: "Rhino full" and "Ship full" are real stats.

From play: "the timers are not averaging out over the session - they need to be
REAL STATS". The two cards took the rate of the Rhino load under way, which
swings with the last few minutes, and the t/hr card beside them took the
session's. Now the time to full comes from the session's own average -
tonnes refined this session over the time it has been running, the t/hr
card's figure - so the cards agree. Early in a session, with too little to go
on, the card says so.

    xvfb-run -a -s "-screen 0 1920x1200x24" python3.12 tests/test_1202_fill.py
"""
import faulthandler
import os
import sys
import tempfile
import time
import types

faulthandler.dump_traceback_later(300, exit=True)
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-fill1203-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["XDG_DATA_HOME"] = os.path.join(TMP, "xdg")
os.environ["HOME"] = TMP

import filltimer as FT     # noqa: E402
import survey as SV        # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


try:
    import edsmt as A
except Exception as exc:   # noqa: BLE001
    print("  FAIL  the app did not load: %s" % exc)
    sys.exit(1)


def clock_at(text):
    return time.mktime(time.strptime(text, "%Y-%m-%dT%H:%M:%S")) - time.timezone


class Books:
    paused = False

    def __init__(self, run):
        self.rhino = run


def make_app(run, rhino_t, clock):
    app = types.SimpleNamespace()
    app.earnings = Books(run)
    app.extras = None
    app.merits = None
    app.fill_clock = clock
    app.watcher = types.SimpleNamespace(in_srv=True, srv_total=rhino_t, rhino_out=True, power="")
    app.ship_card = lambda: {"known": True, "tonnes": 300, "capacity": 1227}
    app.best_price = lambda name: (0, None, "")
    app.fill_lines = lambda r=None, now=None, anywhere=False: A.EDSMT.fill_lines(app, r, now, anywhere)
    app.session_estimate = lambda r: A.EDSMT.session_estimate(app, r)
    return app


# A session that started at 17:00 and has mined 90 t by 18:00 - in bursts and
# pauses, which is all the totals know.
RUN = {"id": "s1", "started": "2026-11-28T17:00:00Z", "ended": "2026-11-28T17:58:00Z",
       "mined": "Iridium:90", "sold": "", "earned": "0", "closed": ""}
NOW = clock_at("2026-11-28T18:00:00")


def clock_with_swing(rate_t_per_min):
    """A fill clock whose load under way is going at a very different rate."""
    clock = FT.FillClock()
    clock.note(0, NOW - 700)
    clock.note(2, NOW - 600)
    clock.note(2 + int(rate_t_per_min * 10), NOW - 5)
    return clock


print("== the time to full is the session's average ==")
check("the clock's own rate is far from the session's (so this test can tell)",
      abs((clock_with_swing(8).rate(NOW) or 0) - 90.0) > 100, clock_with_swing(8).rate(NOW))
average = SV.tonnes_per_hour(dict(RUN, ended="2026-11-28T18:00:00Z"))
check("the session average is 90 t over 60 min", abs(average - 90.0) < 0.01, average)
for label, clock in (("a fast load under way", clock_with_swing(8)), ("an idle one", clock_with_swing(0)),
                     ("no clock", None)):
    app = make_app(RUN, 40, clock)
    lines = app.fill_lines(RUN, NOW, anywhere=True)
    want_rhino = "in %s  40/72 t" % FT.span_text((72 - 40) / average * 3600.0)
    want_ship = "in %s  300/1227 t" % FT.span_text((1227 - 300 - 40) / average * 3600.0)
    check("Rhino full is remaining tonnes over the average, with %s" % label, lines.get("rhino") == want_rhino,
          (lines.get("rhino"), want_rhino))
    check("Ship full is the same, with %s" % label, lines.get("ship") == want_ship, (lines.get("ship"), want_ship))

print("== the cards agree with each other ==")
app = make_app(RUN, 40, clock_with_swing(8))
view = A.current_session(app, [], now=NOW)
cards = {name: text for name, text, _c in view["cards"]}
check("t/hr card is the average", cards["t/hr"] == "%.1f" % average, cards["t/hr"])
check("Rhino full card is the time from that figure",
      cards["Rhino full"] == "in %s  40/72 t" % FT.span_text(32 / float(cards["t/hr"]) * 3600.0), cards["Rhino full"])

print("== it does not swing with the last minutes ==")
quiet = make_app(RUN, 40, clock_with_swing(0)).fill_lines(RUN, NOW, anywhere=True)
busy = make_app(RUN, 40, clock_with_swing(8)).fill_lines(RUN, NOW, anywhere=True)
check("a busy last ten minutes and an idle one say the same when to expect full",
      (quiet["rhino"], quiet["ship"]) == (busy["rhino"], busy["ship"]), (quiet, busy))
later = make_app(RUN, 40, clock_with_swing(0)).fill_lines(RUN, NOW + 60, anywhere=True)
want = "in %s  40/72 t" % FT.span_text(32 / (90.0 / (61 / 60.0)) * 3600.0)
check("a minute idle moves it only as far as the average itself moves", later.get("rhino") == want,
      (later.get("rhino"), want))

print("== early in a session ==")
EARLY = {"id": "s2", "started": "2026-11-28T17:59:30Z", "ended": "2026-11-28T17:59:40Z",
         "mined": "Iridium:2", "sold": "", "earned": "0", "closed": ""}
early = make_app(EARLY, 2, clock_with_swing(8)).fill_lines(EARLY, NOW, anywhere=True)
check("with too little mined the card says so, and says what the Rhino holds",
      early.get("rhino", "").startswith("2/72 t") and "too early" in early.get("rhino", ""), early)
check("the ship card says so too", "too early" in early.get("ship", ""), early)
check("no rate is made up", FT.session_rate(EARLY, NOW) is None)
check("a full Rhino is still FULL", make_app(RUN, 72, None).fill_lines(RUN, NOW, anywhere=True)["rhino"] == "FULL  72/72 t")

print("== the load times are the session's too ==")
T0 = 1000000.0


def loads(clock, seconds_each):
    for index, seconds in enumerate(seconds_each):
        base = T0 + index * 100000
        clock.note(0, base)
        clock.note(1, base + 1)
        clock.note(72, base + 1 + seconds)
    return clock


eight = loads(FT.FillClock(), [600, 700, 800, 900, 1000, 1100, 1200, 1300])
check("eight loads timed", eight.loads_timed() == 8, eight.loads_timed())
check("the average is of every load this session, the number beside it",
      abs(eight.average() - 950.0) < 0.01, eight.average())
check("so the words agree: 8 loads, their average",
      FT.load_text(eight.last_load(), eight.average(), eight.loads_timed()).endswith(
          "avg %s (8)" % FT.span_text(950.0)),
      FT.load_text(eight.last_load(), eight.average(), eight.loads_timed()))
first = FT.clock_for(None, "")
check("with no clock yet there is one", isinstance(first, FT.FillClock) and first.session == "")
check("before any session it is kept", FT.clock_for(first, "") is first)
check("the first session to start takes it", FT.clock_for(first, "2026-11-28T17:00:00Z") is first
      and first.session == "2026-11-28T17:00:00Z", first.session)
check("the same session keeps it", FT.clock_for(first, "2026-11-28T17:00:00Z") is first)
check("between sessions it is kept", FT.clock_for(first, "") is first)
loads(first, [600, 700])
second = FT.clock_for(first, "2026-11-28T20:00:00Z")
check("a new session starts the loads again", second is not first and second.loads_timed() == 0
      and second.session == "2026-11-28T20:00:00Z" and first.loads_timed() == 2,
      (second.loads_timed(), second.session))
app_src = open(os.path.join(REPO, "edsmt.py"), encoding="utf-8").read()
check("the app asks for the session's clock", "FT.clock_for(" in app_src)

print("FAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
