"""1.204: the boxes in a headset.

In a headset the game is not on the monitor, so the boxes over the monitor
are not seen. A switch in Settings, Overlay puts the same boxes in front of
the seat wherever the game is running through SteamVR. Each box is painted
again from what is drawn on it - nothing is taken from the screen - and
nothing is ever sent to the game.

No headset is needed here: the headset is an object the check hands in.

    python tests/test_1204_vrscope.py
"""
import math
import os
import re
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-vrscope-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

import canvaspicture as CP    # noqa: E402
import vrscope as VS          # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


def near(a, b, slack=1e-6):
    return abs(a - b) <= slack


def pixels(picture):
    data = picture.tobytes()
    return [tuple(data[at:at + 4]) for at in range(0, len(data), 4)]


def read(*parts):
    with open(os.path.join(REPO, *parts), encoding="utf-8") as handle:
        return handle.read()


# ---------------------------------------------------------------------------
print("\n-- the dials stay inside their limits --")
check("off until switched on", VS.DEFAULTS["vr_scope"] is False)
check("every limit has a standard value inside it",
      all(low <= VS.DEFAULTS[name] <= high for name, (low, high) in VS.LIMITS.items()))
check("a value too big is brought in", VS.number({"vr_distance_m": 99}, "vr_distance_m") == 5.0)
check("a value too small is brought in", VS.number({"vr_opacity": 0}, "vr_opacity") == 0.1)
check("words where a number goes give the standard value",
      VS.number({"vr_width_m": "wide"}, "vr_width_m") == 1.6)
check("not-a-number gives the standard value",
      VS.number({"vr_tilt_deg": float("nan")}, "vr_tilt_deg") == 0.0)
check("nothing saved gives the standard value", VS.number(None, "vr_refresh_hz") == 4.0)
check("an unknown way of following is the cockpit", VS.follow({"vr_follow": "sideways"}) == "cockpit")
check("head is head", VS.follow({"vr_follow": "Head"}) == "head")
check("a broken saved place is no place",
      VS.clean_anchor({"yaw": "x"}) is None and VS.clean_anchor(None) is None
      and VS.clean_anchor({"yaw": 0, "x": 0, "y": float("inf"), "z": 0}) is None)

# ---------------------------------------------------------------------------
print("\n-- where a box on the monitor lands in the cockpit --")
SCREEN = (1920, 1080)
plain = {"vr_width_m": 1.6, "vr_distance_m": 1.2}
place, width_m = VS.box_place((0, 0, 1920, 1080), SCREEN, plain)
check("the whole monitor is the whole screen wide", near(width_m, 1.6), width_m)
check("and sits straight ahead at the distance set",
      near(place[0][3], 0) and near(place[1][3], 0) and near(place[2][3], -1.2), place)
check("facing the seat, upright",
      all(near(place[r][c], 1.0 if r == c else 0.0) for r in range(3) for c in range(3)), place)
place, width_m = VS.box_place((1920 - 480, 0, 480, 270), SCREEN, plain)
check("a box a quarter of the monitor wide is a quarter of the screen", near(width_m, 0.4), width_m)
check("top right on the monitor is up and to the right",
      near(place[0][3], 0.6) and near(place[1][3], 0.3375) and near(place[2][3], -1.2), place)
place, _ = VS.box_place((0, 1080 - 270, 480, 270), SCREEN, plain)
check("bottom left is down and to the left", near(place[0][3], -0.6) and near(place[1][3], -0.3375), place)
place, _ = VS.box_place((0, 0, 1920, 1080), SCREEN, dict(plain, vr_height_m=-0.25))
check("the height dial lowers the lot", near(place[1][3], -0.25), place)
place, _ = VS.box_place((720, 0, 480, 270), SCREEN, dict(plain, vr_tilt_deg=30))
check("tilted, the top of the screen comes towards the seat", place[2][3] > -1.2 and place[1][3] > 0, place)
check("and a tilted box is still a square-cornered turn",
      near(sum(place[r][1] ** 2 for r in range(3)), 1.0)
      and near(sum(place[r][0] * place[r][1] for r in range(3)), 0.0), place)
turned = dict(plain, vr_anchor={"yaw": 90.0, "x": 0.5, "y": 0.1, "z": -0.2})
place, _ = VS.box_place((0, 0, 1920, 1080), SCREEN, turned)
check("placed while looking left, the screen hangs to the left of where the head was",
      near(place[0][3], 0.5 - 1.2) and near(place[1][3], 0.1) and near(place[2][3], -0.2), place)
check("and faces back at the seat", near(place[0][2], 1.0) and near(place[2][0], -1.0), place)
place, _ = VS.box_place((0, 0, 1920, 1080), SCREEN, dict(turned, vr_follow="head"))
check("following the head, the saved place is not used",
      near(place[0][3], 0) and near(place[2][3], -1.2), place)
check("a small box is never given no width", VS.box_place((0, 0, 0, 0), SCREEN, plain)[1] >= 0.02)
check("a monitor of no size does not divide by nought",
      VS.box_place((0, 0, 10, 10), (0, 0), plain)[1] > 0)

