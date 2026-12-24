"""The scope inside a headset (1.204).

In a headset the game is not on the monitor, so the overlay's boxes over the
monitor are not seen. This puts the same boxes in the cockpit: each one is
painted as a picture (canvaspicture) and handed to SteamVR, which draws it
at a fixed place in front of the seat, over whatever game is running.

It works wherever the game is running through SteamVR, whatever the headset
and however it is connected. Where the game is started some other way there
is nothing for a separate program to draw on, and `Scope.status()` says so in
a sentence rather than leaving anyone to guess.

Nothing here touches the game: no key is sent, nothing is read from it, and
SteamVR is never started by EDSMT - it is joined only if it is already up.

  placement maths   plain functions: where a box on the monitor lands on a
                    flat "screen" hung in front of the seat.
  Headset           what a headset can be asked to do. SteamVRHeadset is the
                    real one; a check hands in its own.
  Scope             the part the app ticks: which boxes are up, which have
                    changed, when to try the headset again.

Off as standard. The library that talks to SteamVR is loaded only when the
switch is on, and EDSMT runs as it always did without it.
"""

import hashlib
import math
import os
import time

import canvaspicture as CP

# Settings, with what each is when nothing is saved.
DEFAULTS = {
    "vr_scope": False,
    "vr_distance_m": 1.2,       # seat to the middle of the screen
    "vr_width_m": 1.6,          # how wide the whole screen is
    "vr_height_m": 0.0,         # its middle above (+) or below (-) eye level
    "vr_tilt_deg": 0.0,         # top towards you (+) or away (-)
    "vr_opacity": 0.9,
    "vr_follow": "cockpit",     # or "head"
    "vr_sharpness": 2.0,        # picture pixels for each pixel of the box
    "vr_refresh_hz": 4.0,
    "vr_anchor": None,          # where "Place in front of me" last put it
}
FOLLOW = ("cockpit", "head")
LIMITS = {
    "vr_distance_m": (0.3, 5.0),
    "vr_width_m": (0.3, 6.0),
    "vr_height_m": (-2.0, 2.0),
    "vr_tilt_deg": (-60.0, 60.0),
    "vr_opacity": (0.1, 1.0),
    "vr_sharpness": (1.0, 3.0),
    "vr_refresh_hz": (0.5, 15.0),
}
# The longest side of a picture handed over, in pixels: big ones are slow
# to hand over and no easier to read at arm's length.
MAX_SIDE = 1024
RETRY_S = 10.0

# What the headset side can be found to be.
OFF = "off"
NO_PICTURES = "no_pictures"
NO_LIBRARY = "no_library"
NO_RUNTIME = "no_runtime"
NOT_RUNNING = "not_running"
NO_HEADSET = "no_headset"
READY = "ready"
FAILED = "failed"

WORDS = {
    OFF: "Off.",
    NO_PICTURES: "Not available: the boxes cannot be made into pictures on this install.",
    NO_LIBRARY: "Not available: the SteamVR link is not part of this install.",
    NO_RUNTIME: "SteamVR is not installed on this computer.",
    NOT_RUNNING: ("Waiting for SteamVR. Start the game through SteamVR and the "
                  "boxes appear in the headset within a few seconds."),
    NO_HEADSET: "SteamVR is running but no headset is connected to it.",
    READY: "Showing in the headset.",
    FAILED: "SteamVR turned the boxes away. EDSMT will try again shortly.",
}


def number(settings, name):
    """A dial's value, inside its limits, whatever was typed."""
    low, high = LIMITS[name]
    try:
        value = float((settings or {}).get(name, DEFAULTS[name]))
    except (TypeError, ValueError):
        value = DEFAULTS[name]
    if value != value:              # not a number
        value = DEFAULTS[name]
    return max(low, min(high, value))


def follow(settings):
    value = str((settings or {}).get("vr_follow") or "").strip().lower()
    return value if value in FOLLOW else "cockpit"


def clean_anchor(value):
    """A saved "in front of me" as {"yaw", "x", "y", "z"}, or None."""
    if not isinstance(value, dict):
        return None
    try:
        got = {name: float(value[name]) for name in ("yaw", "x", "y", "z")}
    except (KeyError, TypeError, ValueError):
        return None
    if any(part != part or abs(part) > 1000 for part in got.values()):
        return None
    return got


# -- placement maths ---------------------------------------------------------
#
# SteamVR's axes: +x right, +y up, -z ahead. A place is a 3 x 4 table: three
# rows of (right, up, back, position).

def _turn_y(deg):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return ((c, 0.0, s), (0.0, 1.0, 0.0), (-s, 0.0, c))


def _turn_x(deg):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return ((1.0, 0.0, 0.0), (0.0, c, -s), (0.0, s, c))


