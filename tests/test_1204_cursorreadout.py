"""1.204: the map's readout under the pointer (distance, bearing, lat/lon).

    python tests/test_1204_cursorreadout.py
"""
import os
import sys
import tempfile
import types

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-cursor-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP
os.environ["EDSMT_BACKUP_DIR"] = os.path.join(TMP, "backup")
os.environ["EDSMT_DOCUMENTS_DIR"] = os.path.join(TMP, "documents")

import planview as PV        # noqa: E402
import survey as SV          # noqa: E402
import edsmt as APP          # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from waitlib import settled   # noqa: E402


fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


check("on top of you", PV.cursor_readout(0, 0) == "here", PV.cursor_readout(0, 0))
text = PV.cursor_readout(300, 300)
check("metres and a point of the compass", text == "424 m  NE 045 deg", text)
check("kilometres from 1000 m", PV.cursor_readout(0, 2500) == "2.50 km  N 000 deg", PV.cursor_readout(0, 2500))
check("junk gives nothing", PV.cursor_readout("x", None) == "")
full = PV.cursor_readout(0, 1000, (10.0, 20.0), 1000000.0)
check("lat and lon when the position is known", "lat 10.0573" in full and "lon 20.0000" in full, full)
check("no radius, no lat and lon", "lat" not in PV.cursor_readout(0, 1000, (10.0, 20.0), 0))
back = SV.surface_range_m(10.0, 20.0, 10.0573, 20.0, 1000000.0)
check("the point is the right distance away", abs(back - 1000.0) < 5.0, back)
check("default exists", APP.DEFAULT_SETTINGS.get("map_cursor_readout") is True)
check("tip exists", "map_cursor_readout" in APP.SETTING_TIPS)

class Fake:
    def __init__(self):
        self.last_viewport = PV.Viewport(400, 400, 500.0)
        self.cursor_on = True
        self.fix = ((10.0, 20.0), 1000000.0)

fake = Fake()
got = APP.PlanView.cursor_text(fake, 200, 100)
check("the view's own transform is used", got.startswith("%d m  N 000 deg" % int(round(fake.last_viewport.to_metres(200, 100)[1]))), got)
fake.cursor_on = False
check("off gives nothing", APP.PlanView.cursor_text(fake, 200, 100) == "")

# 1.204: what the distance is measured from is said.
check("from you", PV.cursor_readout(300, 300, origin="you") == "424 m  NE 045 deg from you",
      PV.cursor_readout(300, 300, origin="you"))
check("on the signal", PV.cursor_readout(0, 0, origin="the signal") == "on the signal")

# The picture in My sites, and the map itself, through the real app.
import json                      # noqa: E402
import urllib.request            # noqa: E402
import edonline as ON            # noqa: E402


def no_network(*args, **kwargs):
    raise OSError("no network in this test")


ON.get_json = ON.post_json = urllib.request.urlopen = no_network
APP.DATA_DIR = os.path.join(TMP, "data")
os.makedirs(APP.DATA_DIR, exist_ok=True)
APP.SETTINGS_FILE = os.path.join(APP.DATA_DIR, "settings.json")
with open(APP.SETTINGS_FILE, "w", encoding="utf-8") as handle:
    json.dump({"asked_to_share": True, "welcome_seen_version": APP.APP_VERSION,
               "tour_done": True, "journal_dir": TMP}, handle)
app = APP.EDSMT()
app.geometry("1500x950+0+0")
app.updates.check = lambda *args, **kwargs: None
R = 2_100_000.0
HOME = (12.5, -45.5)
app.store.set_location("Ega", "Ega 1", "1", lat=HOME[0], lon=HOME[1],
                       radius_m=R)
lat, lon = SV.destination(HOME[0], HOME[1], 40, 600, R)
app.store.add_deposit(system="Ega", body="Ega 1", location="1", commodity="Platinum",
                      rigs="4", amount="High", lat=lat, lon=lon)


def pump(times=4):
    settled(app, times)


window = APP.SitesWindow(app)
pump()
window._paint_map({"system": "Ega", "body": "Ega 1", "signal": "1"})
pump()
scene = window._map_read[0] if window._map_read else None
check("the picture is painted", scene is not None and bool(scene["markers"]))
if scene:
    view, image = window.map_view, window._map_image
    mark = scene["markers"][0]
    left = (view.winfo_width() - image.width()) / 2.0
    top = (view.winfo_height() - image.height()) / 2.0
    at = (int(round(left + mark["x"] * image.width() / scene["size"][0])),
          int(round(top + mark["y"] * image.height() / scene["size"][1])))
    words = window.map_cursor_text(*at)
    metres = int(words.split()[0]) if words else -1
    bearing = int(words.split()[3]) if words else -1
    check("over a deposit: its distance and bearing from the signal",
          "from the signal" in words and "lat " in words
          and abs(metres - 600) <= 25 and abs(bearing - 40) <= 3, words)
    check("off the map's square it says nothing", window.map_cursor_text(0, 0) == "")
    window._map_pointed(types.SimpleNamespace(x=at[0], y=at[1]))
    pump()
    check("the words are shown on the picture", window.map_words.winfo_ismapped())
    app.settings["map_cursor_readout"] = False
    check("and not with the readout off", window.map_cursor_text(*at) == "")
    app.settings["map_cursor_readout"] = True
window.destroy()

# The main map with no live position: centred on the logged signal.
app.here = lambda: ("Ega", "Ega 1")
app.signal = lambda: "1"
app.game = None
app.redraw()
pump()
plan = app.plan
x, y = plan.last_viewport.to_canvas(*PV.to_offset(600, 40))
words = plan.cursor_text(x, y)
check("with no position the map measures from the signal, to the body's own size",
      "from the signal" in words and words.startswith("600 m")
      and ("lat %.4f" % lat) in words, words)
plan._cursor_over(types.SimpleNamespace(x=x, y=y))
plan.redraw()
check("the readout is still there after the map is drawn again",
      len(plan.find_withtag("cursor")) == 1)
plan._cursor_gone()
plan.redraw()
check("and gone once the pointer leaves", not plan.find_withtag("cursor"))
plan.measured_from = "you"
check("live, it says from you", "from you" in plan.cursor_text(x, y))

# No radius on record anywhere: the bearing holds, a distance or a position
# would be made up.
app.here = lambda: ("Ega", "Ega 2")
app.store.add_deposit(system="Ega", body="Ega 2", location="1", commodity="Platinum",
                      rigs="4", amount="High", lat=1.0, lon=2.0)
app.redraw()
pump()
x, y = plan.last_viewport.to_canvas(*PV.to_offset(plan.last_viewport.extent_m / 2.0, 40))
plan.measured_from = "the middle of the finds"
words = plan.cursor_text(x, y)
check("body size not known: bearing only, no distance, no latitude",
      words == "NE 040 deg from the middle of the finds", words)
app.destroy()

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