print("\n-- reading the headset for Place in front of me --")
ahead = ((1, 0, 0, 0.1), (0, 1, 0, 0.05), (0, 0, 1, -0.3))
got = VS.anchor_from_pose(ahead)
check("looking straight ahead is no turn", got and near(got["yaw"], 0.0), got)
check("and keeps where the head is", got and (got["x"], got["y"], got["z"]) == (0.1, 0.05, -0.3), got)
left = tuple(tuple(row) + (0.0,) for row in VS._turn_y(90))
got = VS.anchor_from_pose(left)
check("looking left is a quarter turn left", got and near(got["yaw"], 90.0, 0.01), got)
check("the place made from it is in front of that look",
      near(VS.box_place((0, 0, 1920, 1080), SCREEN, dict(plain, vr_anchor=got))[0][0][3], -1.2, 0.001))
up = ((1, 0, 0, 0), (0, 0, 1, 0), (0, -1, 0, 0))
check("looking straight up gives no place", VS.anchor_from_pose(up) is None)
check("something that is not a pose gives no place",
      VS.anchor_from_pose(None) is None and VS.anchor_from_pose("pose") is None)

print("\n-- how big a picture is made --")
check("a small box is painted at the sharpness asked", VS.picture_scale(300, 200, {"vr_sharpness": 2}) == 2.0)
check("a big one is held to the longest side allowed",
      near(VS.picture_scale(800, 600, {"vr_sharpness": 3}) * 800, VS.MAX_SIDE))
check("the longest side allowed is modest", VS.MAX_SIDE <= 1024)


# ---------------------------------------------------------------------------
class FakeCanvas:
    """Answers the four questions paint() asks, as the toolkit does."""

    def __init__(self, items):
        self.items = items

    def find_all(self):
        return tuple(range(1, len(self.items) + 1))

    def type(self, item):
        return self.items[item - 1][0]

    def coords(self, item):
        got = self.items[item - 1][1]
        if got == "boom":
            raise RuntimeError("gone")
        return list(got)

    def itemconfigure(self, item):
        return {name: (name, "", "", "", value) for name, value in self.items[item - 1][2].items()}


print("\n-- a canvas painted again as a picture --")
ok, why = CP.ready()
check("pictures can be made here", ok, why)
CLEAR = "#010203"
canvas = FakeCanvas([
    ("rectangle", (0, 0, 100, 60), {"fill": CLEAR, "outline": ""}),
    ("rectangle", (10, 10, 40, 30), {"fill": "#ff0000", "outline": ""}),
    ("rectangle", (50, 10, 90, 30), {"fill": "#00ff00", "outline": "", "stipple": "gray25"}),
    ("rectangle", (10, 40, 40, 55), {"fill": "#0000ff", "outline": "", "state": "hidden"}),
    ("line", (0, 58, 100, 58), {"fill": "#ffffff", "width": 2}),
    ("nonsense", (1, 2), {}),
    ("oval", "boom", {}),
    ("oval", (60, 36, 80, 56), {"fill": "", "outline": "#ffff00", "width": 1}),
    ("polygon", (2, 2, 8, 2, 5, 8), {"fill": "#ff00ff"}),
    ("arc", (40, 34, 58, 52), {"outline": "#00ffff", "style": "arc", "start": 0, "extent": 180}),
])
picture = CP.paint(canvas, 100, 60, clear=CLEAR, point_px=1.333)
check("the picture is the size of the box", picture.size == (100, 60) and picture.mode == "RGBA", picture.size)
check("a filled shape is painted solid", picture.getpixel((25, 20)) == (255, 0, 0, 255), picture.getpixel((25, 20)))
check("the nothing-here colour comes out see-through", picture.getpixel((45, 5))[3] == 0, picture.getpixel((45, 5)))
mesh = picture.getpixel((70, 20))
check("a meshed fill comes out part see-through", mesh[:3] == (0, 255, 0) and 40 < mesh[3] < 90, mesh)
check("a hidden shape is left out", picture.getpixel((25, 47))[3] == 0, picture.getpixel((25, 47)))
check("a line is painted", picture.getpixel((50, 58))[:3] == (255, 255, 255), picture.getpixel((50, 58)))
check("an outline with no fill leaves its middle clear",
      picture.getpixel((70, 46))[3] == 0 and picture.getpixel((60, 46))[:3] == (255, 255, 0),
      (picture.getpixel((70, 46)), picture.getpixel((60, 46))))
check("a polygon is filled", picture.getpixel((5, 4)) == (255, 0, 255, 255), picture.getpixel((5, 4)))
check("an arc is painted along its top", picture.getpixel((49, 34))[:3] == (0, 255, 255), picture.getpixel((49, 34)))
check("a shape that cannot be read does not stop the rest", picture.getpixel((60, 46))[3] == 255)
double = CP.paint(canvas, 100, 60, scale=2.0, clear=CLEAR, point_px=1.333)
check("twice the sharpness is twice the size", double.size == (200, 120), double.size)
check("with everything in the same place", double.getpixel((50, 40)) == (255, 0, 0, 255), double.getpixel((50, 40)))


