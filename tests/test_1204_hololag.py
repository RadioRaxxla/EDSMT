"""1.204: the hologram's sound lag is a setting.

How long after the player's mark the sound is heard differs from one PC to
the next, so the figure the face waits by is a dial in Settings > Hologram:
60 ms as before unless changed, kept inside sensible bounds, and followed
by the overlay box and by the page for a stream alike.

    python tests/test_1204_hololag.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-hololag-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

import hologram as HG     # noqa: E402
import streamout as SO    # noqa: E402
import edsmt as APP       # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


print("\n-- the figure --")
clean = getattr(HG, "clean_latency", lambda value: None)
check("60 ms is still the usual figure", HG.LATENCY_MS == 60)
check("a number is kept", clean(120) == 120 and clean("85") == 85 and clean("40 ms") == 40, clean("40 ms"))
check("nought is allowed", clean(0) == 0 and clean("0") == 0)
check("it has bounds", getattr(HG, "LATENCY_MIN_MS", 1) <= 0 < 60 < getattr(HG, "LATENCY_MAX_MS", 0) <= 1000)
check("too big is held at the top", clean(99999) == getattr(HG, "LATENCY_MAX_MS", None))
check("too small is held at the bottom", clean(-99999) == getattr(HG, "LATENCY_MIN_MS", None))
check("nothing, or not a number, is the usual figure",
      clean("") == 60 and clean(None) == 60 and clean("soon") == 60, (clean(""), clean(None)))

print("\n-- the timeline waits by it --")


def since_at(lag, now=10.5):
    """How long ago the sound was first heard, 0.5 s after the player's
    mark, with the lag set to `lag` (None: left alone)."""
    line_of = HG.Timeline()
    if lag is not None:
        line_of.latency_ms = lag
    line_of.sent(line_of.line("celestia"), 9.9)
    line_of.started(10.0)
    return line_of.playing(now)["since"]


check("left alone: 60 ms after the mark", abs(since_at(None) - 0.44) < 1e-6, since_at(None))
check("set to 200: 200 ms after the mark", abs(since_at(200) - 0.30) < 1e-6, since_at(200))
check("set to nought: at the mark", abs(since_at(0) - 0.50) < 1e-6, since_at(0))
check("nonsense set: the usual figure", abs(since_at("x") - 0.44) < 1e-6, since_at("x"))
check("beyond the top: held there",
      abs(since_at(99999) - (0.5 - getattr(HG, "LATENCY_MAX_MS", 0) / 1000.0)) < 1e-6, since_at(99999))

print("\n-- the page for a stream follows the same figure --")


def page_start(lag):
    line_of = HG.Timeline()
    line_of.latency_ms = lag
    line_of.sent(line_of.line("celestia"), 9.9)
    line_of.started(10.0)
    return SO.hologram_state(line_of.playing(10.5), set(), 1000.5)["start"]


check("the page's start moves by the difference in the lag",
      page_start(200) - page_start(60) == 140, (page_start(60), page_start(200)))

print("\n-- the setting --")
check("it is a setting, 60 as standard", APP.DEFAULT_SETTINGS.get("hologram_lag_ms") == 60,
      APP.DEFAULT_SETTINGS.get("hologram_lag_ms"))
tip = APP.SETTING_TIPS.get("hologram_lag_ms", "")
check("it has a tip that says which way to turn it", "raise" in tip and "lower" in tip and "60" in tip, tip)
with open(os.path.join(REPO, "edsmt.py"), encoding="utf-8") as handle:
    source = handle.read()
at = source.find('self._entry(body, "hologram_lag_ms",')
check("its box is on the Hologram tab, after the other hologram settings",
      source.find('self._switch(body, "hologram_tint",') < at < source.find('body = self.pages["Audio"]'), at)
check("what is typed is held inside the bounds as it is saved",
      'data["hologram_lag_ms"] = HOLO.clean_latency(data.get("hologram_lag_ms"))' in source)


class Holo:
    latency_ms = 60

    def busy(self, now):
        return False


class App:
    hologram_tick = APP.EDSMT.hologram_tick

    def __init__(self, settings):
        self.settings, self.holo = settings, Holo()
        self._holo_look = 1e12

    def hologram_load(self):
        return False


for typed, want in ((150, 150), ("20", 20), (None, 60), (9999, getattr(HG, "LATENCY_MAX_MS", None))):
    app = App({"hologram_lag_ms": typed})
    app.hologram_tick(1.0)
    check("the app hands %r to the timeline as %r" % (typed, want), app.holo.latency_ms == want,
          app.holo.latency_ms)
app = App({})
app.hologram_tick(1.0)
check("no setting yet: the usual figure", app.holo.latency_ms == 60, app.holo.latency_ms)

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
