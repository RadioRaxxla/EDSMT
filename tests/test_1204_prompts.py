"""1.204: a spoken line is said three times at most for one event, and the app
log says why each prompt was said and how many were acted on.

    python tests/test_1204_prompts.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-prompts-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

import promptlog as PL  # noqa: E402
import edsmt as APP     # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


print("-- the cap --")
book = PL.Prompts()
got = [book.allow("still_there", "7", now=t) for t in (0, 10, 20, 30, 40)]
check("three times for one event, no more", got == [True, True, True, False, False], got)
check("another event has its own three", book.allow("still_there", "8", now=41))
check("another line too", book.allow("rig_limit_warning", "7", now=42))
check("asked again and again, it stays quiet",
      not any(book.allow("still_there", "7", now=40 + n * 300) for n in range(1, 8)))
check("after ten quiet minutes it is a new event",
      book.allow("still_there", "7", now=2140 + PL.QUIET_S))
check("an app with no book says everything", PL.may(object(), "still_there", "1"))

print("-- why, and whether it was done --")
lines = []
book = PL.Prompts(write=lines.append)
book.note_said("deposit_marked", now=0)
check("a plain confirmation is not a prompt", lines == [] and book.said == 0, lines)
book.note_said("hint_deploy_srv", now=0)
check("a prompt goes in the log with its reason",
      lines and "hint_deploy_srv" in lines[-1] and "landed" in lines[-1], lines)
book.saw_event({"event": "LaunchSRV"}, now=20)
book.note_said("hint_recall_ship", now=30)
book.saw_event({"event": "Touchdown", "PlayerControlled": True}, now=40)
check("your own landing is not the ship being recalled", book.done_count == 1, book.done_count)
book.saw_event({"event": "Touchdown", "PlayerControlled": False}, now=50)
book.note_said("hint_handbrake", now=60)
book.saw_flags(PL.FLAG_HANDBRAKE, now=61)
book.note_said("hint_board_ship", now=70)
book.saw_event({"event": "DockSRV"}, now=70 + PL.FOLLOW_S + 1)
check("done much later does not count", book.done_count == 3, book.done_count)
book.allow("hint_dismiss_ship", "attack", now=80, why="your ship is under attack")
book.note_said("hint_dismiss_ship", now=80)
check("the reason given for this saying is the one written",
      "under attack" in lines[-1], lines[-1])
book.note_said("high_gravity", now=90)
check("nothing is written before the hour is out", book.tick(now=100) == "")
line = book.tick(now=PL.HOUR_S)
check("then one line with the count", line == "prompts in 60 min: 6 said, 5 asked for something "
      "the app can see, 3 done.", line)
check("in the log", lines[-1] == line)
check("and the count starts again", book.said == 0 and book.tick(now=PL.HOUR_S * 3) == "")
book.note_said("high_gravity", now=20000)
check("closing writes what there is", "1 said" in book.tick(now=20060, closing=True))

print("-- in the app --")


class Voice:
    def __init__(self):
        self.lines = []

    def say_line(self, line_id, *args, **kwargs):
        self.lines.append(line_id)
        return True

    def set_rate(self, rate):
        pass

    def set_device(self, device):
        pass

    def set_volume(self, volume):
        pass

    def problem(self, since=0.0):
        return ""


class App:
    rig_warning_allowed = getattr(APP.EDSMT, "rig_warning_allowed", None)

    def __init__(self):
        self.prompts = PL.Prompts(write=self.written)
        self.rigs_at = {"rigs": [{"n": 1, "at": 100.0}]}
        self.log = []

    def written(self, text):
        self.log.append(text)

    def rig_label(self, rig):
        return str(rig.get("n"))

    def trouble(self, stage, exc):
        self.log.append("%s: %s" % (stage, exc))


if App.rig_warning_allowed is None:
    check("the app has one place that caps a rig warning", False)
else:
    app = App()
    got = [app.rig_warning_allowed({"label": "1"}, "far") for _ in range(5)]
    check("a rig warning is heard three times at most for one rig", got.count(True) == 3, got)
    got = [app.rig_warning_allowed({"label": "1"}, "final") for _ in range(5)]
    check("the last warning has its own three", got.count(True) == 3, got)
    app.rigs_at = {"rigs": [{"n": 1, "at": 900.0}]}
    check("the rig set down again is a new one", app.rig_warning_allowed({"label": "1"}, "far"))
    PL.sounded(app, "rig_limit_warning")
    check("a sounding goes in the log", any("rig_limit_warning" in s for s in app.log), app.log)

real = APP.EDSMT.__new__(APP.EDSMT)
wrote = []
real.__dict__.update(settings={"voice_mode": True}, voice=Voice(),
                     prompts=PL.Prompts(write=wrote.append))
real.__dict__["voice_packs"] = lambda speaker: None
real.__dict__["voice_trouble"] = lambda: ""
real.__dict__["voice_detail_now"] = lambda: "normal"
real.__dict__["point_audio"] = lambda speaker=None: ""
real.speak("high_gravity")
real.speak("deposit_marked")
check("speaking writes why, for prompts only",
      len(wrote) == 1 and "high_gravity" in wrote[0], wrote)

with open(os.path.join(REPO, "edsmt.py"), encoding="utf-8") as handle:
    source = handle.read()
check("Still there? is capped by deposit, yours and another's",
      source.count('PL.may(self, "still_there"') == 2)
check("the ship-under-attack line is capped", 'PL.may(self, "hint_dismiss_ship", "attack"' in source)
check("the deploy line is capped by body", 'PL.may(self, "deploy_clear"' in source)
check("both rig warnings ask first, sound or voice",
      source.count("self.rig_warning_allowed(farthest, ") == 2)
check("the count is written as the app closes", "book.tick(closing=True)" in source)

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