class NoCanvas:
    def find_all(self):
        raise RuntimeError("the window has gone")


check("a canvas that has gone gives an empty picture, not a fault",
      CP.paint(NoCanvas(), 20, 10).getbbox() is None)

words = FakeCanvas([("text", (4, 4), {"text": "RIG 2 DOWN", "fill": "#ffb000",
                                      "font": "Consolas 12 bold", "anchor": "nw"})])
picture = CP.paint(words, 160, 30, clear=CLEAR, point_px=1.333)
box = picture.getbbox()
check("words are painted, in their colour", box is not None and box[0] >= 3 and box[1] >= 3
      and any(pixel[:3] == (255, 176, 0) for pixel in pixels(picture) if pixel[3] == 255), box)
centred = FakeCanvas([("text", (80, 15), {"text": "A\nB", "fill": "#ffffff", "font": "Consolas 9"})])
box = CP.paint(centred, 160, 30, point_px=1.333).getbbox()
check("words with no anchor are centred on their point",
      box is not None and abs((box[0] + box[2]) / 2 - 80) <= 3 and abs((box[1] + box[3]) / 2 - 15) <= 4, box)
check("a long line is broken at the width given",
      CP.wrap("one two three", 7, len) == "one two\nthree" and CP.wrap("one", 0, len) == "one")
check("a font written the toolkit's way is understood",
      CP.parse_font("Consolas 9 bold") == ("Consolas", 9, True)
      and CP.parse_font("{Segoe UI} 10") == ("Segoe UI", 10, False)
      and CP.parse_font("TkDefaultFont") == ("TkDefaultFont", 0, False), CP.parse_font("Consolas 9 bold"))
check("a fixed-width face falls back to the app's own fixed-width one",
      CP.face_files("Consolas", True)[-1] == "ShareTechMono-Regular.ttf"
      and CP.face_files("Segoe UI")[-1] == "Rajdhani-Medium.ttf")
check("the app carries the faces it falls back to",
      all(os.path.isfile(os.path.join(REPO, "fonts", name)) for name in CP.SPARE_FIXED + CP.SPARE))
check("a dashed line is drawn in stretches",
      len(CP.dash_runs([(0, 0), (10, 0)], [2, 2])) == 3 and len(CP.dash_runs([(0, 0), (10, 0)], [])) == 1)
check("a colour by name or by sixteen-bit number is understood",
      CP.colour("#ffff00000000") == (255, 0, 0, 255) and CP.colour("white") == (255, 255, 255, 255)
      and CP.colour("") is None and CP.colour("no such colour") is None)

from PIL import Image    # noqa: E402

film = FakeCanvas([("image", (10, 5), {"image": "pyimage7", "anchor": "nw"})])
frame = Image.new("RGBA", (20, 10), (10, 200, 30, 128))
picture = CP.paint(film, 60, 30, images={"pyimage7": frame})
check("a picture on the canvas is carried across, with its own see-through",
      picture.getpixel((15, 8)) == (10, 200, 30, 128) and picture.getpixel((40, 20))[3] == 0,
      picture.getpixel((15, 8)))
check("a picture nobody handed over is left out", CP.paint(film, 60, 30).getbbox() is None)


# ---------------------------------------------------------------------------
class FakeHeadset(VS.Headset):
    def __init__(self, answer=VS.READY):
        self.answer = answer
        self.opens = 0
        self.up = False
        self.shown = []
        self.hidden = []
        self.closes = 0
        self.refuse = False
        self.pose = ((1, 0, 0, 0.0), (0, 1, 0, 0.0), (0, 0, 1, 0.0))

    def open(self):
        self.opens += 1
        self.up = self.answer == VS.READY
        return self.answer

    def alive(self):
        return self.up

    def show(self, key, title, rgba, width, height, place, width_m, alpha, on_head):
        if self.refuse:
            return False
        self.shown.append({"key": key, "title": title, "rgba": rgba, "size": (width, height),
                           "place": place, "width_m": width_m, "alpha": alpha, "on_head": on_head})
        return True

    def hide(self, key):
        self.hidden.append(key)

    def head_pose(self):
        return self.pose

    def close(self):
        self.closes += 1
        self.up = False


class Clock:
    def __init__(self):
        self.now = 100.0

    def __call__(self):
        return self.now


def a_box(key="scope", colour="#ff0000", rect=(1400, 40, 200, 100)):
    canvas = FakeCanvas([("rectangle", (0, 0, 200, 100), {"fill": colour, "outline": ""})])
    return VS.Box(key, canvas, rect, SCREEN, title="EDSMT " + key)


print("\n-- switched off, nothing is touched --")
settings = {"vr_scope": False}
headset, clock = FakeHeadset(), Clock()
scope = VS.Scope(settings, headset=headset, clock=clock, clear=CLEAR)
check("the tick says off", scope.tick([a_box()]) == VS.OFF)
check("the headset is never asked", headset.opens == 0 and not headset.shown)
check("and the words say off", scope.status() == VS.WORDS[VS.OFF])

