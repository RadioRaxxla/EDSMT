"""1.204: a count of what the voice says and how often, kept between runs and
shown in Settings > Audio.

    python tests/test_1204_spokencount.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-spoken-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

import spokencount as SPC   # noqa: E402
import edsmt as APP         # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


path = os.path.join(TMP, "c.json")
c = SPC.SpokenCount(path)
check("empty at first", c.total() == 0 and SPC.summary(c) == "No alerts counted yet.")
for _ in range(3):
    c.note("a")
c.note("b")
c.note("")
check("counts by line", c.lines["a"]["count"] == 3 and c.lines["b"]["count"] == 1 and c.total() == 4, c.lines)
check("most said first", c.top(2)[0][0] == "a")
check("saves", c.save() and os.path.exists(path))
again = SPC.SpokenCount(path)
check("kept between runs", again.lines["a"]["count"] == 3, again.lines)
again.note("a")
check("and goes on counting", again.lines["a"]["count"] == 4)
with open(path, "w", encoding="utf-8") as h:
    h.write("not json")
check("a damaged file starts again", SPC.SpokenCount(path).total() == 0)
big = SPC.SpokenCount("")
for i in range(SPC.KEEP_LINES + 20):
    big.note("l%d" % i)
big.note("l0")
check("never grows without limit", len(big.lines) <= SPC.KEEP_LINES, len(big.lines))
check("saving with no path is harmless", big.save() is False)
text = SPC.summary(c, lambda i: "words for " + i)
check("summary names the most said", "words for a x3" in text and "4 alerts" in text, text)

print("\n-- in the app --")
with open(os.path.join(REPO, "edsmt.py"), encoding="utf-8") as h:
    src = h.read()
check("speak counts what was said", 'attr(self, "spoken_count").note(line_id)' in src)
check("the count is saved on close", 'attr(self, "spoken_count").save()' in src)
check("Audio shows it", "SPC.summary(" in src)


class Voice:
    def __init__(self, ok):
        self.ok = ok

    def set_rate(self, r): pass
    def set_device(self, d): pass
    def say_line(self, *a, **k): return self.ok


class App:
    speak = APP.EDSMT.speak
    def voice_trouble(self): return ""
    def voice_packs(self, s): pass
    def point_audio(self, s=None): pass
    def voice_detail_now(self): return "short"


for ok, force, want in ((True, False, 1), (False, False, 0), (True, True, 0)):
    app = App()
    app.settings, app._voice_unasked = {"voice_mode": True}, False
    app.voice = Voice(ok)
    app.spoken_count = SPC.SpokenCount("")
    app.speak("x", force=force)
    check("speak(ok=%s, force=%s) counts %d" % (ok, force, want),
          app.spoken_count.total() == want, app.spoken_count.lines)

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
