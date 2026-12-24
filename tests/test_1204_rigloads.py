"""1.204: what each rig gave is kept, and a deposit giving less is said.

    python tests/test_1204_rigloads.py
"""
import os
import sys
import tempfile
import types

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-rigloads-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


import rigloads as RLD     # noqa: E402

T0 = 1_800_000_000.0
RADIUS = 1_000_000.0       # 1 degree is about 17.5 km


def APP_UTC(epoch):
    import datetime
    return datetime.datetime.fromtimestamp(epoch, datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def rig(n, t, at, lat=0.0, lon=0.0, what="Painite", guess=False, after=480):
    return {"gathered": [[at + after, at + after + t, t]] if t else [], "n": n, "t": t, "at": at, "lat": lat, "lon": lon, "commodity": what,
            "srv": "1", "guess": guess}


def load(n, t, at, up=None, **more):
    after = 480 if up is None else up - at
    got = RLD.loads_of(rig(n, t, at, after=after, **more), "Sol", "Moon", at + 3600)
    return got[0] if got else None


print("\n-- one rig coming up --")
one = load(1, 9, T0)
check("the deposit, commodity, tonnes and both times are kept",
      one["t"] == 9 and one["down"] == T0 and one["up"] == T0 + 480 and one["commodity"] == "Painite"
      and one["system"] == "Sol" and one["n"] == 1, one)
check("a rig with no place is not kept", RLD.loads_of({"n": 1, "at": T0}, "Sol", "Moon", T0 + 9) == [])
check("nor one with no commodity", load(1, 9, T0, what="") is None)
check("nor one gathered before it went down", load(1, 9, T0, up=T0 - 5) is None)

two = dict(rig(1, 0, T0), gathered=[[T0 + 400, T0 + 411, 11], [T0 + 800, T0 + 808, 8], [T0 + 900, T0 + 902, 2]])
got = RLD.loads_of(two, "Sol", "Moon", T0 + 1000)
check("a rig left working has a record for each load, filling from the one before",
      [(r["t"], r["down"] - T0, r["up"] - T0) for r in got] == [(11, 0, 400), (8, 411, 800), (2, 808, 900)], got)
import rigfill as RF       # noqa: E402
live = {"n": 1, "lat": 0.0, "lon": 0.0, "at": T0, "commodity": "Painite", "srv": "1"}
for second in list(range(400, 408)) + list(range(900, 905)):
    RF.credit([live], {"commodity": "Painite", "srv_id": "1",
                       "when": APP_UTC(T0 + second)})
check("the count from the journal keeps each gathering apart",
      [r[2] for r in live.get("gathered") or []] == [8, 5], live)
check("a rig that gave nothing leaves no record", load(1, 0, T0) is None)

print("\n-- rounds --")
falling = [load(1, 12, T0), load(2, 12, T0 + 60, lon=0.004),
           load(1, 9, T0 + 1000), load(2, 9, T0 + 1060, lon=0.004),
           load(1, 6, T0 + 2000), load(2, 5, T0 + 2060, lon=0.004)]
got = RLD.rounds(falling, falling[-1], RADIUS)
check("rigs down together are one round", [r["rigs"] for r in got] == [2, 2, 2], got)
check("and are averaged, so which rig a tonne went to does not matter",
      [r["each"] for r in got] == [12.0, 9.0, 5.5], got)
check("three rounds each giving less is a fall", len(RLD.falling(falling, falling[-1], RADIUS)) == 3)
check("two are not enough", RLD.falling(falling[2:], falling[-1], RADIUS) == [])
check("a level round is not a fall",
      RLD.falling([load(1, 12, T0), load(1, 12, T0 + 1000), load(1, 6, T0 + 2000)],
                  falling[-1], RADIUS) == [])
check("a small drop is not worth saying",
      RLD.falling([load(1, 12, T0), load(1, 11, T0 + 1000), load(1, 10, T0 + 2000)],
                  falling[-1], RADIUS) == [])
short = [load(1, 12, T0), load(1, 9, T0 + 1000), load(1, 2, T0 + 2000, up=T0 + 2060)]
check("a rig picked up early says nothing about the deposit",
      RLD.falling(short, short[-1], RADIUS) == [], RLD.rounds(short, short[-1], RADIUS))
far = [load(1, 12, T0, lon=1.0), load(1, 9, T0 + 1000, lon=1.0), load(1, 5, T0 + 2000)]
check("another deposit's rigs are not this one's", RLD.falling(far, far[-1], RADIUS) == [])
other = [load(1, 12, T0, what="Alexandrite"), load(1, 9, T0 + 1000), load(1, 5, T0 + 2000)]
check("nor another commodity's", RLD.falling(other, other[-1], RADIUS) == [])
check("with no body size nothing is guessed", RLD.falling(falling, falling[-1], None) == [])
text = RLD.words("Painite", RLD.falling(falling, falling[-1], RADIUS))
check("the words are a hint, with the tonnes", "may be" in text and "Painite" in text and "12, 9 and" in text, text)

print("\n-- on disk --")
path = os.path.join(TMP, "rig-loads.json")
check("no file is no loads", RLD.load(path) == [])


def write(where, body):
    with open(where, "w", encoding="utf-8") as handle:
        handle.write(body)


RLD.save(path, [one] * 650, write)
check("the newest %d are kept" % RLD.KEEP, len(RLD.load(path)) == RLD.KEEP)
write(path, '{"loads": [{"t": 4}, 7, {"lat": "x"}]}')
check("damaged rows are left out", RLD.load(path) == [])
write(path, "{not json")
check("a damaged file is no loads", RLD.load(path) == [])

print("\n-- in the app --")
import edsmt as APP       # noqa: E402

check("on as standard, with a tip and a switch", APP.DEFAULT_SETTINGS.get("rig_less_say") is True
      and "hint" in APP.SETTING_TIPS.get("rig_less_say", "").lower())
with open(os.path.join(REPO, "edsmt.py"), encoding="utf-8") as handle:
    source = handle.read()
check("Settings has the switch", 'self._switch(body, "rig_less_say",' in source)
APP.DATA_DIR = os.path.join(TMP, "data")
os.makedirs(APP.DATA_DIR)


class Win:
    """The app with no window: only what picking a rig up touches."""

    def __init__(self):
        self.settings = {}
        self.game = types.SimpleNamespace(radius_m=RADIUS)
        self.said, self.flashed, self.shared, self.troubles = [], [], [], []
        self.rigs_at = None

    def _rigs_here(self):
        return list((self.rigs_at or {}).get("rigs") or [])

    def rig_label(self, which):
        return str(which["n"])

    def say(self, text, colour=None):
        self.said.append(text)

    def flash(self, title, detail="", colour=None):
        self.flashed.append(title)

    def trouble(self, *args):
        self.troubles.append(args)

    def share_rig_layout(self, rigs):
        self.shared.append(rigs)

    def pickup_route(self, rigs):
        return list(rigs), None

    def _rhino_now(self):
        return "1"

    def _driving_rhino(self):
        return "1"

    def _other_note(self, which):
        return ""

    def _nothing(self, *args, **kwargs):
        return None

    _adopt_rigs = refresh_rigs_note = redraw = clear_rig_alarm = _nothing
    rig_event = speak = persist_rigs = _nothing
    _same_rhino = staticmethod(APP.EDSMT._same_rhino)
    rig_up = APP.EDSMT.rig_up
    rigs_up = APP.EDSMT.rigs_up
    pick_up_rig = APP.EDSMT.pick_up_rig
    keep_rig_loads = APP.EDSMT.keep_rig_loads
    say_rigs_less = APP.EDSMT.say_rigs_less


win = Win()
real = APP.time.time
clock = [T0]
APP.time.time = lambda: clock[0]
try:
    def round_of(tonnes, at, how):
        win.rigs_at = {"system": "Sol", "body": "Moon", "rhinos": ["1"],
                       "rigs": [rig(1, tonnes, at), rig(2, tonnes, at, lon=0.004)]}
        clock[0] = at + 500
        how()

    round_of(12, T0, lambda: (win.rig_up(1), win.rig_up(2)))
    check("both rigs' tonnes are kept, each once",
          [(r["n"], r["t"]) for r in win._rig_loads] == [(1, 12), (2, 12)], win._rig_loads)
    round_of(8, T0 + 1000, win.rigs_up)
    check("RIGS UP keeps them too", len(win._rig_loads) == 4 and win.rigs_at is None)
    check("nothing said after two rounds", not getattr(win, "_rigs_less", None))
    round_of(5, T0 + 2000, lambda: (win.pick_up_rig(win.rigs_at["rigs"][0]),
                                    win.pick_up_rig(win.rigs_at["rigs"][0])))
    check("and so does the rig's own window", len(win._rig_loads) == 6, win._rig_loads)
    check("the hint waits for the line about the rigs", win.say_rigs_less() == "")
    clock[0] += 6
    shown = win.say_rigs_less()
    check("then it is shown", "giving less" in shown and win.said[-1] == shown
          and "GIVING LESS EACH TIME" in win.flashed, win.said[-2:])
    check("once", win.say_rigs_less() == "")
    check("the loads are read back after a restart",
          len(RLD.load(os.path.join(APP.DATA_DIR, "rig-loads.json"))) == 6)
    win.settings = {"rig_less_say": False}
    round_of(3, T0 + 3000, win.rigs_up)
    clock[0] += 6
    check("switched off, nothing is said but the tonnes are kept",
          win.say_rigs_less() == "" and len(win._rig_loads) == 8)
    check("no trouble was logged", not win.troubles, win.troubles)
finally:
    APP.time.time = real

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