real = VS.SteamVRHeadset(loader=lambda: (_ for _ in ()).throw(AssertionError("loaded")))
quiet = VS.Scope({"vr_scope": False}, headset=real, clock=clock)
quiet.tick([a_box()])
check("the library is not even loaded while the switch is off", real._vr is None)
check("the standard headset is SteamVR's", isinstance(VS.Scope({}).headset, VS.SteamVRHeadset))

print("\n-- switched on --")
settings["vr_scope"] = True
check("the first tick joins and shows", scope.tick([a_box()]) == VS.READY and headset.opens == 1, scope.state)
first = headset.shown[-1] if headset.shown else {}
check("the box goes up with its picture", first.get("key") == "scope" and first.get("rgba"), first.get("key"))
check("painted at the sharpness set", first.get("size") == (400, 200)
      and len(first.get("rgba") or b"") == 400 * 200 * 4, first.get("size"))
check("four bytes a pixel, red first", (first.get("rgba") or b"")[:4] == bytes((255, 0, 0, 255)))
check("at its share of the screen's width", near(first.get("width_m", 0), 200 / 1920 * 1.6), first.get("width_m"))
check("fixed in the cockpit as standard", first.get("on_head") is False)
check("at the opacity set", near(first.get("alpha", 0), 0.9), first.get("alpha"))
check("the words say it is showing", scope.status() == VS.WORDS[VS.READY])

count = len(headset.shown)
clock.now += 0.05
scope.tick([a_box()])
check("a tick sooner than the rate set does nothing", len(headset.shown) == count)
clock.now += 1.0
scope.tick([a_box()])
check("a box that looks the same is not handed over again", len(headset.shown) == count, len(headset.shown) - count)
clock.now += 1.0
scope.tick([a_box(colour="#00ff00")])
check("a box that has changed is", len(headset.shown) == count + 1
      and headset.shown[-1]["rgba"][:4] == bytes((0, 255, 0, 255)))
clock.now += 1.0
scope.tick([a_box(colour="#00ff00", rect=(100, 40, 200, 100))])
moved = headset.shown[-1]
check("a box that has moved is moved without a new picture",
      len(headset.shown) == count + 2 and moved["rgba"] is None and moved["place"][0][3] < 0, moved["place"])
settings["vr_opacity"] = 0.5
clock.now += 0.01
scope.tick([a_box(colour="#00ff00", rect=(100, 40, 200, 100))])
check("a dial moved in Settings takes hold at once", near(headset.shown[-1]["alpha"], 0.5), headset.shown[-1]["alpha"])
settings["vr_follow"] = "head"
clock.now += 1.0
scope.tick([a_box(colour="#00ff00", rect=(100, 40, 200, 100))])
check("following the head is passed on", headset.shown[-1]["on_head"] is True)
settings["vr_follow"] = "cockpit"

clock.now += 1.0
scope.tick([a_box(colour="#00ff00"), a_box("compass")])
check("a second box goes up beside the first", headset.shown[-1]["key"] == "compass")
clock.now += 1.0
scope.tick([a_box("compass")])
check("a box that has gone is taken down", headset.hidden == ["scope"], headset.hidden)
dim = a_box("holo")
dim.alpha = 0.5
clock.now += 1.0
scope.tick([a_box("compass"), dim])
check("a box that is fading is as faint in the headset", near(headset.shown[-1]["alpha"], 0.25), headset.shown[-1]["alpha"])
tiny = a_box("speck", rect=(0, 0, 1, 1))
clock.now += 1.0
scope.tick([a_box("compass"), tiny])
check("a box with no size is not sent", all(shown["key"] != "speck" for shown in headset.shown))


class BadCanvas:
    def find_all(self):
        return (1,)


def bad_painter(*args, **kwargs):
    raise RuntimeError("no picture")


broken = VS.Scope({"vr_scope": True}, headset=FakeHeadset(), clock=Clock(), painter=bad_painter)
check("a box that cannot be painted does not stop the tick", broken.tick([a_box()]) == VS.READY)

print("\n-- Place in front of me --")
headset.pose = left
got = scope.place_in_front()
check("the look is kept in the settings", got is not None and near(settings["vr_anchor"]["yaw"], 90.0, 0.01), got)
clock.now += 1.0
scope.tick([a_box("compass", rect=(0, 0, 1920, 1080))])
check("and the boxes move to it", near(headset.shown[-1]["place"][0][3], -1.2, 0.001), headset.shown[-1]["place"])
headset.pose = None
check("a headset that cannot say where it is changes nothing",
      scope.place_in_front() is None and near(settings["vr_anchor"]["yaw"], 90.0, 0.01))

print("\n-- SteamVR coming and going --")
headset.up = False
clock.now += 1.0
check("SteamVR closing is noticed", scope.tick([a_box("compass")]) == VS.NOT_RUNNING)
check("and said", "SteamVR" in scope.status() and "Waiting" in scope.status(), scope.status())
opens = headset.opens
clock.now += 1.0
scope.tick([a_box("compass")])
check("it is not asked again straight away", headset.opens == opens)
clock.now += VS.RETRY_S
count = len(headset.shown)
check("it is asked again after a wait, and the boxes come back",
      scope.tick([a_box("compass")]) == VS.READY and headset.opens == opens + 1
      and len(headset.shown) == count + 1 and headset.shown[-1]["rgba"])
