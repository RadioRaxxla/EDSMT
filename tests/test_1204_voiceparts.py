"""1.204: lines built from parts - an opener before a line, an ending after it.

A voice heard for hours must not say the same thing the same way. Short
openers and endings are recorded apart and joined to a line as it is said:
sometimes an opener, sometimes an ending, never one of the last six played,
never with Short, and never from another voice. A voice with no parts
recorded says its lines exactly as before.

    python tests/test_1204_voiceparts.py
"""
import array
import io
import math
import os
import random
import re
import sys
import tempfile
import time
import wave

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)

import voice as VO          # noqa: E402

fails = []
TMP = tempfile.mkdtemp(prefix="edsmt-voice-parts-")


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


class Stand:
    """A speech process that only notes what it is handed."""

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


def tone(seconds=0.05, rate=22050):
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


def put(root, theme, name):
    path = os.path.join(root, "voice", theme, *name.split("/"))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as handle:
        handle.write(tone())
    return path


def speaker(folders, seed=1204):
    stand = Stand()
    sp = VO.Speaker(spawn=lambda: stand, folders=folders, cache_dir=os.path.join(TMP, "cache"))
    sp.comms = False
    sp._random = random.Random(seed)
    return sp, stand


def until(done, seconds=30.0):
    """Wait for it, however slow the machine: never for a fixed time."""
    end = time.monotonic() + seconds
    while not done():
        if time.monotonic() > end:
            return False
        time.sleep(0.01)
    return True


def say_until_taken(say, *args):
    """The Speaker's queue is short and turns a line away when it is full:
    say it again until there is room."""
    return until(lambda: say(*args))


print("== the parts and the lines they go with ==")
check("fourteen openers, and endings in three groups of ten, eight and six",
      len(VO.PART_OPENERS) == 14
      and [len(VO.PART_ENDINGS[g]) for g in ("find", "move", "wrap")] == [10, 8, 6])
every = list(VO.PART_OPENERS) + [w for g in VO.PART_ENDINGS.values() for w in g]
check("thirty-eight parts, none twice", len(every) == 38 and len(set(every)) == 38)
check("each is plain ASCII with only her acting directions in brackets",
      all(w.isascii() and set(re.findall(r"\[([^\]]*)\]", w))
          <= {"curious", "sighs", "scoffs", "giggles", "laughs", "clears throat"} for w in every))
check("none tells a commander to board the ship", not any("board" in w.lower() for w in every))
check("the lines that take parts are lines of the pack, each with a group that exists",
      all(i in VO.LINES and g in VO.PART_ENDINGS for i, g in VO.PART_ENDING_FOR.items())
      and set(VO.PART_ENDING_FOR) == {"arrived", "pin_reached", "deposit_marked", "signal_logged",
                                      "deposit_updated", "border_set", "next_pin", "nearest",
                                      "hold_full", "rigs_all_up"})
check("a part's id is its file name, and its words are found by it",
      VO.part_ids("open")[0] == "part_open_1" and VO.part_ids("find")[-1] == "part_end_find_10"
      and VO.part_words("part_open_2") == "Right then." and VO.part_words("part_end_wrap_6") == "I'm almost impressed."
      and VO.part_words("part_open_99") == "" and VO.part_words("arrived") == "")

print("== a voice with no parts recorded says its lines as before ==")
root = os.path.join(TMP, "none")
line = put(root, "celestia", "arrived.wav")
sp, stand = speaker([root])
before = sp._random.getstate()
got = [say_until_taken(sp.say_line, "arrived", "celestia") for _ in range(20)]
until(lambda: len([x for x in stand.lines if x[:2] == "W "]) >= 20)
sp.close()
check("the line alone, every time", all(got) and set(x for x in stand.lines if x[:2] == "W ") == {"W " + line},
      stand.lines[:3])
check("and no pick is made for parts that are not there", sp._random.getstate() == before)

print("== with her parts recorded ==")
root = os.path.join(TMP, "parts")
line = put(root, "celestia", "arrived.wav")
put(root, "celestia", "short/arrived.wav")
put(root, "celestia", "online.wav")
for ident in VO.part_ids("open") + VO.part_ids("find") + VO.part_ids("move") + VO.part_ids("wrap"):
    put(root, "celestia", ident + ".wav")
