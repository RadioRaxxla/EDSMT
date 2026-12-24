"""1.202: every figure on the session cards, checked against arithmetic done by hand.

From play: "all the calculations being accurate". One session is scripted with
round numbers through the real code: it started at 17:00 and it is 19:00 now,
half an hour of it paused; 90 t refined, 30 t of them sold for 3,000,000 Cr, the
other 60 t priced at 100,000 Cr a tonne; the ship holds 1,200 t and has 300 in
it; the Rhino holds 36 of its 72; two Rhino loads were timed, 10 and 20 minutes.
The expected figures below are written out as the sums they are.

    xvfb-run -a -s "-screen 0 1920x1200x24" python3.12 tests/test_1202_cardsums.py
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
TMP = tempfile.mkdtemp(prefix="edsmt-cardsums1203-")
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
    def __init__(self, run, paused=False):
        self.rhino, self.paused = run, paused


class Ledger:
    def __init__(self, merits):
        self.merits = merits

    def for_session(self, _id):
        return {"merits": self.merits}


class Rate:
    """One merit for every 10,000 Cr, whatever it was."""

    def per_credit(self, name=None):
        return 1.0 / 10000.0

    def per_tonne(self, name=None):
        return None


def make_app(run, rhino_t=36, ship=(300, 1200), loads=(600, 1200), rate=True, merits_paid=300,
             in_srv=True, rhino_out=True, paused=False, price=100000):
    app = types.SimpleNamespace()
    app.earnings = Books(run, paused)
    app.extras = Ledger(merits_paid)
    app.merits = Rate() if rate else None
    clock = FT.FillClock()
    for index, seconds in enumerate(loads):
        base = 1000000.0 + index * 100000
        clock.note(0, base)
        clock.note(1, base + 1)
        clock.note(72, base + 1 + seconds)
    clock.session = run.get("started", "") if run else ""
    app.fill_clock = clock
    app.watcher = types.SimpleNamespace(in_srv=in_srv, srv_total=rhino_t, rhino_out=rhino_out, power="")
    app.ship_card = lambda: ({"known": True, "tonnes": ship[0], "capacity": ship[1]} if ship else None)
    app.best_price = lambda name: (price, None, "fresh")
    app.fill_lines = lambda r=None, now=None, anywhere=False: A.EDSMT.fill_lines(app, r, now, anywhere)
    app.session_estimate = lambda r: A.EDSMT.session_estimate(app, r)
    return app


def cards_of(app, now, rows=()):
    view = A.current_session(app, rows, now=now)
    return {name: text for name, text, _c in view["cards"]}, view


# 17:00 to 19:00 is 2 h; 30 min paused is 1.5 h of mining.
RUN = {"id": "s1", "started": "2026-11-28T17:00:00Z", "ended": "2026-11-28T19:00:00Z",
       "mined": "Iridium:90", "sold": "Iridium:30", "credits": "3000000", "cost": "0",
       "paused": "1800", "paused_at": "", "closed": ""}
NOW = clock_at("2026-11-28T19:00:00")

print("== the session, figure by figure ==")
HOURS = (2 * 60 - 30) / 60.0                       # 2 h less the half hour paused
MINED = 90
T_HR = MINED / HOURS                               # 60
VALUE = 3000000 + (90 - 30) * 100000               # sold, plus the 60 t unsold
CR_HR = VALUE / HOURS
cards, view = cards_of(make_app(RUN), NOW)
check("the hours are 1.5: Time is 1h 30m, the half hour paused left out", cards["Time"] == "1h 30m", cards["Time"])
check("Mined is 90 t", cards["Mined"] == "90 t", cards["Mined"])
check("t/hr is 90 over 1.5 h = 60.0", cards["t/hr"] == "%.1f" % T_HR and T_HR == 60.0, (cards["t/hr"], T_HR))
check("Est. value is 3,000,000 sold + 60 x 100,000 = 9,000,000 Cr",
      cards["Est. value"] == "9,000,000 Cr" and VALUE == 9000000, cards["Est. value"])
check("Cr/hr is 9,000,000 over the same 1.5 h = 6,000,000", cards["Cr/hr"] == "6,000,000" and CR_HR == 6000000,
      (cards["Cr/hr"], CR_HR))
RHINO_S = (72 - 36) / T_HR * 3600                  # 36 t at 60 t/hr = 36 minutes
check("Rhino full is (72 - 36) over 60 t/hr = 36 m", cards["Rhino full"] == "in 36m  36/72 t" and RHINO_S == 2160,
      cards["Rhino full"])
SHIP_S = (1200 - 300 - 36) / T_HR * 3600           # 864 t at 60 t/hr = 14.4 h
check("Ship full is (1200 - 300 - 36) over 60 t/hr = 14h 24m",
      cards["Ship full"] == "in 14h 24m  300/1200 t" and SHIP_S == 51840, cards["Ship full"])
check("Rhino load is the mean of 10 and 20 minutes: last 20m, avg 15m of 2",
      cards["Rhino load"] == "20m  avg 15m (2)", cards["Rhino load"])
check("Merits earned is what the game paid", cards["Merits earned"] == "300", cards["Merits earned"])
MERITS_HR = (3000000 + 60 * 100000) / 10000.0 / HOURS         # 900 merits over 1.5 h
check("Merits/hr is 900 merits over 1.5 h = ~600", cards["Merits/hr"] == "~600" and MERITS_HR == 600.0,
      (cards["Merits/hr"], MERITS_HR))
check("Est. merits is the 300 paid + 60 t x 100,000 / 10,000 = ~900", cards["Est. merits"] == "~900",
      cards["Est. merits"])
no_rate = cards_of(make_app(RUN, rate=False), NOW)[0]
check("no merit rate learnt: a dash for Est. merits and Merits/hr, not a guess",
      no_rate["Est. merits"] == A.CARD_NONE and no_rate["Merits/hr"] == A.CARD_NONE, no_rate)
check("the line under the cards says the same rate, hours and value",
      "Estimated 9,000,000 Cr   6,000,000 Cr/hr" in view["lines"][1] and "60.0 t/hr" in view["lines"][0]
      and "1h 30m" in view["lines"][0], view["lines"])

print("== the overlay's lines are the cards' figures ==")
app = make_app(RUN)
over = app.fill_lines(RUN, NOW)
check("the overlay's Rhino and ship lines are the cards' words",
      over.get("rhino") == cards["Rhino full"] and over.get("ship") == cards["Ship full"]
      and over.get("load") == cards["Rhino load"], over)
raw = dict(RUN, ended="2026-11-28T18:00:00Z")      # the journal's last word was an hour ago
app.earnings = Books(raw)
check("tonnes an hour on the overlay counts to now, as the card does (it did not)",
      abs(FT.t_hr_now(raw, NOW) - 60.0) < 1e-6, FT.t_hr_now(raw, NOW))
check("and none in the first minute", FT.t_hr_now(
    dict(RUN, started="2026-11-28T18:59:30Z", paused="0", mined="Iridium:2"), NOW) is None)

print("== resumed after a pause ==")
paused = dict(RUN, paused="0", paused_at="2026-11-28T18:30:00Z", ended="2026-11-28T18:30:00Z")
live = cards_of(make_app(paused, paused=True), NOW)[0]
# 17:00 to 18:30 mined, then paused to 19:00: still 1.5 h.
check("while paused the clock stands at 1h 30m", live["Time"] == "1h 30m", live["Time"])
resumed = dict(RUN, paused="1800", paused_at="", ended="2026-11-28T19:00:00Z")
check("resumed, the half hour stays out", cards_of(make_app(resumed), NOW)[0]["Time"] == "1h 30m")
later = cards_of(make_app(resumed), NOW + 1800)[0]
check("and half an hour later it is 2h 00m", later["Time"] == "2h 00m", later["Time"])
check("t/hr then is 90 over 2 h = 45.0", later["t/hr"] == "45.0", later["t/hr"])

print("== the edges ==")
SHORT = {"id": "s2", "started": "2026-11-28T18:59:30Z", "ended": "2026-11-28T18:59:30Z", "mined": "Iridium:2",
         "sold": "", "credits": "0", "cost": "0", "paused": "0", "paused_at": "", "closed": ""}
early = cards_of(make_app(SHORT), NOW)[0]
check("under RATE_MIN_T tonnes: the Rhino card says it is too early, and what it holds",
      early["Rhino full"] == "36/72 t" + FT.EARLY and early["Ship full"] == "300/1200 t" + FT.EARLY,
      (early["Rhino full"], early["Ship full"]))
check("30 seconds in: no tonnes an hour, no credits an hour, no merits an hour - never a wild figure",
      early["t/hr"] == A.CARD_NONE and early["Cr/hr"] == A.CARD_NONE and early["Merits/hr"] == A.CARD_NONE, early)
few = dict(SHORT, started="2026-11-28T18:50:00Z", mined="Iridium:2")
check("two tonnes in ten minutes is too few for a time, but t/hr is a real 12.0",
      cards_of(make_app(few), NOW)[0]["Rhino full"].endswith(FT.EARLY) and cards_of(make_app(few), NOW)[0]["t/hr"] == "12.0")
brief = dict(SHORT, started="2026-11-28T18:59:10Z", mined="Iridium:5")
check("five tonnes in 50 seconds is under RATE_MIN_S: too early for a time",
      cards_of(make_app(brief), NOW)[0]["Rhino full"].endswith(FT.EARLY))
check("no rate is made up", FT.session_rate(brief, NOW) is None and FT.session_rate(SHORT, NOW) is None)
aboard = cards_of(make_app(RUN, rhino_t=None, in_srv=False, rhino_out=False), NOW)[0]
check("the Rhino aboard the ship holds no tonnes: no Rhino card",
      aboard["Rhino full"] == A.CARD_NONE, aboard["Rhino full"])
check("and the ship needs all of 1200 - 300 = 900 t: 15h 00m", aboard["Ship full"] == "in 15h 00m  300/1200 t",
      aboard["Ship full"])
stale = cards_of(make_app(RUN, rhino_t=40, in_srv=False, rhino_out=False), NOW)[0]
check("what the journal last said the Rhino held is not counted once it is aboard",
      stale["Rhino full"] == A.CARD_NONE and stale["Ship full"] == "in 15h 00m  300/1200 t", stale)
full = cards_of(make_app(RUN, rhino_t=72), NOW)[0]
check("a full Rhino is FULL, 72/72 t", full["Rhino full"] == "FULL  72/72 t", full["Rhino full"])
check("and the ship has room for 1200 - 300 - 72 = 828 t: 13h 48m", full["Ship full"] == "in 13h 48m  300/1200 t",
      full["Ship full"])
check("a ship whose hold is full is FULL", cards_of(make_app(RUN, rhino_t=0, ship=(1200, 1200)), NOW)[0]["Ship full"] == "FULL")
check("  ... and with 36 t still in the Rhino, that 36 t will not fit",
      cards_of(make_app(RUN, ship=(1200, 1200)), NOW)[0]["Ship full"] == "FULL, 36 t will not fit")
check("the Rhino's tonnes fill it: FULL with this load",
      cards_of(make_app(RUN, ship=(1164, 1200), rhino_t=36), NOW)[0]["Ship full"] == "FULL with this load")
check("no ship hold known: a dash", cards_of(make_app(RUN, ship=None), NOW)[0]["Ship full"] == A.CARD_NONE)
nothing = dict(RUN, mined="", sold="", credits="0", paused="0", started="2026-11-28T18:00:00Z")
zero = cards_of(make_app(nothing, merits_paid=0), NOW)[0]
check("nothing mined yet: Mined, t/hr, Est. value and Cr/hr are dashes, not 0",
      all(zero[k] == A.CARD_NONE for k in ("Mined", "t/hr", "Est. value", "Cr/hr")), zero)
check("and Time is still the hour", zero["Time"] == "1h 00m", zero["Time"])
check("merits not yet paid read none yet, not 0", zero["Merits earned"] == "none yet", zero["Merits earned"])
unpriced = cards_of(make_app(RUN, price=0), NOW)[0]
check("sold but nothing in the hold priced: the value is the sale alone, 3,000,000 Cr",
      unpriced["Est. value"] == "3,000,000 Cr" and unpriced["Cr/hr"] == "2,000,000", unpriced)

print("== rounding ==")
check("a time 40 seconds away is 1m, not 0m", FT.span_text(40) == "1m", FT.span_text(40))
check("30 seconds is 1m, never 0m (Python's round() made it nought)", FT.span_text(30) == "1m", FT.span_text(30))
check("under 30 seconds is <1m", FT.span_text(29.9) == "<1m")
check("minutes round the same way at every half: 90 s, 150 s and 210 s are 2m, 3m and 4m",
      (FT.span_text(90), FT.span_text(150), FT.span_text(210)) == ("2m", "3m", "4m"),
      (FT.span_text(90), FT.span_text(150), FT.span_text(210)))
check("half a minute short of the hour rounds up to the hour: 3570 s is 1h 00m, not 60m",
      FT.span_text(3570) == "1h 00m", FT.span_text(3570))
check("Time rounds the same way: 150 s is 3m", A.duration_text(150 / 3600.0) == "3m", A.duration_text(150 / 3600.0))
check("no time passes before it is up: a card never reads 0m while it still counts",
      all(FT.span_text(s) not in ("0m", "") for s in range(1, 300)))

print("== the card and the line agree whoever draws them ==")
check("the cards are made by one function", "def session_cards(" in open(os.path.join(REPO, "edsmt.py"), encoding="utf-8").read())
print("FAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
