"""1.202: a direction by the clock - "340 metres, two o'clock" - from a voice's recordings.

A spoken direction to a pin, a waypoint or a rig is a distance and a place on
the clock face. The twelve clock positions are recordings like the compass
points: clock_0 "dead ahead" to clock_11 "eleven o'clock" (clock_6 "behind
you"). A voice that has the distance block and the clock block says the
direction as one joined recording, the way a compass direction is said; with
either missing a recorded voice says nothing - never half, never another
voice's - and the Windows voice reads the words. Proved here with made-up
block files in a temporary folder for each of the four voices, so it holds the
day a voice's blocks arrive.

    xvfb-run -a -s "-screen 0 1920x1200x24" python3.12 tests/test_1202_clockblocks.py
"""
import array
import os
import sys
import tempfile
import time
import wave

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)

import voice as VO          # noqa: E402
import voiceblocks as VB    # noqa: E402

fails = []
TMP = tempfile.mkdtemp(prefix="edsmt-clock-")
RECORDED = ("celestia", "ship_computer", "flight_controller", "on_air")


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


def put(theme, ident, root, body=1000, amp=12000, pad=60):
    folder = os.path.join(root, "voice", theme)
    os.makedirs(folder, exist_ok=True)
    samples = array.array("h", [0] * pad + [amp] * body + [0] * pad)
    with wave.open(os.path.join(folder, ident + ".wav"), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(22050)
        out.writeframes(samples.tobytes())


def say(theme, root, metres, offset, text=None, comms=False):
    stand = Stand()
    sp = VO.Speaker(spawn=lambda: stand, folders=[root], cache_dir=os.path.join(TMP, "cache"))
    sp.comms = comms
    ok = sp.say_clock(metres, offset, theme, text=text)
    end = time.monotonic() + (5 if ok else 0.6)
    while time.monotonic() < end and not [x for x in stand.lines if x[:2] in ("S ", "W ")]:
        time.sleep(0.01)
    time.sleep(0.05)
    sp.close()
    return ok, [x for x in stand.lines if x[:2] in ("S ", "W ")], sp


print("== the twelve clock blocks ==")
check("twelve, clock_0 to clock_11, with the words the clock face says",
      [i for i, _w in VB.CLOCK] == ["clock_%d" % n for n in range(12)]
      and tuple(w for _i, w in VB.CLOCK) == VO.CLOCK, VB.CLOCK)
check("clock_6 is behind you and clock_0 dead ahead",
      dict(VB.CLOCK)["clock_6"] == "behind you" and dict(VB.CLOCK)["clock_0"] == "dead ahead")
check("every block is listed for the recording sheet: 304 number blocks and 12 clock",
      len(VB.NUMBER_BLOCKS) == 304 and len(VB.ALL_BLOCKS) == 316
      and set(VB.ALL_BLOCKS) == set(VB.NUMBER_BLOCKS) | {i for i, _w in VB.CLOCK})
same = all(VB.clock_blocks(deg) == ["clock_%d" % VO.CLOCK.index(VO.clock_words(deg))]
           for deg in [d / 2.0 for d in range(-720, 721)])
check("the block is the hour VO.clock_words says, at every half degree round the dial", same)
check("two o'clock is 60, nine o'clock -90, behind you 180 or -180, dead ahead 0 or 14",
      VB.clock_blocks(60) == ["clock_2"] and VB.clock_blocks(-90) == ["clock_9"]
      and VB.clock_blocks(180) == ["clock_6"] and VB.clock_blocks(-180) == ["clock_6"]
      and VB.clock_blocks(0) == ["clock_0"] and VB.clock_blocks(14.9) == ["clock_0"]
      and VB.clock_blocks(15) == ["clock_1"])
check("not a number: no block", VB.clock_blocks(None) is None and VB.clock_blocks("x") is None
      and VB.clock_blocks(float("nan")) is None and VB.clock_blocks(float("inf")) is None)
check("a direction is the distance and the clock position",
      VB.clock_direction_blocks(340, 60) == ["dist_m_340", "clock_2"]
      and VB.clock_direction_blocks(2400, -90) == ["dist_km_2p4", "clock_9"]
      and VB.clock_direction_blocks(1, 0) == ["dist_m_1", "clock_0"])
check("a part that cannot be said makes no line",
      VB.clock_direction_blocks(120000, 60) is None and VB.clock_direction_blocks(340, None) is None)
check("the words of it, for the history and the Windows voice",
      VO.clock_text(340, 60) == "340 metres, two o'clock" and VO.clock_text(2400, 180) == "2.4 kilometres, behind you")

print("== the number blocks are a different list from the clock ==")
check("a clock block is not a take of another", all(
    not (VO.TAKE_FILE.match(i + ".wav") and VO.TAKE_FILE.match(i + ".wav").group("stem") in VB.ALL_BLOCKS)
    for i in VB.ALL_BLOCKS))
folders = [os.path.join(TMP, "none")]
check("with nothing recorded every block is still to record",
      VO.missing_blocks("on_air", folders) == sorted(VB.ALL_BLOCKS))

print("== made-up blocks: one joined recording, in every voice ==")
GAP = int(22050 * VB.JOIN_GAP_MS / 1000.0)
for theme in RECORDED:
    root = os.path.join(TMP, "full-" + theme)
    for ident in ("dist_m_340", "dist_km_2p4") + tuple(i for i, _w in VB.CLOCK):
        put(theme, ident, root)
    ok, got, sp = say(theme, root, 340.0, 60.0, text="Pin 2, 340 metres, two o'clock")
    check("%s: said, as one file" % theme, ok and len(got) == 1 and got[0].startswith("W "), got)
    if got and got[0].startswith("W "):
        with wave.open(got[0][2:], "rb") as w:
            frames = w.getnframes()
        check("%s: the distance, a breath, the clock position - nothing else" % theme,
              frames == 2000 + GAP, frames)
    check("%s: the history says the words of the direction" % theme,
          sp.history() and sp.history()[0][1] == "340 metres, two o'clock", sp.history())
    for hour in range(12):
        ok, got, _sp = say(theme, root, 2400.0, hour * 30.0)
        if not (ok and len(got) == 1):
            break
    check("%s: all twelve positions are said" % theme, ok and len(got) == 1, (hour, got))

print("== a part missing: nothing is said, never half ==")
for theme in RECORDED:
    root = os.path.join(TMP, "gap-" + theme)
    for ident in ("dist_m_340",) + tuple(i for i, _w in VB.CLOCK if i != "clock_2"):
        put(theme, ident, root)
    ok, got, _sp = say(theme, root, 340.0, 60.0, text="Pin 2, 340 metres, two o'clock")
    check("%s: no clock_2: nothing, and False" % theme, ok is False and got == [], (ok, got))
    ok, got, _sp = say(theme, root, 2400.0, 60.0)
    check("%s: no dist_km_2p4: nothing" % theme, ok is False and got == [], (ok, got))
    ok, got, _sp = say(theme, root, 340.0, 90.0)
    check("%s: both there for another position: said" % theme, ok is True and len(got) == 1, (ok, got))

print("== no other voice's recording is borrowed ==")
root = os.path.join(TMP, "borrow")
for ident in ("dist_m_340",) + tuple(i for i, _w in VB.CLOCK):
    put("celestia", ident, root)
for theme in ("ship_computer", "flight_controller", "on_air"):
    ok, got, _sp = say(theme, root, 340.0, 60.0, text="Pin 2, 340 metres, two o'clock")
    check("%s: Celestia's blocks are not played for it, nor the words read" % theme, ok is False and got == [], (ok, got))

print("== the Windows voice reads the words ==")
ok, got, _sp = say("windows", os.path.join(TMP, "full-celestia"), 340.0, 60.0, text="Pin 2, 340 metres, two o'clock")
check("with text given, that is read - and no recording is played",
      ok is True and got == ["S Pin 2, 340 metres, two o'clock"], got)
ok, got, _sp = say("windows", os.path.join(TMP, "none"), 340.0, 60.0)
check("without, the distance and the clock position", ok is True and got == ["S 340 metres, two o'clock"], got)
ok, got, _sp = say("windows", os.path.join(TMP, "none"), 340000.0, 60.0)
check("a hundred kilometres and more has no block, and the Windows voice still reads it",
      ok is True and got and got[0].startswith("S 340 kilometres"), got)
root = os.path.join(TMP, "full-on_air")
ok, got, _sp = say("on_air", root, 340000.0, 60.0)
check("but a recorded voice says no distance it has no block for", ok is False and got == [], (ok, got))

print("== the comm sound, where the voice has one ==")
for theme, wants in (("flight_controller", True), ("on_air", False)):
    root = os.path.join(TMP, "full-" + theme)
    stand = Stand()
    sp = VO.Speaker(spawn=lambda: stand, folders=[root], cache_dir=os.path.join(TMP, "cache-fx"))
    sp.comms = True
    ok = sp.say_clock(340.0, 60.0, theme, place="srv")
    end = time.monotonic() + 8
    while time.monotonic() < end and not [x for x in stand.lines if x[:2] in ("S ", "W ")]:
        time.sleep(0.02)
    sp.close()
    got = [x for x in stand.lines if x[:2] in ("S ", "W ")]
    check("%s: one recording%s" % (theme, ", given the Rhino's set" if wants else ", plain"),
          ok and len(got) == 1 and got[0].startswith("W ")
          and ((os.sep + "srv" + os.sep) in got[0]) == wants, got)

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