headset.refuse = True
clock.now += 1.0
closes = headset.closes
check("a box SteamVR turns away drops the link, to start again later",
      scope.tick([a_box("compass", colour="#123456")]) == VS.FAILED and headset.closes == closes + 1)
headset.refuse = False
clock.now += VS.RETRY_S + 0.1
check("and it does start again", scope.tick([a_box("compass")]) == VS.READY)
settings["vr_scope"] = False
closes = headset.closes
check("switching off lets go of the headset", scope.tick([a_box("compass")]) == VS.OFF and headset.closes == closes + 1)
check("how often the app ticks follows the rate", VS.Scope({"vr_refresh_hz": 4}).interval_ms() == 250)

for answer in (VS.NO_LIBRARY, VS.NO_RUNTIME, VS.NOT_RUNNING, VS.NO_HEADSET):
    waiting = VS.Scope({"vr_scope": True}, headset=FakeHeadset(answer), clock=Clock())
    waiting.tick([a_box()])
    check("%s is said in a sentence" % answer,
          waiting.state == answer and waiting.status() == VS.WORDS[answer] and len(waiting.status()) > 20)
check("every state has its sentence", all(state in VS.WORDS for state in (
    VS.OFF, VS.NO_PICTURES, VS.NO_LIBRARY, VS.NO_RUNTIME, VS.NOT_RUNNING, VS.NO_HEADSET, VS.READY, VS.FAILED)))


# ---------------------------------------------------------------------------
class FakeTable:
    def __init__(self):
        self.m = [[0.0] * 4 for _ in range(3)]


class FakeEvent:
    eventType = 0


class FakeOverlay:
    def __init__(self, log):
        self.log = log
        self.next = 10
        self.known = {}

    def createOverlay(self, key, title):
        if key in self.known:
            raise RuntimeError("VROverlayError_KeyInUse")
        self.next += 1
        self.known[key] = self.next
        self.log.append(("create", key, title))
        return self.next

    def findOverlay(self, key):
        self.log.append(("find", key))
        return self.known[key]

    def __getattr__(self, name):
        def call(*args):
            self.log.append((name,) + args)
        return call


class FakeSystem:
    def __init__(self, events):
        self.events = events

    def pollNextEvent(self, event):
        if not self.events:
            return False
        event.eventType = self.events.pop(0)
        return True

    def getDeviceToAbsoluteTrackingPose(self, origin, ahead, count):
        pose = type("Pose", (), {})()
        pose.bPoseIsValid = True
        pose.mDeviceToAbsoluteTracking = FakeTable()
        pose.mDeviceToAbsoluteTracking.m = [[1, 0, 0, 0.2], [0, 1, 0, 0.1], [0, 0, 1, -0.4]]
        return [pose]


class FakeLibrary:
    VRApplication_Scene = 1
    VRApplication_Overlay = 2
    VRApplication_Background = 3
    VREvent_Quit = 700
    TrackingUniverseSeated = 0
    TrackingUniverseStanding = 1
    k_unTrackedDeviceIndex_Hmd = 0
    HmdMatrix34_t = FakeTable
    VREvent_t = FakeEvent

    def __init__(self, installed=True, fault=None):
        self.installed = installed
        self.fault = fault
        self.log = []
        self.inits = []
        self.shutdowns = 0
        self.events = []
        self.overlay = FakeOverlay(self.log)

    def isRuntimeInstalled(self):
        return self.installed

    def init(self, kind):
        self.inits.append(kind)
        if self.fault:
            raise self.fault
        return FakeSystem(self.events)

    def VROverlay(self):
        return self.overlay

    def shutdown(self):
        self.shutdowns += 1


print("\n-- talking to SteamVR --")


def no_library():
    raise ImportError("No module named 'openvr'")


check("an install without the library says so", VS.SteamVRHeadset(loader=no_library).open() == VS.NO_LIBRARY)
library = FakeLibrary(installed=False)
check("a computer without SteamVR says so, and SteamVR is not asked to start",
      VS.SteamVRHeadset(loader=lambda: library).open() == VS.NO_RUNTIME and library.inits == [])
InitError_Init_NoServerForBackgroundApp = type("InitError_Init_NoServerForBackgroundApp", (Exception,), {})
library = FakeLibrary(fault=InitError_Init_NoServerForBackgroundApp())
check("SteamVR not running is waiting, not a fault",
      VS.SteamVRHeadset(loader=lambda: library).open() == VS.NOT_RUNNING)
InitError_Init_HmdNotFound = type("InitError_Init_HmdNotFound", (Exception,), {})
library = FakeLibrary(fault=InitError_Init_HmdNotFound())
check("SteamVR with no headset says that",
      VS.SteamVRHeadset(loader=lambda: library).open() == VS.NO_HEADSET)

library = FakeLibrary()
steam = VS.SteamVRHeadset(loader=lambda: library)
check("with SteamVR up it joins", steam.open() == VS.READY)
check("as a background program only: the kind that never starts SteamVR and is never the game",
      library.inits == [FakeLibrary.VRApplication_Background], library.inits)
