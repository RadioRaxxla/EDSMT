"""1.204: Normal, Chatty and the hologram come with supporter voices.

Without supporter voices every voice answers Short - the recorded voices
from their Short recordings, the Windows voice from the Short words - and
there is no hologram. A supporter, a tester or staff hears the length picked.
A voice whose pack has no recordings of distances says none and does not
fail. Two takes withdrawn until they are recorded again are never picked.

    python tests/test_1204_supportergate.py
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
TMP = tempfile.mkdtemp(prefix="edsmt-supporter-gate-")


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
import packs as PX          # noqa: E402

RECORDED = ("celestia", "ship_computer", "flight_controller", "on_air")


def source(name):
    with open(os.path.join(REPO, name), encoding="utf-8") as handle:
        return handle.read()


def method(text, name):
    """The source of one method, up to the next def at the same depth."""
    hit = re.search(r"\n    def %s\(.*?(?=\n    def |\nclass )" % re.escape(name), text, re.S)
    return hit.group(0) if hit else ""


print("== the answer length in use ==")
for picked in ("short", "normal", "chatty", "Chatty", None, "nonsense"):
    check("without supporter voices %r is Short" % (picked,), VO.allowed_detail(picked, False) == "short")
check("with them Short is Short", VO.allowed_detail("short", True) == "short")
check("with them Normal is Normal", VO.allowed_detail("normal", True) == "normal")
check("with them Chatty is Chatty", VO.allowed_detail("Chatty", True) == "chatty")
check("with them nothing saved is the usual length", VO.allowed_detail(None, True) == VO.DEFAULT_DETAIL)
check("Settings says why, without them", "supporter" in VO.detail_hint(False) and "Short" in VO.detail_hint(False))
check("and says nothing with them", VO.detail_hint(True) == "")

print("== the Windows voice on Short ==")
shorts = VO.VOICE_SHORT.get("ship_computer", {})
check("the Ship computer has Short words", len(shorts) > 0, len(shorts))
for line_id in sorted(shorts)[:5]:
    check("%s: read in its Short words" % line_id,
          VO.script(line_id, "windows", "short") == shorts[line_id]
          and VO.script(line_id, "windows", "normal") == VO.LINES[line_id]["windows"])
other = next((i for i in VO.LINES if i not in shorts), None)
if other:
    check("a line with no Short words is read as before",
          VO.script(other, "windows", "short") == VO.LINES[other]["windows"])
root = os.path.join(TMP, "win")
put(root, "ship_computer", "short/%s.wav" % sorted(shorts)[0])
sp, stand = speaker([root])
got = sp.say_line(sorted(shorts)[0], "windows", detail="short")
time.sleep(0.2)
sp.close()
check("and it is read, never played from another voice's recording",
      got is True and [l for l in stand.lines if not l.startswith("R ")]
      == ["S " + VO.line_text(sorted(shorts)[0], "windows", "short")], stand.lines)

print("== Short recordings, for everyone ==")
for theme in RECORDED:
    folder = os.path.join(REPO, "voice", theme, "short")
    if not os.path.isdir(os.path.join(REPO, "voice", theme)):
        print("  SKIP  %s: no recordings in this tree" % theme)
        continue
    names = sorted(n for n in (os.listdir(folder) if os.path.isdir(folder) else ()) if n.lower().endswith(".wav"))
    check("%s: Short recordings are in the free set" % theme, len(names) >= 30, len(names))
    if names:
        line_id = names[0][:-4]
        found = VO.recording(line_id, theme, [REPO], detail="short")
        check("%s: Short plays the Short recording" % theme,
              os.path.basename(os.path.dirname(found)) == "short", found)
        check("%s: every Short recording is a line of the pack" % theme,
              all(n[:-4] in VO.LINES for n in names), [n for n in names if n[:-4] not in VO.LINES])
root = os.path.join(TMP, "short-none")
put(root, "celestia", "arrived.wav")
check("a line with no Short recording is said from its usual one",
      VO.recording("arrived", "celestia", [root], detail="short").endswith("arrived.wav"))

print("== takes withdrawn are never picked ==")
check("the two takes are listed", VO.PULLED_TAKES == {"celestia": frozenset(("rig_up_4_2", "rigs_all_up_3"))})
check("and their words are gone from the takes", not any(k in VO.TAKE_SCRIPTS.get("celestia", {})
                                                        for k in ("rig_up_4_2", "rigs_all_up_3")))
root = os.path.join(TMP, "pulled")
for name in ("rig_up_4.wav", "rig_up_4_2.wav", "rig_up_4_3.wav", "rigs_all_up.wav", "rigs_all_up_2.wav",
             "rigs_all_up_3.wav", "rigs_all_up_3.wav.rrv"):
    put(root, "celestia", name)
    put(root, "on_air", name)
got = [os.path.basename(p) for p in VO.recording_takes("rig_up_4", "celestia", [root])]
check("rig_up_4: the first and third, not the second", got == ["rig_up_4.wav", "rig_up_4_3.wav"], got)
got = [os.path.basename(p) for p in VO.recording_takes("rigs_all_up", "celestia", [root])]
check("rigs_all_up: the first and second, not the third, sealed or not",
      got == ["rigs_all_up.wav", "rigs_all_up_2.wav"], got)
got = [os.path.basename(p) for p in VO.recording_takes("rig_up_4", "on_air", [root])]
check("another voice's takes of the same name are its own", len(got) == 3, got)
sp, stand = speaker([root])
for _ in range(40):
    sp.say_line("rig_up_4", "celestia")
time.sleep(0.3)
played = " ".join(stand.lines)
sp.close()
check("forty times said, the withdrawn take never played", "rig_up_4_2" not in played and len(stand.lines) > 0,
      stand.lines[:3])

print("== a pack with no recordings of distances ==")
for theme in ("flight_controller", "on_air"):
    root = os.path.join(TMP, "lines-only-" + theme)
    for name in ("nearest.wav", "arrived.wav", "short/arrived.wav", "chatty/arrived-2.wav"):
        put(root, theme, name)
    sp, stand = speaker([root])
    got_dir = sp.say_direction("nearest", 2400.0, 45.0, theme, text="Platinum, 2.4 kilometres, two o'clock")
    got_clock = sp.say_clock(340.0, 60.0, theme, text="Pin 3, 340 metres, two o'clock")
    got_line = sp.say_line("arrived", theme)
    time.sleep(0.2)
    lines = [l for l in stand.lines if not l.startswith("R ")]    # the rate is not speech
    sp.close()
    check("%s: no distance and no clock position said, and nothing fails" % theme,
          got_dir is False and got_clock is False, (got_dir, got_clock))
    check("%s: its lines are still said, one recording" % theme,
          got_line is True and len(lines) == 1 and lines[0].startswith("W "), lines)

print("== who may ask for the packs ==")
check("a supporter's grant asks", PX.auth({"supporter": True, "grant": "g1"}, "") == {"Authorization": "Bearer g1"})
check("a tester's grant asks", PX.auth({"tester": True, "grant": "g2"}, "") == {"Authorization": "Bearer g2"})
check("a staff key asks", PX.auth({}, " key ") == {"Authorization": "Bearer key"})
check("a grant with neither role asks nothing", PX.auth({"grant": "g3"}, "") is None)
check("a role with no grant asks nothing", PX.auth({"tester": True}, "") is None)
check("nobody asks nothing", PX.auth(None, None) is None)

print("== the app's wiring ==")
app = source("edsmt.py")
allowed = method(app, "packs_allowed")
check("packs are for supporters, testers and staff",
      'perks_active("supporter")' in allowed and 'perks_active("tester")' in allowed
      and "community_token" in allowed, allowed[:200])
now = method(app, "voice_detail_now")
check("the length in use is asked of the voice, with the packs' answer",
      "VO.allowed_detail(" in now and "self.packs_allowed()" in now and 'return "short"' in now)
check("no line is spoken at the saved length unasked",
      'detail=settings.get("voice_detail")' not in app and app.count("detail=self.voice_detail_now()") == 4,
      app.count("detail=self.voice_detail_now()"))
wanted = method(app, "hologram_wanted")
check("no hologram without supporter voices",
      "self.packs_allowed()" in wanted and wanted.index("self.packs_allowed()") < wanted.index("holo_panel"))
load = method(app, "hologram_load")
check("no films without supporter voices, wherever a film lies", "VO.THEMES if allowed else ()" in load)
check("Settings says why Normal and Chatty are not heard",
      "hint=VO.detail_hint(self._supporter_voices())" in app and "def _supporter_voices(self)" in app)
guide = " ".join(source(os.path.join("docs", "GUIDE.md")).split())
check("the guide says the same",
      "Without them every voice answers Short, there is no hologram" in guide
      and "Short and Chatty answer as Normal does" not in guide)

print()
if fails:
    print("%d FAILED" % len(fails))
    sys.exit(1)
print("All passed")
