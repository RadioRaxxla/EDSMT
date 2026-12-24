"""1.204: orders spoken to EDSMT.

    python tests/test_1204_voiceorders.py
"""
import io
import os
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-voiceorders-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

import edsmt as APP       # noqa: E402
import deckbuttons as DK  # noqa: E402
import voiceorders as VOR  # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)



print("\n-- the orders --")
known = VOR.orders("en")
check("each starts with the word that calls it", all(w.startswith("Rhino ") for w, _a in known), known)
check("each does a job EDSMT has", all(action in DK.NAMES for _w, action in known), known)
check("rig two down is rig 2 down, up is up", ("Rhino rig two down", "rig2") in known
      and ("Rhino rig two up", "rig2up") in known)
check("nothing other commanders would see", not {"worked_out", "deposit_out"} & {a for _w, a in known})
for code in VOR.LANGUAGES:
    rows = VOR.orders(code)
    check("%s: the same jobs in the same order, no two said alike" % code,
          [a for _w, a in rows] == [a for _w, a in known] and len({w for w, _a in rows}) == len(rows)
          and not any("%" in w or "|" in w for w, _a in rows), rows)
check("a language Windows cannot listen in is English", VOR.listen_language("ru") == "en"
      and VOR.orders("ru") == known)

print("\n-- what the listener says --")
check("an order it was sure of", VOR.parse("HEARD 2 91\r\n", known) == ("order", "deposit", "Rhino mark deposit"))
check("not one it was unsure of", VOR.parse("HEARD 2 55", known) is None)
check("nor junk", [VOR.parse(t, known) for t in ("HEARD 999 90", "HEARD x", "", None, "hello")] == [None] * 5)
check("ready, no recogniser, stopped", [VOR.parse(t, known)[0] for t in ("READY en-GB", "NONE", "FAILED no mic")]
      == ["ready", "none", "failed"])
check("trouble says what to do", VOR.said("failed", "no mic")[1] and "microphone" in VOR.said("failed", "no mic")[0]
      and VOR.said("none", "")[1] and not VOR.said("ready", "en-GB")[1])
script = VOR.SCRIPT
check("the script is plain, so no code page can break it", script.isascii())
check("it never writes out what was said, only which order", "Result.Text" not in script and "$got.Text" not in script)
check("it goes when EDSMT goes", "EDSMT_PARENT" in script)
check("it uses no network", not any(word in script.lower() for word in ("http", "web", "download", "invoke-")))
check("anywhere but Windows there is none", os.name == "nt" or VOR.windows_spawn(None) is None)


class Process:
    def __init__(self, text):
        self.stdout, self.ended = io.BytesIO(text), False

    def terminate(self):
        self.ended = True


started = []


def spawn(language, words, wav=""):
    started.append((language, words, Process(b"READY en-GB\r\nHEARD 2 90\r\nHEARD 4 88\r\nHEARD 1 20\r\n")))
    return started[-1][2]


def settled(ears, want):
    got, end = [], time.time() + 5
    while len(got) < want and time.time() < end:
        got += ears.take()
        time.sleep(0.01)
    return got


print("\n-- on and off --")
ears = VOR.Listener(spawn)
check("off starts nothing", ears.follow(False) is False and not started)
check("on starts it once", ears.follow(True, "en") and not ears.follow(True, "en") and len(started) == 1)
check("what it heard comes back in order", [g[:2] for g in settled(ears, 3)]
      == [("ready", "en-GB"), ("order", "deposit"), ("order", "rig1")])
check("ended by itself, it is not started over and over", not ears.follow(True, "en") and len(started) == 1)
check("another language starts it again", ears.follow(True, "de") and started[-1][0] == "de" and started[0][2].ended)
ears.follow(False)
check("switched off it is ended", started[-1][2].ended and ears.language is None)


def broken(*_args):
    raise OSError("no such file")


ears = VOR.Listener(broken)
ears.follow(True)
check("one that will not start says so", ears.take()[0][0] == "failed")

print("\n-- in the app --")


class Keys:
    def __init__(self):
        self.events = self
        self.got = []

    def put(self, action):
        self.got.append(action)


class App:
    follow_orders = APP.EDSMT.follow_orders

    def __init__(self, on):
        self.settings, self.hotkeys, self.lines = {"spoken_orders": on}, Keys(), []

    def say(self, text, colour=None):
        self.lines.append(text)

    def trouble(self, what, exc):
        self.lines.append("TROUBLE %s %s" % (what, exc))


app = App(False)
check("off: no listener is made", app.follow_orders() == 0 and not hasattr(app, "_ears") and not app.lines)
app = App(True)
app._ears = VOR.Listener(spawn)
end = time.time() + 5
while len(app.hotkeys.got) < 2 and time.time() < end:
    app.follow_orders()
    time.sleep(0.01)
check("an order goes where the key's press goes", app.hotkeys.got == ["deposit", "rig1"], (app.hotkeys.got, app.lines))
check("and the status line says what was heard", "Heard: Rhino mark deposit." in app.lines, app.lines)
app.settings["spoken_orders"] = False
app.follow_orders()
check("switched off in Settings, it ends", app._ears.process is None)
check("off as it ships, with a tip", APP.DEFAULT_SETTINGS["spoken_orders"] is False
      and len(APP.SETTING_TIPS.get("spoken_orders", "")) > 40)

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