check("opening twice joins once", steam.open() == VS.READY and len(library.inits) == 1)
place = ((1, 0, 0, 0.5), (0, 1, 0, 0.25), (0, 0, 1, -1.2))
rgba = bytes((1, 2, 3, 255)) * (4 * 2)
check("a box is taken", steam.show("scope", "EDSMT SCOPE", rgba, 4, 2, place, 0.4, 0.9, False) is True)
calls = {entry[0]: entry for entry in library.log}
check("under a name of our own", calls.get("create", ("", ""))[1] == "radioraxxla.edsmt.scope", calls.get("create"))
raw = calls.get("setOverlayRaw")
check("the picture goes over as plain bytes with its width, height and four bytes a pixel",
      raw is not None and bytes(raw[2]) == rgba and raw[3:] == (4, 2, 4), raw and raw[3:])
check("with its width in metres and its opacity",
      calls.get("setOverlayWidthInMeters", (0, 0, 0))[2] == 0.4 and calls.get("setOverlayAlpha", (0, 0, 0))[2] == 0.9)
fixed = calls.get("setOverlayTransformAbsolute")
check("fixed in the cockpit is measured from the seat",
      fixed is not None and fixed[2] == FakeLibrary.TrackingUniverseSeated
      and fixed[3].m[0][3] == 0.5 and fixed[3].m[2][3] == -1.2, fixed)
check("and shown", "showOverlay" in calls)
del library.log[:]
steam.show("scope", "EDSMT SCOPE", None, 0, 0, place, 0.4, 0.9, True)
names = [entry[0] for entry in library.log]
check("moved without a picture, no picture is sent and no second box is made",
      "setOverlayRaw" not in names and "create" not in names, names)
check("following the head is measured from the headset",
      "setOverlayTransformTrackedDeviceRelative" in names and "setOverlayTransformAbsolute" not in names, names)
check("where the head is can be read", steam.head_pose() == ((1, 0, 0, 0.2), (0, 1, 0, 0.1), (0, 0, 1, -0.4)))
steam.hide("scope")
check("a box can be taken down", library.log[-1][0] == "hideOverlay")
check("still up while SteamVR says nothing", steam.alive() is True)
library.events.extend([101, FakeLibrary.VREvent_Quit])
check("SteamVR saying it is closing is heard", steam.alive() is False)
check("our boxes are taken away and the link is let go",
      any(entry[0] == "destroyOverlay" for entry in library.log) and library.shutdowns == 1)
check("after that nothing more is sent",
      steam.show("scope", "x", rgba, 4, 2, place, 0.4, 0.9, False) is False and steam.head_pose() is None)
steam.close()
check("closing twice is harmless", library.shutdowns == 1)

library = FakeLibrary()
library.overlay.known["radioraxxla.edsmt.scope"] = 77
steam = VS.SteamVRHeadset(loader=lambda: library)
steam.open()
check("a box left behind by an EDSMT that did not close tidily is taken up again",
      steam.show("scope", "x", rgba, 4, 2, place, 0.4, 0.9, False) is True
      and ("find", "radioraxxla.edsmt.scope") in library.log)


class Awkward(FakeOverlay):
    def setOverlayRaw(self, *args):
        raise RuntimeError("VROverlayError_RequestFailed")


library = FakeLibrary()
library.overlay = Awkward(library.log)
steam = VS.SteamVRHeadset(loader=lambda: library)
steam.open()
check("a picture SteamVR will not take is a plain no, never a fault",
      steam.show("scope", "x", rgba, 4, 2, place, 0.4, 0.9, False) is False)

plainset = VS.Headset()
check("no headset at all is safe to use",
      plainset.open() == VS.NO_LIBRARY and plainset.alive() is False and plainset.head_pose() is None
      and plainset.show("a", "b", None, 0, 0, place, 1, 1, False) is False
      and plainset.hide("a") is None and plainset.close() is None)

print("\n-- the real library, where it is installed --")
try:
    import openvr
except Exception as exc:        # not installed, or its file will not load here
    openvr = None
    print("  (openvr is not on this machine: %s)" % type(exc).__name__)
if openvr is not None:
    source = read("vrscope.py")
    used = set(re.findall(r"\bvr\.([A-Za-z_0-9]+)", source))
    missing = sorted(name for name in used if not hasattr(openvr, name))
    check("every name EDSMT asks the library for is in it", not missing and len(used) >= 8, missing or used)
    calls = set(re.findall(r"overlay\.([a-zA-Z]+)\(", source)) | {"findOverlay", "createOverlay"}
    missing = sorted(name for name in calls if not hasattr(openvr.IVROverlay, name))
    check("every box call is one the library has", not missing and len(calls) >= 8, missing or calls)
    check("and the two headset questions",
          hasattr(openvr.IVRSystem, "pollNextEvent") and hasattr(openvr.IVRSystem, "getDeviceToAbsoluteTrackingPose"))
    check("background still means background", openvr.VRApplication_Background == 3
          and openvr.VRApplication_Scene == 1)
    table = openvr.HmdMatrix34_t()
    table.m[2][3] = -1.2
    check("a place is three rows of four", near(table.m[2][3], -1.2, 1e-5) and len(table.m) == 3 and len(table.m[0]) == 4)
    live = VS.SteamVRHeadset()
    got = live.open()
    check("on a machine with no headset it says why and nothing breaks",
          got in (VS.NO_RUNTIME, VS.NOT_RUNNING, VS.NO_HEADSET, VS.READY), got)
    live.close()