def _times(a, b):
    return tuple(tuple(sum(a[r][k] * b[k][c] for k in range(3)) for c in range(3))
                 for r in range(3))


def _apply(m, v):
    return tuple(sum(m[r][k] * v[k] for k in range(3)) for r in range(3))


def anchor_from_pose(pose):
    """Where the head is and which way it faces along the ground, from a
    headset pose (3 x 4): what "Place in front of me" keeps. None when the
    pose is no use (looking straight up or down, or not a pose)."""
    try:
        ahead_x, ahead_z = -float(pose[0][2]), -float(pose[2][2])
        x, y, z = float(pose[0][3]), float(pose[1][3]), float(pose[2][3])
    except (TypeError, ValueError, IndexError):
        return None
    if math.hypot(ahead_x, ahead_z) < 0.2:
        return None
    yaw = math.degrees(math.atan2(-ahead_x, -ahead_z))
    return {"yaw": round(yaw, 2), "x": round(x, 3), "y": round(y, 3), "z": round(z, 3)}


def box_place(rect, screen, settings):
    """Where one box goes: (3 x 4 place, width in metres).

    `rect` is the box on the monitor as (x, y, width, height) and `screen`
    the monitor's (width, height), all in pixels. The monitor becomes a flat
    screen `vr_width_m` wide whose middle is `vr_distance_m` ahead, and the
    box keeps its place and share of it. In "cockpit" the screen hangs where
    "Place in front of me" last put it (straight ahead of the seat's zero
    until it has been pressed); in "head" the place is measured from the
    headset itself, so it stays in view."""
    screen_w = max(1.0, float(screen[0]))
    screen_h = max(1.0, float(screen[1]))
    x, y, wide, high = (float(part) for part in rect)
    width_m = number(settings, "vr_width_m")
    height_m = width_m * screen_h / screen_w
    across = ((x + wide / 2.0) / screen_w - 0.5) * width_m
    up = (0.5 - (y + high / 2.0) / screen_h) * height_m
    tilt = _turn_x(number(settings, "vr_tilt_deg"))
    middle = (0.0, number(settings, "vr_height_m"), -number(settings, "vr_distance_m"))
    anchor = None if follow(settings) == "head" else clean_anchor((settings or {}).get("vr_anchor"))
    turn = _turn_y(anchor["yaw"]) if anchor else _turn_y(0.0)
    facing = _times(turn, tilt)
    offset = _apply(facing, (across, up, 0.0))
    centre = _apply(turn, middle)
    origin = (anchor["x"], anchor["y"], anchor["z"]) if anchor else (0.0, 0.0, 0.0)
    place = tuple(
        (facing[row][0], facing[row][1], facing[row][2],
         origin[row] + centre[row] + offset[row])
        for row in range(3))
    return place, max(0.02, wide / screen_w * width_m)


def picture_scale(width, height, settings):
    """How much bigger than the box its picture is painted, kept under
    MAX_SIDE on its longest side."""
    wanted = number(settings, "vr_sharpness")
    longest = max(1.0, float(max(width, height)))
    return max(0.25, min(wanted, MAX_SIDE / longest))


# -- the headset -------------------------------------------------------------

class Headset:
    """What a headset can be asked to do. This one is no headset at all:
    it answers NO_LIBRARY and shows nothing. Every method is safe to call
    in any order and none raises."""

    def open(self):
        """Join the headset's software if it is up. One of the words above."""
        return NO_LIBRARY

    def alive(self):
        """False once the headset's software has gone away or asked us to."""
        return False

    def show(self, key, title, rgba, width, height, place, width_m, alpha, on_head):
        """Put a picture up as box `key` (new or the one already there).
        `rgba` is None to move the box without a new picture."""
        return False

    def hide(self, key):
        return None

    def head_pose(self):
        """The headset's pose from the seat's zero (3 x 4), or None."""
        return None

    def close(self):
        return None


