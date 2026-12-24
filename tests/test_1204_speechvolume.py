"""1.204: speech has a volume of its own - the recordings are turned down and
the Windows voice is told the figure.

    python tests/test_1204_speechvolume.py
"""
import base64
import io
import os
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-volume-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["XDG_DATA_HOME"] = os.path.join(TMP, "xdg")
os.environ["HOME"] = TMP

import commfx as CFX      # noqa: E402
import voice as VO        # noqa: E402
import edsmt as APP       # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


print("\n-- the figure --")
check("full to begin with", APP.DEFAULT_SETTINGS.get("voice_volume") == "100")
check("it has a tip", bool(APP.SETTING_TIPS.get("voice_volume")))
check("anything odd is full", VO.clean_volume("loud") == 100 and VO.clean_volume(None) == 100)
check("held between 0 and 100", VO.clean_volume("250") == 100 and VO.clean_volume(-5) == 0
      and VO.clean_volume("50") == 50)

tone = CFX.wav_bytes([0.8, -0.8, 0.4] * 100, 22050)
half = VO.quieter(tone, 50)
samples, rate = CFX.read_wav(io.BytesIO(half))
check("a recording at half is half as loud", abs(max(samples) - 0.4) < 0.01 and rate == 22050,
      (max(samples), rate))
check("at full it is left exactly alone", VO.quieter(tone, 100) is tone)
check("what cannot be read is left alone", VO.quieter(b"not a wave", 50) == b"not a wave")


class Pipe:
    def __init__(self):
        self.lines = []

    def write(self, data):
        self.lines.append(data.decode("utf-8").rstrip("\n"))

    def flush(self):
        pass

    def close(self):
        pass


class Proc:
    def __init__(self):
        self.stdin = Pipe()
        self.stderr = None

    def poll(self):
        return None

    def kill(self):
        pass

    def wait(self, timeout=None):
        return 0


def said(volume, send):
    proc = Proc()
    speaker = VO.Speaker(spawn=lambda: proc)
    speaker.set_volume(volume)
    send(speaker)
    end = time.time() + 5
    while speaker.sent < 1 and time.time() < end:
        time.sleep(0.01)
    speaker.close()
    return proc.stdin.lines


wav = os.path.join(TMP, "line.wav")
with open(wav, "wb") as handle:
    handle.write(tone)

got = said(100, lambda s: s._send("W " + wav))
check("at full a recording goes as it always did", got[-1] == "W " + wav and not any(
    line.startswith("V ") for line in got), got)
got = said(50, lambda s: s._send("W " + wav))
check("turned down it goes as its quieter sound", got[-1].startswith("B "), [g[:20] for g in got])
if got[-1].startswith("B "):
    samples, _rate = CFX.read_wav(io.BytesIO(base64.b64decode(got[-1][2:])))
    check("and that sound is half", abs(max(samples) - 0.4) < 0.01, max(samples))
got = said(30, lambda s: s.say_text("Platinum"))
check("the Windows voice is told first", got[-2:] == ["V 30", "S Platinum"], got)
check("and its script listens", "'V'" in VO.SPEECH_SCRIPT)
import audiodev  # noqa: E402
check("as does the one that plays on a chosen device", "'V'" in audiodev.DEVICE_SPEECH_SCRIPT)


class Speaker:
    def __init__(self):
        self.volume = None

    def set_volume(self, value):
        self.volume = VO.clean_volume(value)

    def set_device(self, device):
        pass


class Window:
    def __init__(self):
        self.settings = {"voice_volume": "50"}

    point_audio = APP.EDSMT.point_audio


spoke = Speaker()
Window().point_audio(spoke)
check("the window hands the chosen volume to the speaker", spoke.volume == 50, spoke.volume)

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
