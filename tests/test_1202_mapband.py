"""1.202: the band over the map carries every Earnings card.

From play, 2 Dec, of the Map tab: four small cards at the left of a band that
was otherwise empty - "we need all the earnings stuff here ... the boxes from
the earnings tab and the earnings time calculators and all the calculations
being accurate".

Now the band shows Time, Mined, t/hr, Est. value, Cr/hr, Merits earned, Est.
merits, Merits/hr, Rhino full, Ship full, Rhino load, and the two that belong to
the map, Rigs down and Coverage. The Earnings tab and the band take every
shared figure from the one function (current_session), so they cannot
disagree. With no session running the band shows the last one, and says so.
It lays out in as many rows as the width takes, again when the width changes,
and in a compact type when the full one would take more than two rows; at the
app's smallest window it takes three rows at most and the map keeps room.

    xvfb-run -a -s "-screen 0 1920x1200x24" python3.12 tests/test_1202_mapband.py
"""
import faulthandler
import json
import os
import sys
import tempfile
import time
import types

faulthandler.dump_traceback_later(600, exit=True)
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-mapband1202-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["XDG_DATA_HOME"] = os.path.join(TMP, "xdg")
os.environ["HOME"] = TMP

import cardflow as CF      # noqa: E402
import filltimer as FT     # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from waitlib import settled   # noqa: E402


fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


print("== which cards go on which row (cardflow) ==")
check("ten cards that seven fit across go five and five",
      CF.columns(10, 1100, 150, 0) == 5, CF.columns(10, 1100, 150, 0))
check("all of them in one row when the width takes them", CF.columns(10, 1600, 150, 0) == 10)
check("one column at the least, never a card wider than the width left out",
      CF.columns(10, 100, 150, 0) == 1)
check("no width or no cards: no columns", CF.columns(0, 900, 150) == 0 and CF.columns(5, 0, 150) == 0)
check("the gap counts: three cards of 100 and a gap of 10 do not fit 310 wide... but do fit 320",
      CF.columns(3, 310, 100, 10) == 2 and CF.columns(3, 320, 100, 10) == 3,
      (CF.columns(3, 310, 100, 10), CF.columns(3, 320, 100, 10)))
check("flow puts cards on the row they fit",
      CF.flow([100, 100, 100, 100], 320, 10) == [[0, 1, 2], [3]], CF.flow([100, 100, 100, 100], 320, 10))
check("a card wider than the width has a row of its own",
      CF.flow([50, 500, 50], 300, 0) == [[0], [1], [2]], CF.flow([50, 500, 50], 300, 0))
check("nothing in, nothing out", CF.flow([], 300, 0) == [])
rows = CF.balanced([100] * 5, 320, 10)
check("balanced does not leave the last row with one card when the first can give one up",
      [len(r) for r in rows] == [2, 3] or [len(r) for r in rows] == [3, 2], rows)
check("and never makes more rows than flow", len(CF.balanced([100] * 7, 320, 10)) == len(CF.flow([100] * 7, 320, 10)))
put = CF.place([100, 100, 100], [[0, 1], [2]], 340, 10)
check("every row ends where the next does: the spare width is shared out",
      put[0][0] == 0 and abs(put[1][0] + put[1][2] - 340) < 1e-6 and abs(put[2][0] + put[2][2] - 340) < 1e-6
      and put[1][1] == 0 and put[2][1] == 1, put)
check("cards on a row never overlap", put[0][0] + put[0][2] + 10 <= put[1][0] + 1e-6, put)

try:
    import edsmt as A
except Exception as exc:   # noqa: BLE001
    print("  FAIL  the app did not load: %s" % exc)
    sys.exit(1)

print("== the cards, by name ==")
check("the band is every Earnings card, in their order, then Rigs down and Coverage",
      A.MAP_CARDS == A.SESSION_CARDS + ("Rigs down", "Coverage") and len(A.MAP_CARDS) == 13, A.MAP_CARDS)
check("Rhino load is an Earnings card too, last of the session's",
      A.SESSION_CARDS[-1] == "Rhino load" and len(A.SESSION_CARDS) == 11)
check("every card has its tip", all(A.MAP_CARD_TIPS.get(n) for n in A.MAP_CARDS)
      and all(A.SESSION_CARD_TIPS.get(n) for n in A.SESSION_CARDS))