class SteamVRHeadset(Headset):
    """SteamVR, through its own library for programs that add boxes to it.

    Joined as a background program: that is the kind SteamVR does not start
    for, does not count as the game, and lets come and go. The library is
    loaded here, the first time it is wanted, so an install without it or a
    computer without SteamVR pays nothing and is told nothing."""

    KEY = "radioraxxla.edsmt.%s"

    def __init__(self, loader=None):
        self._loader = loader
        self._vr = None
        self._system = None
        self._overlay = None
        self._handles = {}
        self._up = False

    def _library(self):
        if self._vr is None:
            if self._loader is not None:
                self._vr = self._loader()
            else:
                import openvr
                self._vr = openvr
        return self._vr

    def open(self):
        if self._up:
            return READY
        try:
            vr = self._library()
        except Exception:
            return NO_LIBRARY
        try:
            if not vr.isRuntimeInstalled():
                return NO_RUNTIME
        except Exception:
            return NO_RUNTIME
        try:
            self._system = vr.init(vr.VRApplication_Background)
        except Exception as exc:
            text = type(exc).__name__ + " " + str(exc)
            if "HmdNotFound" in text or "NoHmd" in text:
                return NO_HEADSET
            return NOT_RUNNING
        try:
            self._overlay = vr.VROverlay()
        except Exception:
            self.close()
            return FAILED
        self._handles = {}
        self._up = True
        return READY

    def alive(self):
        if not self._up:
            return False
        vr = self._vr
        try:
            event = vr.VREvent_t()
            for _ in range(64):
                if not self._system.pollNextEvent(event):
                    break
                if event.eventType == vr.VREvent_Quit:
                    self.close()
                    return False
        except Exception:
            self.close()
            return False
        return True

    def _handle(self, key, title):
        handle = self._handles.get(key)
        if handle is None:
            name = self.KEY % key
            try:
                handle = self._overlay.createOverlay(name, title)
            except Exception:
                # Left behind by an EDSMT that did not close tidily.
                handle = self._overlay.findOverlay(name)
            self._handles[key] = handle
        return handle

    def _table(self, place):
        table = self._vr.HmdMatrix34_t()
        for row in range(3):
            for col in range(4):
                table.m[row][col] = float(place[row][col])
        return table

    def show(self, key, title, rgba, width, height, place, width_m, alpha, on_head):
        if not self._up:
            return False
        vr, overlay = self._vr, self._overlay
        try:
            handle = self._handle(key, title)
            if rgba is not None:
                import ctypes
                buffer = (ctypes.c_ubyte * len(rgba)).from_buffer_copy(rgba)
                overlay.setOverlayRaw(handle, buffer, int(width), int(height), 4)
            overlay.setOverlayWidthInMeters(handle, float(width_m))
            overlay.setOverlayAlpha(handle, float(alpha))
            if on_head:
                overlay.setOverlayTransformTrackedDeviceRelative(
                    handle, vr.k_unTrackedDeviceIndex_Hmd, self._table(place))
            else:
                overlay.setOverlayTransformAbsolute(
                    handle, vr.TrackingUniverseSeated, self._table(place))
            overlay.showOverlay(handle)
        except Exception:
            return False
        return True

    def hide(self, key):
        handle = self._handles.get(key)
        if handle is None or not self._up:
            return
        try:
            self._overlay.hideOverlay(handle)
        except Exception:
            pass

    def head_pose(self):
        if not self._up:
            return None
        vr = self._vr
        try:
            poses = self._system.getDeviceToAbsoluteTrackingPose(
                vr.TrackingUniverseSeated, 0.0, None)
            pose = poses[vr.k_unTrackedDeviceIndex_Hmd]
            if not pose.bPoseIsValid:
                return None
            table = pose.mDeviceToAbsoluteTracking
            return tuple(tuple(float(table.m[row][col]) for col in range(4))
                         for row in range(3))
        except Exception:
            return None

    def close(self):
        was_up, self._up = self._up, False
        overlay, self._overlay = self._overlay, None
        handles, self._handles = self._handles, {}
        self._system = None
        if overlay is not None:
            for handle in handles.values():
                try:
                    overlay.destroyOverlay(handle)
                except Exception:
                    pass
        if was_up and self._vr is not None:
            try:
                self._vr.shutdown()
            except Exception:
                pass


# -- what the app ticks ------------------------------------------------------

class Box:
    """One box to show: its name, the canvas it is drawn on, where it sits
    on the monitor (pixels), and how solid it is beyond the opacity dial."""

    def __init__(self, key, canvas, rect, screen, title="", alpha=1.0, images=None):
        self.key = key
        self.canvas = canvas
        self.rect = tuple(rect)
        self.screen = tuple(screen)
        self.title = title or key
        self.alpha = alpha
        self.images = images


# A start that never came back (1.204). The headset's library runs inside
# EDSMT, so a fault in it would close EDSMT with the switch still on, and
# would again at every start. A small file is there only while the headset is
# being started; one found at the next start says the last one never returned.
MARKER = "headset-start.txt"
SWITCHED_OFF = "The headset view was switched off: it did not start cleanly last time. Switch it back on in Settings > Overlay."


class StartGuard:
    """The file that is there only while the headset is being started.
    Nothing here raises: a folder that cannot be written means no guard."""

    def __init__(self, path):
        self.path = path

    def begin(self):
        try:
            with open(self.path, "w", encoding="utf-8") as handle:
                handle.write("EDSMT is starting the headset view.\n")
        except OSError:
            pass

    def done(self):
        try:
            os.remove(self.path)
        except OSError:
            pass

    def left_over(self):
        try:
            return os.path.isfile(self.path)
        except OSError:
            return False