rng = random.Random(7)
recent = {}
picks = [VO.pick_parts("arrived", "celestia", "normal", [root], recent, rng) for _ in range(3000)]
opened = [o for o, _e in picks if o]
ended = [e for _o, e in picks if e]
check("about one line in three gets an opener", 0.28 < len(opened) / 3000 < 0.39, len(opened))
check("about one in four gets an ending", 0.20 < len(ended) / 3000 < 0.30, len(ended))
check("every opener comes up, and every ending of the line's group and of no other",
      {os.path.basename(p)[:-4] for p in opened} == set(VO.part_ids("open"))
      and {os.path.basename(p)[:-4] for p in ended} == set(VO.part_ids("find")))
check("an opener is never one of the last six played",
      all(opened[i] not in opened[max(0, i - 6):i] for i in range(len(opened))))
check("nor an ending", all(ended[i] not in ended[max(0, i - 6):i] for i in range(len(ended))))
check("Short never gets parts",
      all(VO.pick_parts("arrived", "celestia", "short", [root], {}, rng) == ("", "") for _ in range(300)))
check("a line that takes no parts gets none",
      all(VO.pick_parts("online", "celestia", "normal", [root], {}, rng) == ("", "") for _ in range(300)))
check("another voice does not borrow hers",
      all(VO.pick_parts("arrived", "on_air", "normal", [root], {}, rng) == ("", "") for _ in range(300)))
check("hold_full ends from the wrap group, next_pin from the move group",
      {os.path.basename(e)[:-4] for _o, e in (VO.pick_parts("hold_full", "celestia", "normal", [root], {}, rng)
                                             for _ in range(600)) if e} <= set(VO.part_ids("wrap"))
      and {os.path.basename(e)[:-4] for _o, e in (VO.pick_parts("next_pin", "celestia", "normal", [root], {}, rng)
                                                 for _ in range(600)) if e} <= set(VO.part_ids("move")))

print("== said: one joined recording, and what was said is remembered whole ==")
sp, stand = speaker([root], seed=3)
for _ in range(60):
    say_until_taken(sp.say_line, "arrived", "celestia")
until(lambda: len([x for x in stand.lines if x[:2] == "W "]) >= 60)
said = [w for _t, w in sp.history()]
sp.close()
played = [x for x in stand.lines if x[:2] == "W "]
plain = VO.line_text("arrived", "celestia")
check("every line is played, some alone and some joined", len(played) == 60 and "W " + line in played
      and any(x != "W " + line for x in played), len(played))
check("a joined one is a file of the cache", all(x == "W " + line or os.path.join(TMP, "cache") in x for x in played))
check("the words remembered hold the line, with the opener before or the ending after",
      all(plain in w for w in said) and any(w != plain and not w.startswith(plain) for w in said)
      and any(w != plain and not w.endswith(plain) for w in said), said[:5])
check("and no acting direction is kept in them", not any("[" in w for w in said))

print("== a distance with a lead takes them too ==")
ok_blocks = VO.VB.direction_blocks("next_pin", 340, 90)
for ident in ok_blocks:
    put(root, "celestia", ident + ".wav")
sp, stand = speaker([root], seed=5)
for _ in range(40):
    say_until_taken(sp.say_direction, "next_pin", 340, 90, "celestia")
until(lambda: len(sp.history()) >= 40)
said = [w for _t, w in sp.history()]
sp.close()
move = [VO.speakable(VO.part_plain(w)) for w in VO.PART_ENDINGS["move"]]
check("the ending comes after the direction, from the move group",
      len(said) == 40 and any(any(w.endswith(m) for m in move) for w in said), said[:4])
sp, stand = speaker([root], seed=5)
sp.say_direction("", 340, 90, "celestia")
until(lambda: len(sp.history()) >= 1)
said = [w for _t, w in sp.history()]
sp.close()
check("a bare distance takes none", len(said) == 1 and said[0] == VO.direction_text("", 340, 90), said)

print()
if fails:
    print("%d FAILED" % len(fails))
    sys.exit(1)
print("All passed")
