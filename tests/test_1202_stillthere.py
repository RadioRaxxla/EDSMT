"""1.202: "Still there? Update, or deposit depleted." is said from a recording in every voice.

Before, it was a line of the Windows voice alone: a recorded voice said
nothing at all. Now it is a line of the pack - 71 lines in each voice's folder
- and the voice picked says it from its own recording when it has the file.
The Windows voice still speaks the words. A recorded voice without the file
says nothing, and no other voice reads it in its place. When the question is
asked is not touched here (test_1202_stay.py, test_1202_visit.py).

    python tests/test_1202_stillthere.py
"""
import array
import io
import math
import os
import sys
import tempfile
import time
import wave

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)

import voice as VO          # noqa: E402

fails = []
TMP = tempfile.mkdtemp(prefix="edsmt-stillthere-")
RECORDED = ("celestia", "ship_computer", "flight_controller", "on_air")
WORDS = "Still there? Update, or deposit depleted."


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


class Stand:
    def __init__(self):
        self.lines = []
        self.stdin = self
        self.stderr = None

    def write(self, data):
        self.lines.append(data.decode("utf-8").strip())

    def flush(self):
        pass

    def close(self):
        pass

    def poll(self):
        return None

    def kill(self):
        pass

    def wait(self, timeout=None):
        return 0


def tone(seconds=0.08, rate=22050):
    frames = array.array("h", (int(8000 * math.sin(i * 0.2)) for i in range(int(seconds * rate))))
    if sys.byteorder == "big":
        frames.byteswap()
    out = io.BytesIO()
    with wave.open(out, "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(rate)
        handle.writeframes(frames.tobytes())
    return out.getvalue()


def heard(act, folders, wait=0.6):
    stand = Stand()
    sp = VO.Speaker(spawn=lambda: stand, folders=folders, cache_dir=os.path.join(TMP, "cache"))
    sp.comms = False
    got = act(sp)
    end = time.monotonic() + (3.0 if got else wait)
    while time.monotonic() < end and not [x for x in stand.lines if x[:2] in ("S ", "W ", "B ")]:
        time.sleep(0.01)
    time.sleep(0.05)
    sp.close()
    return got, [x for x in stand.lines if x[:2] in ("S ", "W ", "B ")]


print("== the line ==")
check("it is a line of the pack, not one of the Windows voice alone",
      "still_there" in VO.LINES and "still_there" not in VO.SPOKEN_ONLY and VO.SPOKEN_ONLY == {})
check("the same approved words in all four voices and for Windows",
      all(VO.line_text("still_there", t) == WORDS for t in RECORDED + ("windows",)),
      [VO.line_text("still_there", t) for t in RECORDED + ("windows",)])
check("71 lines, 70 before", len(VO.LINES) == 71, len(VO.LINES))
check("Celestia has one take of it", VO.take_count("still_there", "celestia") == 1)

print("== the recordings are in the tree: 71 in each voice ==")
for theme in RECORDED:
    folder = os.path.join(REPO, "voice", theme)
    names = sorted(n[:-4] for n in os.listdir(folder) if n.endswith(".wav"))
    check("%s: exactly the 71 lines of the pack, still_there among them" % theme,
          names == sorted(VO.LINES) and "still_there" in names, (len(names), sorted(set(names) ^ set(VO.LINES))[:4]))
    with wave.open(os.path.join(folder, "still_there.wav"), "rb") as w:
        ok = (w.getnchannels(), w.getsampwidth(), w.getframerate()) == (1, 2, 22050) and 1.0 < w.getnframes() / 22050.0 < 8.0
    check("%s: 22,050 Hz mono 16-bit, a sensible length" % theme, ok)

print("== said from the recording ==")
for theme in RECORDED:
    got, lines = heard(lambda sp, t=theme: sp.say_line("still_there", t), [REPO])
    want = os.path.join(REPO, "voice", theme, "still_there.wav")
    check("%s plays its own recording and nothing is read" % theme, got is True and lines == ["W " + want], lines)
root = os.path.join(TMP, "only-ship")
os.makedirs(os.path.join(root, "voice", "ship_computer"))
open(os.path.join(root, "voice", "ship_computer", "still_there.wav"), "wb").write(tone())
for theme in ("celestia", "flight_controller", "on_air"):
    got, lines = heard(lambda sp, t=theme: sp.say_line("still_there", t), [root])
    check("%s with no recording of it says nothing, and does not borrow another voice's" % theme,
          got is False and lines == [], lines)
got, lines = heard(lambda sp: sp.say_line("still_there", "windows"), [root])
check("the Windows voice speaks the words, as now", got is True and lines == ["S " + WORDS], lines)
got, lines = heard(lambda sp: sp.say_line("still_there", "windows"), [REPO])
check("and never plays a recording, though all four are there", got is True and lines == ["S " + WORDS], lines)

print("== the places that count the lines ==")
cel = VO.unrecorded("celestia", [REPO])
check("nothing of the pack is left unrecorded in any voice but Celestia's own check", all(
    VO.unrecorded(t, [REPO]) == [] for t in ("ship_computer", "flight_controller", "on_air")))
check("and Celestia's free install has all 71 Basic lines as well", cel == [], cel)

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