def after_bad_start(settings, guard):
    """At the start of a run: was the headset being started when the last run
    ended? Then its switch is turned off in `settings` and the line to show is
    returned; the caller saves and shows it. "" when there is nothing to say.
    The file is taken away either way, so this is said once."""
    if guard is None or not guard.left_over():
        return ""
    guard.done()
    if not isinstance(settings, dict) or not settings.get("vr_scope"):
        return ""
    settings["vr_scope"] = False
    return SWITCHED_OFF


class Scope:
    """The boxes in the headset. `tick(boxes)` is all the app calls."""

    def __init__(self, settings, headset=None, clock=None, painter=None, clear=None,
                 guard=None):
        self.settings = settings
        self.guard = guard
        self.headset = headset if headset is not None else SteamVRHeadset()
        self.clock = clock or time.monotonic
        self.painter = painter or CP.paint
        self.clear = clear
        self.state = OFF
        self._tried = None          # when the headset was last asked
        self._painted = None        # when the pictures were last made
        self._shown = {}            # key -> (picture mark, placing mark)

    # -- what to tell the commander -----------------------------------------

    def on(self):
        return bool((self.settings or {}).get("vr_scope"))

    def status(self):
        return WORDS.get(self.state if self.on() else OFF, WORDS[OFF])

    def interval_ms(self):
        """How long the app waits between ticks."""
        return int(round(1000.0 / number(self.settings, "vr_refresh_hz")))

    # -- lifecycle ----------------------------------------------------------

    def close(self):
        self._shown = {}
        self._tried = self._painted = None
        self.state = OFF
        try:
            self.headset.close()
        except Exception:
            pass

    def _join(self, now):
        if self.state == READY:
            if self.headset.alive():
                return True
            self._shown = {}
            self.state = NOT_RUNNING
            self._tried = now
            return False
        if self._tried is not None and now - self._tried < RETRY_S:
            return False
        self._tried = now
        ok, _why = CP.ready()
        if not ok:
            self.state = NO_PICTURES
            return False
        guard = self.guard
        if guard is not None:
            guard.begin()
        try:
            self.state = self.headset.open()
        except Exception:
            self.state = FAILED
        finally:
            if guard is not None:
                guard.done()
        return self.state == READY

    # -- each tick ----------------------------------------------------------

    def tick(self, boxes):
        """Bring the headset into line with the boxes that are up now.
        Returns the state. Never raises."""
        if not self.on():
            if self.state != OFF or self._shown:
                self.close()
            return OFF
        now = self.clock()
        if not self._join(now):
            return self.state
        settings = self.settings
        on_head = follow(settings) == "head"
        opacity = number(settings, "vr_opacity")
        repaint = (self._painted is None
                   or now - self._painted >= 1.0 / number(settings, "vr_refresh_hz") - 1e-6)
        seen = set()
        for box in boxes or ():
            try:
                place, width_m = box_place(box.rect, box.screen, settings)
                alpha = max(0.0, min(1.0, opacity * float(box.alpha)))
                placing = (place, round(width_m, 4), round(alpha, 3), on_head)
                old = self._shown.get(box.key)
                rgba, size, mark = None, (0, 0), old[0] if old else None
                if repaint or old is None:
                    wide, high = int(box.rect[2]), int(box.rect[3])
                    if wide < 2 or high < 2:
                        continue
                    picture = self.painter(
                        box.canvas, wide, high, scale=picture_scale(wide, high, settings),
                        clear=self.clear, images=box.images)
                    data = picture.tobytes()
                    new_mark = (picture.size, hashlib.blake2b(data, digest_size=12).digest())
                    if new_mark != mark:
                        rgba, size, mark = data, picture.size, new_mark
                seen.add(box.key)
                if rgba is None and old is not None and old[1] == placing:
                    continue
                if self.headset.show(box.key, box.title, rgba, size[0], size[1],
                                     place, width_m, alpha, on_head):
                    self._shown[box.key] = (mark, placing)
                else:
                    self._shown.pop(box.key, None)
                    self.state = FAILED
            except Exception:
                continue
        if repaint:
            self._painted = now
        for key in [key for key in self._shown if key not in seen]:
            self._shown.pop(key, None)
            try:
                self.headset.hide(key)
            except Exception:
                pass
        if self.state == FAILED:
            # Drop out and come back in: a new start is what puts it right.
            self.headset.close()
            self._shown = {}
            self._tried = now
            return FAILED
        return self.state

    def place_in_front(self):
        """Hang the screen in front of where the commander is looking now.
        The anchor kept, or None when the headset could not say."""
        if self.state != READY:
            return None
        try:
            anchor = anchor_from_pose(self.headset.head_pose())
        except Exception:
            anchor = None
        if anchor is not None:
            self.settings["vr_anchor"] = anchor
        return anchor
