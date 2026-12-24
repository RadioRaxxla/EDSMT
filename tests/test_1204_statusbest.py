"""1.204: Best to mine on the overlay's STATUS box, behind its own switch.

    python tests/test_1204_statusbest.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-statusbest-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

import statuslines as STL    # noqa: E402
import edsmt as APP          # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


items = [{"commodity": "Platinum", "price": 250000.0}, {"commodity": "Gold", "price": 90000}]
check("text is commodity and price", STL.best_text(items) == "Platinum 250,000 Cr", STL.best_text(items))
check("nothing known gives None", STL.best_text([]) is None and STL.best_text(None) is None)
check("unpriced items are skipped", STL.best_text([{"commodity": "X", "price": 0}] + items[1:]) == "Gold 90,000 Cr")
on = STL.build({}, False, None, False, None, "", 0, best="Platinum 250,000 Cr")
check("line is on by default", on.get("best") == "Platinum 250,000 Cr", on)
off = STL.build({"overlay_status_best": False}, False, None, False, None, "", 0, best="x")
check("switch turns it off", "best" not in off, off)
check("row label", ("Best to mine", "Platinum 250,000 Cr") in STL.rows(on), STL.rows(on))
check("compact says BEST", STL.compact(on)[0] == "BEST Platinum 250,000 Cr", STL.compact(on))
check("default exists", APP.DEFAULT_SETTINGS.get("overlay_status_best") is True)
check("tip exists", "overlay_status_best" in APP.SETTING_TIPS)

class Fake:
    settings = {"overlay_status_best": True}
    calls = 0
    def here(self):
        return "Sol", "Earth"
    def best_to_mine(self, system):
        Fake.calls += 1
        return items

f = Fake()
get = APP.EDSMT.best_status_text
check("first lookup", get(f, now=100.0) == "Platinum 250,000 Cr")
check("cached within a minute", get(f, now=130.0) == "Platinum 250,000 Cr" and Fake.calls == 1, Fake.calls)
get(f, now=200.0)
check("worked out again later", Fake.calls == 2, Fake.calls)
f.settings = {"overlay_status_best": False}
check("off gives None", get(f, now=300.0) is None)

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
