"""1.204: recorded lines that were never said are said at their moment.

"Next pin." is said when the pin being driven to gives way to the next pin
of the same rig plan. RIGS UP pressed in answer to "rigs from before the
relog - still there?" says the old rigs were cleared, not that they were
recovered. Two lines that would need a number said in the middle stay
unsaid: there is no recording of the numbers in most voices.

    python tests/test_1204_spokenlines.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-spokenlines-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

import voice as VO        # noqa: E402
import edsmt as APP       # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


with open(os.path.join(REPO, "edsmt.py"), encoding="utf-8") as handle:
    source = handle.read()

print("\n-- which of the seven are said --")
for line in ("bodies_ranked", "deploy_clear", "none_in_range", "next_pin"):
    check("%s is said by the app" % line, 'speak("%s")' % line in source)
check("rigs_cleared_relog is reached through the rigs-up line",
      'speak("rigs_cleared_relog")' in source and hasattr(VO, "rigs_up_line")
      and VO.rigs_up_line(100.0, 110.0, 2, 2) == "rigs_cleared_relog")
# Joined with row 740: these two are said on touchdown, through voicemoments.
check("touchdown_hint and locations_on_body are said through the touchdown rule",
      "VM.touchdown_voice(" in source)
for line in ("bodies_ranked", "deploy_clear", "none_in_range", "next_pin", "rigs_cleared_relog",
             "touchdown_hint", "locations_on_body"):
    check("%s is still a line of the pack" % line, line in VO.LINES, sorted(VO.LINES)[:3])

print("\n-- next pin: the pure rule --")
plan = {"system": "Sol", "body": "Sol 4 a", "at": 1000.0, "pins": [1, 2, 3]}
other = dict(plan, at=2000.0)
token = VO.plan_token(plan) if hasattr(VO, "plan_token") else None
rule = getattr(VO, "next_pin_line", lambda was, now: "missing")
check("a plan has a token, no plan has none", token is not None and VO.plan_token(None) is None)
check("the first pin of a plan says nothing", rule(None, (token, "pin:1")) is None)
check("the same pin again says nothing", rule((token, "pin:1"), (token, "pin:1")) is None)
check("on to another pin of the plan: Next pin.", rule((token, "pin:1"), (token, "pin:2")) == "next_pin")
check("the last pin done says nothing", rule((token, "pin:3"), None) is None)
check("a new plan says nothing (it was just announced)",
      rule((token, "pin:3"), (VO.plan_token(other), "pin:1")) is None)

print("\n-- next pin: as the app follows the voice --")


class Sonar:
    def follow(self, _range):
        pass


class App:
    follow_voice = APP.EDSMT.follow_voice

    def __init__(self):
        self.settings = {"voice_mode": True}
        self.spoken, self.view = [], {}
        self.earnings = None
        self.sonar = None
        self.cues = None

    def speak(self, line_id, force=False, theme=None, rate=None):
        self.spoken.append(line_id)
        return True

    def voice_view(self, now=None):
        return self.view

    def follow_cues(self, now=None, busy=False):
        return ""

    def say_directions(self, view, now=None):
        return ""

    def sweep_cue(self):
        return None


def pin(n, range_m, plan_token=token):
    return {"rhino": True, "pin": {"key": "pin:%d" % n, "name": "Pin %d" % n, "range_m": range_m,
                                   "offset": 0.0, "reach": 10.0, "plan": plan_token}}


app = App()
app.view = pin(1, 200.0)
app.follow_voice(1.0)
check("driving to the first pin: nothing said", app.spoken == [], app.spoken)
app.view = pin(1, 5.0)
app.follow_voice(2.0)
check("on the pin: pin reached", app.spoken == ["pin_reached"], app.spoken)
app.view = pin(2, 60.0)
app.follow_voice(3.0)
check("the rig is down and the next pin is the target: Next pin.",
      app.spoken == ["pin_reached", "next_pin"], app.spoken)
app.follow_voice(4.0)
app.follow_voice(5.0)
check("said once, not every tick", app.spoken.count("next_pin") == 1, app.spoken)
app.view = {"rhino": True}
app.follow_voice(6.0)
check("the last pin done: nothing more", app.spoken.count("next_pin") == 1, app.spoken)
app.view = pin(1, 80.0, VO.plan_token(other))
app.follow_voice(7.0)
check("a new plan's first pin: nothing", app.spoken.count("next_pin") == 1, app.spoken)
quiet = App()
quiet.settings = {"voice_mode": False}
quiet.view = pin(1, 200.0)
quiet.follow_voice(1.0)
quiet.view = pin(2, 200.0)
quiet.follow_voice(2.0)
check("Voice Mode off: nothing", quiet.spoken == [], quiet.spoken)

print("\n-- old rigs cleared after a relog --")
line = getattr(VO, "rigs_up_line", lambda *a, **k: "missing")
check("RIGS UP soon after the question, every rig an old one: old rigs cleared",
      line(100.0, 130.0, 3, 3) == "rigs_cleared_relog")
check("no question was asked: all rigs recovered", line(None, 130.0, 3, 3) == "rigs_all_up")
check("long after the question: all rigs recovered",
      line(100.0, 100.0 + VO.RELOG_ANSWER_S + 1, 3, 3) == "rigs_all_up")
check("a rig put down since the relog is among them: all rigs recovered",
      line(100.0, 130.0, 2, 3) == "rigs_all_up")
check("the last rig up by its own key: all rigs recovered",
      line(100.0, 130.0, 1, 1, picked=True) == "rigs_all_up")
check("nonsense in: all rigs recovered", line("x", 130.0, 1, 1) == "rigs_all_up")


class Game:
    game_started = 5000.0


class Rigs:
    rigs_up_line = APP.EDSMT.rigs_up_line

    def __init__(self, asked, asked_at):
        self.game = Game()
        self._relog_asked, self._relog_asked_at = asked, asked_at


import time     # noqa: E402
old = [{"n": 1, "at": 4000.0}, {"n": 2, "at": 4100.0}]
check("the app: asked this game session, RIGS UP at once: old rigs cleared",
      Rigs(5000.0, time.time() - 20).rigs_up_line(old) == "rigs_cleared_relog")
check("the app: the question was for an earlier game session: all rigs recovered",
      Rigs(3000.0, time.time() - 20).rigs_up_line(old) == "rigs_all_up")
check("the app: a rig marked since: all rigs recovered",
      Rigs(5000.0, time.time() - 20).rigs_up_line(old + [{"n": 3, "at": 5100.0}]) == "rigs_all_up")
check("the app: never asked: all rigs recovered", Rigs(None, None).rigs_up_line(old) == "rigs_all_up")
check("the question notes its time", "self._relog_asked_at = time.time()" in source)

print("\n-- never told to board while mining --")
for line in ("next_pin", "rigs_cleared_relog"):
    for theme, _name in VO.THEMES:
        words = VO.line_text(line, theme)
        check("%s in %s does not say board" % (line, theme), "board the ship" not in words.lower(),
              words)

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