# ---------------------------------------------------------------------------
print("\n-- what it never does --")
for name in ("vrscope.py", "canvaspicture.py"):
    source = read(name)
    code = "\n".join(line.split("#")[0] for line in source.splitlines())
    for word in ("SendInput", "keybd_event", "mouse_event", "PostMessage", "SendMessage",
                 "pyautogui", "pynput", "pydirectinput", "SetCursorPos"):
        check("%s has no %s: nothing is sent to the game" % (name, word), word not in code)
    for word in ("ImageGrab", "BitBlt", "PrintWindow", "GetDC", "mss", "screenshot", "postscript"):
        check("%s has no %s: nothing is read off the screen" % (name, word),
              re.search(r"\b%s\b" % word, code) is None)
    check("%s does not import the app" % name, re.search(r"^\s*(import|from)\s+edsmt\b", source, re.M) is None)
    check("%s has no bare except" % name, re.search(r"except\s*:", source) is None)
    check("%s names the encoding wherever it opens text" % name,
          all("encoding" in line or "rb" in line for line in code.splitlines() if re.search(r"(?<![.\w])open\(", line) and "def " not in line))
source = read("vrscope.py")
check("the library is loaded inside a function, never as the module loads",
      re.search(r"^(import|from)\s+openvr", source, re.M) is None and "import openvr" in source)
check("nothing in it starts SteamVR", "VRApplication_Scene" not in source and "VRApplication_Overlay" not in source
      and "subprocess" not in source and "startfile" not in source)
check("the seat's zero is never reset for the game",
      "resetSeatedZeroPose" not in source and "ResetSeatedZeroPose" not in source
      and "setWorkingSeated" not in source)

# ---------------------------------------------------------------------------
print("\n-- the app --")
import edsmt as APP    # noqa: E402
import overlay as OV   # noqa: E402

for key, value in VS.DEFAULTS.items():
    if key == "vr_anchor":
        continue
    check("%s has its standard value and a tip" % key,
          APP.DEFAULT_SETTINGS.get(key) == value and len(APP.SETTING_TIPS.get(key, "")) > 20,
          APP.DEFAULT_SETTINGS.get(key))
check("the headset is off on a new install", APP.DEFAULT_SETTINGS["vr_scope"] is False)
app_source = read("edsmt.py")
for key in VS.DEFAULTS:
    if key != "vr_anchor":
        check("Settings has a control for %s" % key,
              re.search(r'self\._(switch|entry|choice)\(body, "%s"' % key, app_source) is not None)
check("Settings has the section, the two buttons and the status line",
      '"In a headset"' in app_source and '"Place in front of me"' in app_source
      and '"Check now"' in app_source and "self.vr_status" in app_source)
check("the app ticks the headset from the fast tick", re.search(
    r"def fast_tick\(self\):.*?self\.vr_tick\(\)", app_source, re.S) is not None)
check("and lets go of it on the way out", "self.vrscope.close()" in app_source)
check("what is typed in Settings is brought inside the limits on Save",
      "for key in VS.LIMITS" in app_source and "VS.number(data, key)" in app_source)
check("the changelog says so", "**The boxes in your headset.**" in read("CHANGELOG.md"))
needs = read("requirements.txt")
check("the library is asked for with a lower and an upper bound",
      re.search(r"^openvr>=[\d.]+,<\d+\s*$", needs, re.M) is not None)
for spec in ("EDSMT.spec", "EDSMT-onefile.spec"):
    text = read("build", spec)
    check("%s carries the two modules and the library's own file" % spec,
          '"vrscope"' in text and '"canvaspicture"' in text
          and 'collect_dynamic_libs("openvr")' in text and "binaries=binaries_vr" in text)
check("the notices name the library and its licence",
      re.search(r"(?m)^openvr \d", read("THIRD-PARTY-NOTICES.txt")) is not None
      and "Christopher Bruns" in read("THIRD-PARTY-NOTICES.txt"))


class StubWindow:
    pass


class StubPanel:
    def __init__(self, live=True, size=(300, 200)):
        self.window = StubWindow()
        self.canvas = object()
        self.live = live
        self._size = size

    def alive(self):
        return self.live

    def size(self):
        return self._size


class StubOverlay:
    headset_boxes = OV.Overlay.headset_boxes
    stepping_aside = OV.Overlay.stepping_aside
    app, locked = None, True

    def __init__(self):
        self.panels = {"scope": StubPanel(), "compass": StubPanel(live=False)}
        self.holo_panel = None
        self._holo_state = None
        self._holo_photo = None
        self._flash_win = self._flash_canvas = self._flash_job = None
        self.settings = {"overlay_opacity": 0.8}

    def panel_geometry(self, key, win):
        return 300, 200, 1500, 60

    def screen(self, win):
        return (1920, 1080)


