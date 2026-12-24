"""1.204: recordings that come in a later voice pack are said by this EDSMT.

The recharge reminder, a mining location's number and a distance of a hundred
kilometres or more have no recording yet. Each is looked for, so a pack that
brings one is heard at once - and until then nothing changes: the Windows
voice reads them, a recorded voice is quiet, no voice fills in for another.
"""

import array
import os
import shutil
import sys
import tempfile
import wave

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.environ.get("EDSMT_REPO") or os.path.dirname(HERE)
sys.path.insert(0, REPO)
import voice as VO           # noqa: E402
import voiceblocks as VB     # noqa: E402
import voicemoments as VM    # noqa: E402

fails = []


def check(label, good, detail=""):
    print("  %s  %s%s" % ("PASS" if good else "FAIL", label, "" if good else "   <-- %r" % (detail,)))
    if not good:
        fails.append(label)


TMP = tempfile.mkdtemp(prefix="edsmt-later-")
RECORDED = ("celestia", "ship_computer", "flight_controller", "on_air")


def put(root, theme, name):
    path = os.path.join(root, "voice", theme, name + ".wav")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with wave.open(path, "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(22050)
        out.writeframes(array.array("h", [9000] * 800).tobytes())
    return path


def speaker(root):
    made = VO.Speaker(spawn=lambda: None, folders=[root])
    made.comms, made.sent = False, []
    made._send = lambda line: made.sent.append(line) or True
    return made


empty = os.path.join(TMP, "empty")
os.makedirs(empty)
try:
    print("-- with nothing recorded, as it was --")
    sp = speaker(empty)
    check("the Windows voice reads the reminder", sp.say_line("rig_recharge", "windows")
          and sp.sent == ["S " + VO.speakable(VO.SPOKEN_ONLY["rig_recharge"])], sp.sent)
    for theme in RECORDED:
        sp = speaker(empty)
        check("%s: quiet about all three" % theme,
              not sp.say_line("rig_recharge", theme) and not sp.say_number(4, theme)
              and not sp.can_say_number(4, theme) and not sp.say_clock(120000, 60, theme)
              and sp.sent == [], sp.sent)
    sp = speaker(empty)
    check("the Windows voice says a number", sp.can_say_number(4, "windows") and sp.say_number(4, "windows")
          and sp.sent == ["S 4"], sp.sent)
    sp = speaker(empty)
    sp.say_clock(120000, 60, "windows")
    check("and a far distance to the kilometre, as before", sp.sent and "120 kilometres" in sp.sent[0], sp.sent)

    print("-- the reminder, recorded --")
    for theme in RECORDED:
        root = os.path.join(TMP, "r-" + theme)
        first, second = put(root, theme, "rig_recharge"), put(root, theme, "rig_recharge_2")
        sp = speaker(root)
        for _ in range(6):
            sp.say_line("rig_recharge", theme, detail="short")
        check("%s plays its own, both takes, never one twice running" % theme,
              set(sp.sent) == {"W " + first, "W " + second}
              and all(a != b for a, b in zip(sp.sent, sp.sent[1:])), sp.sent)
        check("%s: What did it say? has the words" % theme,
              sp._said and "recharging" in sp._said[-1][1], list(sp._said)[-1:])
    sp = speaker(os.path.join(TMP, "r-celestia"))
    check("one voice's recording is never played for another",
          not sp.say_line("rig_recharge", "on_air") and sp.sent == [], sp.sent)
    check("and the Windows voice still reads its own", sp.say_line("rig_recharge", "windows")
          and sp.sent[0].startswith("S "), sp.sent)

    print("-- numbers --")
    check("one to forty have a block, nothing else has", VB.number_blocks(1) == ["num_1"]
          and VB.number_blocks("40") == ["num_40"] and VB.number_blocks(0) is None
          and VB.number_blocks(41) is None and VB.number_blocks("x") is None and VB.number_blocks(None) is None)
    root = os.path.join(TMP, "n")
    path = put(root, "celestia", "num_7")
    sp = speaker(root)
    check("a recorded number is played", sp.can_say_number(7, "celestia") and sp.say_number(7, "celestia")
          and sp.sent[0][:2] == ("JOIN", [path]), sp.sent)
    check("one that is not recorded is not", not sp.can_say_number(8, "celestia") and not sp.say_number(8, "celestia"))
    can = lambda n: sp.can_say_number(n, "celestia")       # noqa: E731
    check("a touchdown says a number it has, whole",
          VM.touchdown_voice("7", 7, False, can) == [("line", "touchdown_hint"), ("number", 7), ("number", 7),
                                                     ("line", "locations_on_body")])
    check("and never half a line for one it has not",
          VM.touchdown_voice("8", 9, False, can) == [("line", "locations_on_body")],
          VM.touchdown_voice("8", 9, False, can))

    print("-- a hundred kilometres and more --")
    check("one phrase for all of them", VB.spoken_distance_blocks(99499) == ["dist_km_99"]
          and VB.spoken_distance_blocks(99500) == [VB.FAR] == VB.spoken_distance_blocks(4e6))
    check("rubbish is still nothing", VB.spoken_distance_blocks("x") is None and VB.spoken_distance_blocks(None) is None
          and VB.spoken_distance_blocks(float("nan")) is None and VB.spoken_distance_blocks(float("inf")) is None)
    root = os.path.join(TMP, "f")
    far, two = put(root, "on_air", VB.FAR), put(root, "on_air", "clock_2")
    sp = speaker(root)
    check("said, once recorded, with its direction", sp.say_clock(120000, 60, "on_air")
          and sp.sent[0][:2] == ("JOIN", [far, two]), sp.sent)

    print("-- the lists are what they were --")
    check("316 blocks still, and none of these is missing from a pack",
          len(VB.ALL_BLOCKS) == 316 and not set(VB.EXTRA_BLOCKS) & set(VB.ALL_BLOCKS)
          and not set(VB.EXTRA_BLOCKS) & set(VO.missing_blocks("celestia", [empty])))
    check("41 more can be recorded, each with its words",
          len(set(VB.EXTRA_BLOCKS)) == 41 and all(VB.WORDS.get(i) for i in VB.EXTRA_BLOCKS))
finally:
    shutil.rmtree(TMP, ignore_errors=True)

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
