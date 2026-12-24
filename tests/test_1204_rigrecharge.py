"""1.204: a rig that has probably filled is said to need recharging.

A rig down for the minutes set (six as standard) is "probably" ready to
recharge. It is said once for each rig, shown and spoken, never as a fact,
and can be switched off.

    python tests/test_1204_rigrecharge.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-rigrecharge-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


try:
    import rigcharge as RC
except ImportError as exc:
    RC = None
    check("the rig recharge module is there", False, exc)

if RC is not None:
    T0 = 1_800_000_000.0
    rigs = [{"n": 1, "srv": "1", "at": T0, "t": 3},
            {"n": 2, "srv": "1", "at": T0 + 60, "t": 0},
            {"n": 3, "srv": "1", "at": T0 + 400, "t": 0}]
    print("\n-- when a rig is due --")
    check("nothing is due before the minutes are up", RC.due(rigs, T0 + 300, 6) == [])
    got = RC.due(rigs, T0 + 361, 6)
    check("the first rig is due after six minutes", [r["n"] for r in got] == [1], got)
    got = RC.due(rigs, T0 + 425, 6)
    check("then the second, oldest first", [r["n"] for r in got] == [1, 2], got)
    check("the minutes can be set longer", RC.due(rigs, T0 + 361, 8) == [])
    told = {RC.key(rigs[0])}
    check("a rig already told is not told again",
          [r["n"] for r in RC.due(rigs, T0 + 425, 6, told)] == [2])
    full = [{"n": 4, "srv": "1", "at": T0, "t": 12}]
    check("a rig the journal count shows full was told then", RC.due(full, T0 + 900, 6) == [])
    check("a rig left from long ago is not brought up", RC.due(full[:0] + [{"n": 6, "at": T0}], T0 + 3 * 3600, 6) == [])
    check("a rig with no time is never due", RC.due([{"n": 5}], T0 + 900, 6) == [])
    check("a bad setting means six minutes", RC.minutes("soon") == 6 and RC.minutes(None) == 6
          and RC.minutes(99) == 6 and RC.minutes("8") == 8 and RC.minutes("7 m") == 7)
    check("the same rig number later is a different rig",
          RC.key(dict(rigs[0], at=T0 + 5000)) != RC.key(rigs[0]))

    print("\n-- the words are an estimate --")
    one = RC.words(["2"])
    check("one rig: probably", "probably" in one and "2" in one, one)
    many = RC.words(["1", "2", "3"])
    check("several rigs: probably, all named", "probably" in many and "1, 2 and 3" in many, many)
    check("never stated as a fact", "needs recharging." in one and "is empty" not in one.lower())
    check("nothing to say with no rigs", RC.words([]) == "")

print("\n-- the voice --")
import voice as VO        # noqa: E402
check("the line's words are kept for the Windows voice",
      "rig_recharge" in VO.SPOKEN_ONLY and "probably" in VO.SPOKEN_ONLY["rig_recharge"],
      VO.SPOKEN_ONLY)

print("\n-- the setting --")
import edsmt as APP       # noqa: E402
check("on as standard", APP.DEFAULT_SETTINGS.get("rig_recharge_say") is True,
      APP.DEFAULT_SETTINGS.get("rig_recharge_say"))
check("six minutes as standard", APP.DEFAULT_SETTINGS.get("rig_recharge_min") == 6,
      APP.DEFAULT_SETTINGS.get("rig_recharge_min"))
check("both have a tip", "rig" in APP.SETTING_TIPS.get("rig_recharge_say", "").lower()
      and "minute" in APP.SETTING_TIPS.get("rig_recharge_min", "").lower())
with open(os.path.join(REPO, "edsmt.py"), encoding="utf-8") as handle:
    source = handle.read()
check("Settings has the switch", 'self._switch(body, "rig_recharge_say",' in source)
check("Settings has the minutes", 'self._entry(body, "rig_recharge_min",' in source)
tick = source[source.index("    def tick(self):"):source.index("    def note_slow_tick(")]
check("the tick asks for the reminder, parked or not", "self.rig_recharge_check(self._rigs_here())" in tick)

print("\n-- in the app --")


class Window:
    """Just enough of the window for the reminder."""
    settings = {"rig_recharge_say": True, "rig_recharge_min": 6}

    def __init__(self):
        self.said, self.flashed, self.spoken = [], [], []

    def say(self, text, colour=None):
        self.said.append(text)

    def flash(self, title, detail="", colour=None):
        self.flashed.append((title, detail))

    def speak(self, line_id, force=False, theme=None, rate=None):
        self.spoken.append(line_id)
        return True

    def rig_label(self, rig):
        return str(rig["n"])


check("the window has the method", hasattr(APP.EDSMT, "rig_recharge_check"))
if hasattr(APP.EDSMT, "rig_recharge_check"):
    win = Window()
    run = lambda rigs, now: APP.EDSMT.rig_recharge_check(win, rigs, now)   # noqa: E731
    rigs = [{"n": 1, "srv": "1", "at": 1000.0, "t": 0}]
    check("quiet before the time", run(rigs, 1200.0) == [] and not win.said)
    got = run(rigs, 1000.0 + 6 * 60 + 1)
    check("said at six minutes", [r["n"] for r in got] == [1] and len(win.said) == 1, win.said)
    check("worded as an estimate", "probably" in win.said[0], win.said)
    check("shown on the screen too", len(win.flashed) == 1, win.flashed)
    check("spoken", win.spoken == ["rig_recharge"], win.spoken)
    run(rigs, 1000.0 + 20 * 60)
    check("once for a rig, never again", len(win.said) == 1 and len(win.spoken) == 1, win.said)
    rigs.append({"n": 2, "srv": "1", "at": 1000.0 + 700, "t": 0})
    run(rigs, 1000.0 + 700 + 6 * 60 + 1)
    check("the next rig has its own", len(win.said) == 2 and "2" in win.said[1], win.said)
    quiet = Window()
    quiet.settings = {"rig_recharge_say": False, "rig_recharge_min": 6}
    check("nothing when it is switched off",
          APP.EDSMT.rig_recharge_check(quiet, rigs, 99999.0) == [] and not quiet.said and not quiet.spoken)
    late = Window()
    late.settings = {"rig_recharge_say": True, "rig_recharge_min": 9}
    APP.EDSMT.rig_recharge_check(late, [{"n": 1, "srv": "1", "at": 0.0 + 1000, "t": 0}], 1000 + 8 * 60)
    check("the minutes are the ones set", not late.said)
    APP.EDSMT.rig_recharge_check(late, [{"n": 1, "srv": "1", "at": 1000.0, "t": 0}], 1000 + 9 * 60 + 1)
    check("and it comes at those", len(late.said) == 1, late.said)

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
