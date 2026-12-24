"""1.204: the ground the wing has swept is kept on this PC, and is there the
next time, linked or not.

    python tests/test_1204_wingground.py
"""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "stubs"))
import _ctkstub  # noqa: E402,F401
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-wingground-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

import coverage as CV      # noqa: E402
import edsmt as A          # noqa: E402
import rigplan as RP       # noqa: E402
import wingground as WG    # noqa: E402

fails = []
R, HOME, HERE_IS = 2_000_000.0, (10.0, 20.0), ("Ega", "Ega 1")


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


def spot(east, north):
    return RP.from_local(HOME, east, north, R)


def book(name):
    return CV.CoverageBook(os.path.join(TMP, name))


print("== the kept ground, on its own ==")
kept = WG.WingGround(book("alone"))
lane = [spot(0.0, 400.0 * k) for k in range(30)]
check("a wingmate's sweep is kept", kept.hear(*HERE_IS, R, lane, 2000.0))
ground = kept.ground(*HERE_IS, R)
check("every place 400 m apart is", len(ground.places) == 30, len(ground.places))
check("the same ground again adds nothing", not kept.hear(*HERE_IS, R, lane, 2000.0))
check("nor does ground a few metres over", not kept.hear(
    *HERE_IS, R, [spot(8.0, 400.0 * k + 8.0) for k in range(5)], 2000.0) or len(ground.places) < 34)
few = ground.shown(2000.0)
check("fewer places show it all", 0 < len(few) <= 30, len(few))
check("rubbish from the link is passed over", not kept.hear(
    *HERE_IS, R, [None, [], ["x", 1], [500, 1], [float("nan"), 2]], "x"))
area = {"lat": HOME[0], "lon": HOME[1], "m": 5000.0}
check("a survey area is kept", kept.hear(*HERE_IS, R, [], 2000.0, area) and ground.areas == [area])
kept.hear(*HERE_IS, R, [], 2000.0, dict(area, m=6000.0))
check("its border moved is the same area put right", [a["m"] for a in ground.areas] == [6000.0], ground.areas)
kept.hear(*HERE_IS, R, [], 2000.0, {"lat": 11.0, "lon": 20.0})
check("a centre with no border is kept as that", [a["m"] for a in ground.areas] == [6000.0, None])
check("saved", kept.save(force=True))
raw = open(kept.path_for(*HERE_IS), encoding="utf-8").read()
check("the file is beside your own swept ground", os.path.dirname(kept.path_for(*HERE_IS)) == kept.book.folder)
check("and holds places and areas, nobody's name",
      set(json.loads(raw)) == {"version", "system", "body", "saved", "places", "areas"})
again = WG.WingGround(book("alone")).ground(*HERE_IS, R)
check("read back the same", again.places == ground.places and again.areas == ground.areas)
check("your own maps on the body are not disturbed", book("alone").maps_on(*HERE_IS) == [])

for name, words in (("damaged", "{nonsense"), ("newer", json.dumps({"version": 99, "places": []}))):
    other = WG.WingGround(book(name))
    os.makedirs(other.book.folder)
    path = other.path_for(*HERE_IS)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(words)
    other.hear(*HERE_IS, R, lane, 2000.0)
    other.save(force=True)
    check("a %s file is never written over" % name, open(path, encoding="utf-8").read() == words)

big = WG.BodyGround(R)
for k in range(WG.PLACES_MAX + 50):
    big.add(*spot(400.0 * (k % 70), 400.0 * (k // 70)), 2000.0)
check("never more than the most for a body", len(big.places) <= WG.PLACES_MAX, len(big.places))
check("the newest are the ones kept", big.places[-1][:2] == spot(
    400.0 * ((WG.PLACES_MAX + 49) % 70), 400.0 * ((WG.PLACES_MAX + 49) // 70)))


class State:
    has_position, radius_m, heading, in_srv, in_rhino = True, R, 0.0, True, True
    lat, lon = HOME


def app_on(folder):
    """A commander with nothing on the wing link, whose files are in folder."""
    app = A.EDSMT.__new__(A.EDSMT)
    app.settings = dict(A.DEFAULT_SETTINGS)
    app.here = lambda: HERE_IS
    app.game, app.said = State(), []
    app.say = lambda text, colour=None: app.said.append(text)
    app.trouble = lambda stage, exc: app.said.append("TROUBLE %s %s" % (stage, exc))
    app.watcher = type("W", (), {"cmdr": "Jameson", "wing": []})()
    app.community = None
    app.survey_book = book(folder)
    app.cmap = None
    return app


print("== in the app ==")
mate = {"name": "Bee", "system": "Ega", "body": "Ega 1", "lat": HOME[0], "lon": HOME[1],
        "age_s": 1.0, "rigs": [], "scan_m": 500.0, "sweep": [list(spot(0.0, 400.0 * k)) for k in range(4)]}
app = app_on("app")
check("nothing kept, nothing linked: no wing on the map", app.wing_marks() is None and app.wing_sweep_here() == [])
app.settings.update(wing_link=True, wing_code="ABC234")
app.take_wing(True, json.dumps({"members": [mate, dict(mate, body="Ega 2", sweep=[[1.0, 1.0]])]}))
check("nothing went wrong", not any("TROUBLE" in s for s in app.said), app.said)
app.wing_leave()
app.settings["wing_link"] = False
check("the link ended", not app.wing_active())
marks = app.wing_marks()
check("their ground is still on the map, with no wingmate", marks and marks["mates"] == [] and
      [g["scan_m"] for g in marks["kept"]["ground"]] == [500.0], marks)

later = app_on("app")
marks = later.wing_marks()
check("and there after a restart", marks and abs(marks["kept"]["ground"][0]["sweep"][-1][1] - 1200.0) < 2.0, marks)
check("only this body's", len(later.wing_sweep_here()) <= 4)
cmap = CV.CoverageMap("Ega", "Ega 1", R, scan_m=500.0)
cmap.add_fix(*HOME)
cmap.set_centre(*HOME)
cmap.set_border(*spot(1500.0, 0.0))
later.cmap = cmap
cover = later.survey_cover(cmap)
check("it counts in the swept figure", cover["percent"] > cmap.coverage()["percent"], cover)
check("said as the wing's", "with your wing" in later.survey_summary(), later.survey_summary())
later.here = lambda: ("Ega", "Ega 9")
later.cmap = None
check("another body has none of it", later.wing_marks() is None)

app = app_on("areas")
app.settings.update(wing_link=True, wing_code="ABC234")
app.take_wing(True, json.dumps({"members": [dict(mate, area={"lat": HOME[0], "lon": HOME[1], "m": 4000})]}))
marks = app.wing_marks()
check("the survey area they set, while linked, is drawn once - as theirs",
      marks["mates"][0]["area"] and marks["kept"]["areas"] == [], marks)
app.wing_leave()
app.settings["wing_link"] = False
got = app.wing_marks()["kept"]["areas"]
check("and is kept when the link ends", len(got) == 1 and got[0]["border_m"] == 4000.0, got)

print()
print("FAILURES:", len(fails))
for f in fails:
    print("  -", f)
sys.exit(1 if fails else 0)