check("the two old map cards, Session and Cr/hr, are Mined and Cr/hr from the Earnings set",
      "Session" not in A.MAP_CARDS and "Mined" in A.MAP_CARDS and "Cr/hr" in A.MAP_CARDS)
check("coverage has a slower step of its own", A.MAP_COVERAGE_EVERY_S > A.MAP_CARDS_EVERY_S)
check("the band is refreshed at least as often as the Earnings page is",
      A.MAP_CARDS_EVERY_S <= A.LEDGER_LIVE_S, (A.MAP_CARDS_EVERY_S, A.LEDGER_LIVE_S))

_HOME = tempfile.mkdtemp(prefix="edsmt-mapband-home-", dir=TMP)
A.DATA_DIR = _HOME
A.SETTINGS_FILE = os.path.join(_HOME, "settings.json")
_JOURNALS = os.path.join(_HOME, "journals")
os.makedirs(_JOURNALS, exist_ok=True)
with open(A.SETTINGS_FILE, "w", encoding="utf-8") as _f:
    json.dump({"asked_to_share": True, "welcome_seen_version": A.APP_VERSION, "journal_dir": _JOURNALS}, _f)
app = A.EDSMT()
app.settings["tools_as_tabs"] = False
app.updates.check = lambda *args, **kwargs: None
app._cards_at = 1e12            # the tick does not redraw the band under the checks


def pump(times=6):
    settled(app, times)


def clock_at(text):
    return time.mktime(time.strptime(text, "%Y-%m-%dT%H:%M:%S")) - time.timezone


class Ledger:
    def for_session(self, _id):
        return {"merits": 300}


class Rate:
    def per_credit(self, name=None):
        return 1.0 / 10000.0

    def per_tonne(self, name=None):
        return None


def figures(widget_map):
    return {name: str(box_value[1].cget("text")) for name, box_value in widget_map.items()}


print("== one scripted session, on the band and on the Earnings tab ==")
def iso(seconds):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(seconds))


