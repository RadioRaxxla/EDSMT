"""1.204: the shapes of a small drawing (rhinoanim.py) and what starts it.

    python tests/test_1204_rhinoanim.py
"""
import os
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-rhino-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP
os.environ["EDSMT_BACKUP_DIR"] = TMP
os.environ["EDSMT_DOCUMENTS_DIR"] = TMP

import customtkinter as ctk  # noqa: E402

import rhinoanim as RHA      # noqa: E402
import edsmt as APP          # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


# -- the clicks ------------------------------------------------------------
taps = RHA.Taps()
check("five quick clicks, on the fifth", [taps.tap(t * 0.3) for t in range(5)] == [False] * 4 + [True])
check("and the count starts again", taps.tap(1.6) is False)
slow = RHA.Taps()
check("slow clicks never do it", not any(slow.tap(t * 1.0) for t in range(30)))

# -- the frames ------------------------------------------------------------
for width in (320, 600, 1400):
    steps = [n * 0.04 for n in range(int(RHA.DURATION / 0.04) + 1)]
    xs = [RHA.state(t, width)["x"] for t in steps]
    check("%d: only ever forwards" % width, all(b >= a for a, b in zip(xs, xs[1:])))
    check("%d: no jumps" % width, max(b - a for a, b in zip(xs, xs[1:])) < width * 0.05,
          max(b - a for a, b in zip(xs, xs[1:])))
    check("%d: on from the left, off at the right" % width,
          xs[0] < -RHA.HALF and xs[-1] > width + RHA.HALF, (xs[0], xs[-1]))
    counts = [len(RHA.state(t, width)["rigs"]) for t in steps]
    check("%d: two rigs, one at a time" % width, sorted(set(counts)) == [0, 1, 2]
          and counts == sorted(counts))
middle = RHA.frame(3.0, 600)
tyres = [s for s in middle if s[0] == "oval" and s[2] in ("tyre", "far")]
check("six wheels", len(tyres) == 6, len(tyres))
check("the same moment is the same drawing", RHA.frame(3.0, 600) == middle)
check("nothing before it or after it", RHA.frame(-1, 600) == [] and RHA.frame(RHA.DURATION, 600) == [])
tall = [p for n in range(0, 100) for s in RHA.frame(n / 10.0, 600) for p in s[1][1::2]]
check("it stays on the strip", min(tall) >= 0 and max(tall) <= RHA.HEIGHT, (min(tall), max(tall)))
check("it is short", RHA.DURATION <= 12)

# -- in the window ---------------------------------------------------------
root = ctk.CTk()
root.geometry("640x300+0+0")
page = ctk.CTkFrame(root)
page.pack(fill="both", expand=True)
row = ctk.CTkFrame(page)
row.pack(fill="x")


class About:
    _version_clicked = APP.SettingsWindow._version_clicked
    _rhino_gone = APP.SettingsWindow._rhino_gone
    pages = {"About": page}
    _version_row, _version_taps, _rhino = row, RHA.Taps(), None


def pump(until, limit_s):
    end = time.monotonic() + limit_s
    while time.monotonic() < end and not until():
        root.update()
        time.sleep(0.01)
    return until()


errors = []
root.report_callback_exception = lambda *a: errors.append(a)
about = About()
for _ in range(4):
    about._version_clicked()
check("four clicks do nothing", about._rhino is None)
about._version_clicked()
strip = about._rhino
check("the fifth starts it", isinstance(strip, APP.RhinoStrip))
check("it is drawn", pump(lambda: len(strip.find_all()) > 20, 10))
for _ in range(6):
    about._version_clicked()
check("clicked again meanwhile, still the one", about._rhino is strip)
strip._begun -= RHA.DURATION
check("over, it takes itself away", pump(lambda: about._rhino is None, 10) and not strip.winfo_exists())
again = APP.RhinoStrip(page)
again.pack()
root.update()
again.destroy()
pump(lambda: False, 0.3)
check("closed half way, no timer is left behind", again._timer is None and not errors, errors)
root.destroy()

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