stub = StubOverlay()
boxes = stub.headset_boxes()
check("the overlay lists the boxes that are up, with where each sits",
      len(boxes) == 1 and boxes[0][0] == "scope" and boxes[0][3] == (1500, 60, 300, 200)
      and boxes[0][4] == (1920, 1080) and boxes[0][5] == 1.0, boxes)
check("a box whose window has gone is left out", all(box[0] != "compass" for box in boxes))
stub._flash_win, stub._flash_canvas, stub._flash_job = StubWindow(), object(), "after#1"
boxes = stub.headset_boxes()
flash = [box for box in boxes if box[0] == "flash"]
check("a notice that is up is listed, centred near the top",
      len(flash) == 1 and flash[0][3] == ((1920 - 560) // 2, int(1080 * 0.16), 560, 74), flash)
stub._flash_job = None
check("and is gone when it goes", all(box[0] != "flash" for box in stub.headset_boxes()))
stub._alarm_win, stub._alarm_canvas, stub._alarm_up = StubWindow(), object(), True
alarm = [box for box in stub.headset_boxes() if box[0] == "alarm"]
check("a warning that is up is listed, in the middle",
      len(alarm) == 1 and alarm[0][3] == ((1920 - 560) // 2, (1080 - 430) // 2, 560, 430), alarm)
stub._alarm_up = False
stub.holo_panel, stub._holo_state = StubPanel(size=(220, 260)), ("up", "film", 0.4)
stub._holo_photo = {"photo": "pyimage3", "picture": "the frame"}
holo = [box for box in stub.headset_boxes() if box[0] == OV.HOLOGRAM]
check("the hologram is listed with its picture and how far it has faded in",
      len(holo) == 1 and near(holo[0][5], 0.5) and holo[0][6] == {"pyimage3": "the frame"}, holo)
stub._holo_state = ("down",)
check("and not while it is down", all(box[0] != OV.HOLOGRAM for box in stub.headset_boxes()))

print("\n-- a real box, painted from a real canvas --")
try:
    import tkinter as tk
    root = tk.Tk()
except Exception as exc:        # no display here
    root = None
    print("  (no display: %s)" % type(exc).__name__)
if root is not None:
    root.withdraw()
    canvas = tk.Canvas(root, width=200, height=100, bg=CLEAR, highlightthickness=0)
    canvas.create_rectangle(10, 10, 60, 40, fill="#ff0000", outline="")
    canvas.create_rectangle(70, 10, 120, 40, fill="#00ff00", outline="", stipple="gray50")
    canvas.create_oval(130, 10, 170, 50, outline="#ffff00", width=2)
    canvas.create_line(0, 90, 200, 90, fill="#33ccff", width=3, dash=(4, 2))
    canvas.create_polygon(180, 60, 195, 60, 187, 80, fill="#ff00ff")
    canvas.create_arc(130, 55, 170, 95, start=0, extent=180, style="arc", outline="#ffffff")
    canvas.create_text(12, 60, text="RIG 2 DOWN", fill="#ffb000", font=("Consolas", 12, "bold"), anchor="nw")
    gone = canvas.create_rectangle(10, 80, 30, 88, fill="#0000ff", outline="")
    canvas.itemconfigure(gone, state="hidden")
    picture = CP.paint(canvas, 200, 100, scale=2.0, clear=CLEAR)
    check("the real canvas paints at twice the size", picture.size == (400, 200))
    check("its solid fill is solid", picture.getpixel((70, 50)) == (255, 0, 0, 255), picture.getpixel((70, 50)))
    check("its mesh is part see-through", picture.getpixel((190, 50))[:3] == (0, 255, 0)
          and 100 < picture.getpixel((190, 50))[3] < 160, picture.getpixel((190, 50)))
    check("its background is see-through", picture.getpixel((4, 4))[3] == 0)
    check("its polygon has no outline it was not given", picture.getpixel((374, 130)) == (255, 0, 255, 255),
          picture.getpixel((374, 130)))
    check("its hidden shape is left out", picture.getpixel((40, 168))[3] == 0, picture.getpixel((40, 168)))
    amber = sum(1 for pixel in pixels(picture.crop((20, 116, 260, 160))) if pixel[:3] == (255, 176, 0))
    check("its words are painted where they are", amber > 150, amber)
    dashed = [picture.getpixel((x, 180))[3] for x in range(0, 400)]
    check("its dashed line has gaps", 0 in dashed and 255 in dashed)
    live = VS.Scope({"vr_scope": True}, headset=FakeHeadset(), clock=Clock(), clear=CLEAR)
    live.tick([VS.Box("scope", canvas, (100, 100, 200, 100), SCREEN)])
    sent = live.headset.shown[-1] if live.headset.shown else {}
    check("and goes to the headset whole", sent.get("size") == (400, 200)
          and len(sent.get("rgba") or b"") == 400 * 200 * 4, sent.get("size"))
    root.destroy()

print()
print("FAILURES:", len(fails))
for f in fails:
    print("  -", f)
raise SystemExit(1 if fails else 0)