# Two hours ago to now, by the real clock: the app closes a session that is
# days old, so the story is told in the present.
NOW = float(int(time.time() // 60 * 60))
app.earnings.start("Ega", "Ega 1", "Raxxla One", when=iso(NOW - 7200))
run = app.earnings.current
run.update({"ended": iso(NOW), "mined": "Iridium:90", "sold": "Iridium:30",
            "credits": "3000000", "paused": "1800"})
app.earnings.save()
app.extras = Ledger()
app.merits = Rate()
app.best_price = lambda name: (100000, None, "fresh")
app.ship_card = lambda: {"known": True, "tonnes": 300, "capacity": 1200}
app.watcher.in_srv, app.watcher.srv_total, app.watcher.rhino_out = True, 36, True
clock = FT.FillClock()
for index, seconds in enumerate((600, 1200)):
    clock.note(0, 5000000.0 + index * 100000)
    clock.note(1, 5000001.0 + index * 100000)
    clock.note(72, 5000001.0 + index * 100000 + seconds)
clock.session = run["started"]
app.fill_clock = clock
app.geometry("1240x780+0+0")
pump(8)
app.show_map()
pump(4)
win = app.open_earnings()
pump(6)
win.page = "This session"
win._rows = list(app.earnings.recent())
# The app's tick redraws this page to the real clock; on his PC it did so
# between the two lines below, and the page was eight seconds ahead of the
# band. The comparison is of one moment: the tick is kept off the page.
win.live = lambda now=None: None
app.show_map_cards(now=NOW)
win._show_current(now=NOW)
pump(4)
band_text, earn_text = figures(app.map_cards), figures(win.cards)
shared = [n for n in A.SESSION_CARDS]
check("the band has all thirteen cards", len(app.map_cards) == 13 and tuple(app.map_cards) == A.MAP_CARDS)
check("every shared card reads the same on the band as on the Earnings tab",
      all(band_text[n] == earn_text[n] for n in shared) and len(shared) == 11,
      {n: (band_text[n], earn_text[n]) for n in shared if band_text[n] != earn_text[n]})
check("and they are the hand-worked figures",
      band_text["Time"] == "1h 30m" and band_text["Mined"] == "90 t" and band_text["t/hr"] == "60.0"
      and band_text["Est. value"] == "9,000,000 Cr" and band_text["Cr/hr"] == "6,000,000"
      and band_text["Rhino full"] == "in 36m  36/72 t" and band_text["Ship full"] == "in 14h 24m  300/1200 t"
      and band_text["Rhino load"] == "20m  avg 15m (2)", band_text)
check("the label at the start of the band says which session",
      app.map_band.caption.cget("text") == "CURRENT SESSION", app.map_band.caption.cget("text"))
app.rigs_at = {"rigs": [{"n": 1, "lat": 1.0, "lon": 2.0, "at": 1.0, "body": "Ega 1"}], "rhinos": [None]}
app.show_map_cards(now=NOW + 3 * A.MAP_COVERAGE_EVERY_S)
pump(2)
check("Rigs down is the map's own card", figures(app.map_cards)["Rigs down"] == "1", figures(app.map_cards)["Rigs down"])
check("Coverage is a dash with no survey area", figures(app.map_cards)["Coverage"] == A.CARD_NONE)

print("== the clock moves ==")
app.show_map_cards(now=NOW + 1800)
pump(2)
check("half an hour on, the band's Time is 2h 00m", figures(app.map_cards)["Time"] == "2h 00m",
      figures(app.map_cards)["Time"])
check("and Rhino full has moved with it (90 t in 2 h is 45 t/hr: 36 t is 48m)",
      figures(app.map_cards)["Rhino full"] == "in 48m  36/72 t", figures(app.map_cards)["Rhino full"])
check("Coverage is not worked out on every step",
      A.map_band_figures(app, NOW, coverage=False)["cards"].get("Coverage") is None
      and "Coverage" in A.map_band_figures(app, NOW)["cards"])
app.earnings.pause(when=iso(NOW))
app.show_map_cards(now=NOW)
pump(2)
check("paused, the label says so", app.map_band.caption.cget("text") == "CURRENT SESSION - PAUSED",
      app.map_band.caption.cget("text"))

print("== with no session running: the last one, as Earnings shows it ==")
app.earnings.finish(when=iso(NOW))
win.refresh()
app.show_map_cards(now=NOW + 600)
win._show_current(now=NOW + 600)
pump(4)
band_text, earn_text = figures(app.map_cards), figures(win.cards)
check("the label says it is the last session", app.map_band.caption.cget("text") == "LAST SESSION",
      app.map_band.caption.cget("text"))
check("and every shared card is what Earnings shows for it",
      all(band_text[n] == earn_text[n] for n in shared),
      {n: (band_text[n], earn_text[n]) for n in shared if band_text[n] != earn_text[n]})
check("its Time stands where it ended: 1h 30m", band_text["Time"] == "1h 30m", band_text["Time"])
win.destroy()
pump(2)
fresh = types.SimpleNamespace(earnings=types.SimpleNamespace(rhino=None, recent=lambda: [], paused=False),
                              rigs_at=None, _survey_map=lambda: None)
none = A.map_band_figures(fresh, NOW)
check("with none ever, dashes on every session card, and the label says so",
      none["label"] == A.MAP_BAND_NONE and all(none["cards"][n][0] == A.CARD_NONE for n in A.SESSION_CARDS), none)
check("Rigs down reads 0 with none", none["cards"]["Rigs down"][0] == "0")

print("== the band fits every window ==")
FULL = {"Time": "2h 05m", "Mined": "123 t", "t/hr": "58.9", "Est. value": "12,345,678 Cr", "Cr/hr": "5,919,000",
        "Merits earned": "1,234", "Est. merits": "~1,500", "Merits/hr": "~600",
        "Rhino full": "in 11m  40/72 t", "Ship full": "in 14h 24m  300/1227 t",
        "Rhino load": "24m  avg 26m (3)", "Rigs down": "4", "Coverage": "87%"}
band = app.map_band


def inside_and_apart(widths_physical, band=None):
    """Every card shown is inside the band, not cut off, not on another. In a
    short window the lower rows give their height to the map (1.204)."""
    band = app.map_band if band is None else band
    boxes = [(n, band.cards[n][0]) for n in A.MAP_CARDS if band.cards[n][0].winfo_manager()]
    bad = []
    wide = int(band.frame.winfo_width())
    for name, box in boxes:
        x, y, w, h = box.winfo_x(), box.winfo_y(), box.winfo_width(), box.winfo_height()
        if x < 0 or x + w > wide + 1 or y < 0 or y + h > int(band.frame.winfo_height()) + 1:
            bad.append(("outside", name, (x, y, w, h), wide, band.frame.winfo_height()))
        if w < box.winfo_reqwidth() - 1 or h < box.winfo_reqheight() - 1:
            bad.append(("cut", name, (w, h), (box.winfo_reqwidth(), box.winfo_reqheight())))
        value = band.cards[name][1]
        if value.winfo_reqwidth() > w:
            bad.append(("figure", name, value.winfo_reqwidth(), w))
    for i, (n1, b1) in enumerate(boxes):
        for n2, b2 in boxes[i + 1:]:
            if (b1.winfo_x() < b2.winfo_x() + b2.winfo_width() and b2.winfo_x() < b1.winfo_x() + b1.winfo_width()
                    and b1.winfo_y() < b2.winfo_y() + b2.winfo_height()
                    and b2.winfo_y() < b1.winfo_y() + b1.winfo_height()):
                bad.append(("overlap", n1, n2))
    return bad




def to_size(width, height, scaling=1.0):
    """Ask for a window of this logical size at this scaling and wait for it:
    customtkinter takes a scaling change on its own timer, so a fixed number
    of loops answers before it has. True when the window got there."""
    want = (int(round(width * scaling)), int(round(height * scaling)))
    end = time.time() + 6.0
    while time.time() < end:
        app.geometry("%dx%d+0+0" % (width, height))
        pump(3)
        if abs(app.winfo_width() - want[0]) <= 2 and abs(app.winfo_height() - want[1]) <= 2:
            pump(6)
            return True
        time.sleep(0.05)
    return False


def screen_room():
    """The room the screen gives a window: its size less what a taskbar and
    a title bar take. 1.203 (row 785): GitHub's Windows machine has a
    1920x1080 screen with a taskbar, so a window asked to be 1920x1080 came
    out 1061 high and the check failed there. A size is asked for only
    within the room the screen gives."""
    return app.winfo_screenwidth(), app.winfo_screenheight() - 80


def fitted(width, height):
    room_w, room_h = screen_room()
    return min(width, room_w), min(height, room_h)


LEAST_W = A.RAIL_WIDTH + A.SCROLLBAR_W + 420
SIZES = ((LEAST_W, 560), (LEAST_W, 700), (1024, 768), (1240, 780), (1366, 768), (1920, 1080))
check("a size larger than the screen's room is asked for within it (row 785)",
      fitted(99999, 99999) == screen_room() and fitted(800, 600) == (800, 600) and screen_room()[1] < app.winfo_screenheight(),
      (screen_room(), fitted(99999, 99999)))
seen, worst_rows, rooms, band_widths = 0, 0, [], []
# The whole app is sized for real at 100%. The other three scalings follow
# below by arithmetic: a change of scaling redraws every widget of the app,
# which is seconds here and minutes on a real Windows display.
for scaling in (1.0,):
    for width, height in [fitted(w, h) for w, h in SIZES]:
        got = to_size(width, height, scaling)
        check("%dx%d at %d%%: the window got to its size" % (width, height, scaling * 100), got,
              (app.winfo_width(), app.winfo_height()))
        app.show_map()
        band.set_figures({n: (t, A.TEXT) for n, t in FULL.items()})
        band.set_label("CURRENT SESSION")
        for _ in range(3):
            band.relayout()
            pump(6)
        label = "%dx%d at %d%%" % (width, height, scaling * 100)
        bad = inside_and_apart(None)
        rows_now = len(band.rows)
        check("%s: no card cut off, outside the band or on another, in %d row(s)" % (label, rows_now),
              not bad, bad[:3])
        if (width, height) in ((LEAST_W, 560), (LEAST_W, 700)):
            check("%s: at the smallest width the band takes three rows at most" % label,
                  rows_now <= CF.BAND_MAX_ROWS, rows_now)
        room = int(app.plan.winfo_height()) / scaling
        rooms.append((label, room))
        if (width, height) == (LEAST_W, 560):
            check("%s: the map keeps room (%d px of height)" % (label, room), room >= 100, room)
        seen += 1
        worst_rows = max(worst_rows, rows_now)
        band_widths.append(int(band.frame.winfo_width()))
to_size(1240, 780)
# 125%, 150% and 200%, by arithmetic: each card's own width measured here at
# 100% in the full and the compact type, made larger by the scaling and a
# little more for the type's rounding, and laid out by the same functions the
# band uses. (A real change of scaling redraws every widget of the app: it
# took minutes on a Windows display and left the window not answering.)
import math   # noqa: E402


def card_widths(compact):
    band._set_compact(compact)
    pump(4)
    return [int(band.cards[n][0].winfo_reqwidth()) for n in A.MAP_CARDS]


full_w, compact_w = card_widths(False), card_widths(True)
band._set_compact(False)
band.relayout(True)
pump(4)
check("the compact type is the narrower one, card for card",
      all(c <= f for c, f in zip(compact_w, full_w)) and sum(compact_w) < sum(full_w), (compact_w, full_w))
sums = 0
for scaling in (1.25, 1.5, 2.0):
    for wide in band_widths:
        avail = int(wide * scaling)
        grown = lambda ws: [int(math.ceil(w * scaling * 1.03)) for w in ws]   # noqa: E731
        want, gap = grown(full_w), A.BAND_GAP * scaling
        if len(CF.flow(want, avail, gap)) > CF.BAND_FULL_ROWS:
            want, gap = grown(compact_w), A.BAND_GAP_COMPACT * scaling
        rows = CF.balanced(want, avail, gap)
        put = CF.place(want, rows, avail, gap)
        bad = [("outside", A.MAP_CARDS[i], put[i]) for i in range(len(want))
               if put[i][0] < -1e-6 or put[i][0] + put[i][2] > avail + 1]
        bad += [("cut", A.MAP_CARDS[i], put[i][2], want[i]) for i in range(len(want))
                if put[i][2] < want[i] - 1]
        for row in rows:
            for left, right in zip(row, row[1:]):
                if put[left][0] + put[left][2] > put[right][0] + 1e-6:
                    bad.append(("overlap", A.MAP_CARDS[left], A.MAP_CARDS[right]))
        label = "a band %d wide at %d%%, by arithmetic" % (wide, scaling * 100)
        check("%s: no card cut off, outside the band or on another, in %d row(s)" % (label, len(rows)),
              not bad, bad[:3])
        if wide == min(band_widths):
            check("%s: three rows at most" % label, len(rows) <= CF.BAND_MAX_ROWS, len(rows))
        sums += 1
check("%d windows laid out for real and %d by arithmetic" % (seen, sums), seen == 6 and sums == 18)

print("== laid out again when the width changes, and only then ==")
to_size(*fitted(1920, 1000))
band.relayout()
pump(4)
wide_rows = len(band.rows)
passes = []
real = band.relayout


def counted(force=False):
    passes.append(1)
    return real(force)


band.relayout = counted
to_size(LEAST_W, 1000)
pump(12)
check("a narrower window laid it out again, in more rows", len(band.rows) > wide_rows,
      (wide_rows, len(band.rows), band.frame.winfo_width(), app.winfo_width()))
check("by a handful of passes, not one for every pixel", 0 < len(passes) <= 6, len(passes))
del passes[:]
for _ in range(5):
    pump(4)
check("and a window that stays as it is is left alone", not passes, passes)
band.relayout = real
src = open(os.path.join(REPO, "edsmt.py"), encoding="utf-8").read()
check("the band binds its own <Configure>, never bind_all",
      'self.frame.bind("<Configure>", self._configured' in src and "bind_all" not in src.split("class CardBand")[1].split("class EarningsWindow")[0])

print("== wired ==")
check("the Earnings tab and the band both come from current_session",
      "current_session(self.app" in src and "view = current_session(app, rows, now)" in src)
check("no figure is worked out twice: the band has no Cr/hr or tonnes of its own",
      "est[\"cr_hr\"]" not in src.split("def map_band_figures")[1].split("def session_merits(")[0])
guide = open(os.path.join(REPO, "docs", "GUIDE.md"), encoding="utf-8").read()
check("the guide says what the band shows", "Rhino load" in guide and "LAST SESSION" in guide)
try:
    app.destroy()
except Exception:
    pass
print("FAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
