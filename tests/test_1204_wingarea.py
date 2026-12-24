"""1.204: the survey's centre and border go to the wing with the swept ground.

    python3.12 tests/test_1204_wingarea.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
os.environ["LOCALAPPDATA"] = os.environ["HOME"] = tempfile.mkdtemp(prefix="edsmt-wingarea-")
import wingmates as WM   # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


print("== what is sent ==")
check("nothing with no centre", WM.area_for_beat(None, None) is None and WM.area_for_beat(None, 900) is None)
check("a centre alone", WM.area_for_beat((12.12345678, -45.5), None) == {"lat": 12.123457, "lon": -45.5},
      WM.area_for_beat((12.12345678, -45.5), None))
check("a centre and its border", WM.area_for_beat((1.0, 2.0), 1234.56) == {"lat": 1.0, "lon": 2.0, "m": 1234.6})
check("a border past the server's most is left out, not refused",
      WM.area_for_beat((1.0, 2.0), 5e6) == {"lat": 1.0, "lon": 2.0})
check("nonsense is not sent", WM.area_for_beat(("a", 2), 10) is None and WM.area_for_beat((95, 0), 10) is None
      and WM.area_for_beat((float("nan"), 0), 10) is None)

print("== what is read back ==")
sent = {"area": WM.area_for_beat((1.0, 2.0), 1500.0)}
check("as it was sent", WM.area_of(sent) == {"lat": 1.0, "lon": 2.0, "m": 1500.0}, WM.area_of(sent))
check("a centre alone has no border", WM.area_of({"area": {"lat": 1, "lon": 2}})["m"] is None)
for bad in (None, {}, {"area": None}, {"area": []}, {"area": {"lat": 1}}, {"area": {"lat": "x", "lon": 1}},
            {"area": {"lat": 91, "lon": 1}}):
    check("not drawn: %r" % (bad,), WM.area_of(bad) is None)
check("a bad border leaves the centre", WM.area_of({"area": {"lat": 1, "lon": 2, "m": "big"}})["m"] is None
      and WM.area_of({"area": {"lat": 1, "lon": 2, "m": float("nan")}})["m"] is None)

print("== the beat the app builds ==")
try:
    import edsmt as A    # noqa: E402
    import coverage as CV
except ImportError as missing:
    print("  SKIP  %s" % missing)
else:
    class App:
        store = rig_plan = None

        def __init__(self, cmap):
            self._survey_map = lambda: cmap

    def beat_of(cmap, body="Ega 1"):
        beat = {}
        A.EDSMT._wing_survey_beat(App(cmap), beat, None, "Ega", body)
        return beat

    cmap = CV.CoverageMap("Ega", "Ega 1", 1800000.0)
    check("no area before a centre is set", "area" not in beat_of(cmap))
    cmap.set_centre(12.5, -45.5)
    check("the centre once it is", beat_of(cmap).get("area") == {"lat": 12.5, "lon": -45.5}, beat_of(cmap))
    cmap.border_m = 2500.0
    check("and the border", beat_of(cmap)["area"].get("m") == 2500.0, beat_of(cmap))
    check("not on another body", "area" not in beat_of(cmap, "Ega 2"))

if __name__ == "__main__":
    print("\nFAILURES:", len(fails))
    sys.exit(1 if fails else 0)
