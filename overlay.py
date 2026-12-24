"""
The in-game overlay: a scope over the cockpit, in two shapes.

RADAR is the one to use. A round top-down scope centred on a mining location
signal, with the deposits on it as coloured pins sized by rig count, the
commander as an arrow that moves, range rings labelled in metres and the
Rhino's scanner range drawn around the vehicle. It is the picture you plan a
patch from without alt-tabbing.

STRIP is the original: a compass tape across the top of the screen showing
which way the recorded deposits are, which is the better shape when all you
want is "which way do I turn".

The idea is the same one the exobiology tools use - you should not have to
alt-tab to know which way to drive. A frameless, always-on-top, click-through
window sits over the game and draws one or the other.

One thing worth knowing up front, and the app says so rather than leaving
anyone to guess: no overlay of any kind can appear over a game running in
EXCLUSIVE FULLSCREEN. That is how DirectX works, not something a tool can
work around. Borderless or windowed and it appears; true fullscreen and it
never will.

The layout maths is kept as plain functions so it can be checked without a
display - the window itself cannot be, but where every mark lands can.
"""


import ctypes
import json
import math
import os
import time

import planview as PV
import rigplan as RP
import planring as PRG
import markerfilter as MF
import mapkey as MK
import warp as WP
import gametheme as GT
import streamer as ST
import statuslines as SL
import tickcache as TC
import hologram as HG
import centreline as CL
import refcard as RC

# The window is filled with this colour and Windows is told to treat it as
# transparent, which is how a rectangular window becomes a floating HUD.
CHROMA = "#010203"


class WindowPlatform:
    """What this desktop lets an overlay window do (1.10039).

    Windows: the chroma colour is keyed out with -transparentcolor, a
    locked box is made click-through with the window style, and there is
    nothing to say. Linux (X11): -transparentcolor raises, and Tk has no
    way to let a click fall through an X window, so each box is a dark
    panel at the opacity set and a locked box still takes a click that
    lands on it - Settings says so, on Linux only.

    `windows` is the answer to give; None asks, at each use, whether
    user32 is there - which is what the checks stand in for."""

    def __init__(self, windows=None):
        self._windows = windows

    def windows(self):
        if self._windows is not None:
            return bool(self._windows)
        try:
            import ctypes
            return hasattr(ctypes, "windll")
        except Exception:
            return False

    @property
    def click_through(self):
        return self.windows()

    def attributes(self, opacity):
        """The see-through attributes to set, in order: the colour key
        where there is one, then the opacity everywhere."""
        out = []
        if self.windows():
            out.append(("-transparentcolor", CHROMA))
        out.append(("-alpha", float(opacity)))
        return out

    def note(self):
        """What Settings says about the overlay here. "" on Windows."""
        if self.windows():
            return ""
        return ("On Linux a box cannot be clicked through: a locked box "
                "still takes a click that lands on it, so lock it and keep "
                "it clear of where you click in the game. The background "
                "cannot be keyed out either, so each box is a dark panel at "
                "the opacity set here - which needs a compositing desktop to "
                "apply at all.")


PLATFORM = WindowPlatform()

# The game's own window, as Windows names it. The class is what the
# community's own key scripts match on; the title is the fallback.
GAME_WINDOW_CLASS = "FrontierDevelopmentsAppWinClass"
GAME_WINDOW_TITLE = "Elite - Dangerous"

# A rig drops off the SRV's Contacts panel at about this range, measured in
# the game - past it the compass is the only way back to it.
RIG_CONTACTS_M = 2900.0

# How long a confirmation stays up over the game.
FLASH_SECONDS = 3.0


def foreground_is_game():
    """Is Elite the window in front? None where that cannot be asked.

    The overlay is for the game. Left up over everything, it sat on top of
    EDSMT's own Find and Earnings windows and whatever else was in front,
    so it only shows while the game has the front of the screen.
    """
    try:
        import ctypes
        from ctypes import wintypes
        user32 = ctypes.windll.user32
    except Exception:
        return None
    try:
        user32.GetForegroundWindow.restype = wintypes.HWND
        handle = user32.GetForegroundWindow()
        if not handle:
            return False
        buffer = ctypes.create_unicode_buffer(256)
        user32.GetClassNameW(handle, buffer, 256)
        if buffer.value == GAME_WINDOW_CLASS:
            return True
        user32.GetWindowTextW(handle, buffer, 256)
        return buffer.value.startswith(GAME_WINDOW_TITLE)
    except Exception:
        return None

# How much of the horizon the tape shows either side of straight ahead.
# Wide enough to see something you are not pointed at, narrow enough that
# the marks are not squashed together.
DEFAULT_SPAN_DEG = 120.0

# The two shapes. Radar is the default: it is what the tool is for.
RADAR = "radar"
STRIP = "strip"
# The strip is the default and stays the default. It is the one that
# works with the game in front of you without asking anything of you,
# and two other tools already do the scope better. The scope is an
# option you turn on, not the thing you get handed.
DEFAULT_MODE = STRIP

# Radar zoom. It sizes itself to hold the deposits and the commander, but
# not tighter than this (a single deposit two metres away should not fill
# the scope) and not wider than the cap, past which this stops being a map.
MIN_RADIUS_M = 250.0
# The scope while the rig planner has pins close by: never tighter than
# this, never wider than that.
PLAN_VIEW_FLOOR_M = 120.0
PLAN_VIEW_CAP_M = 1500.0
# The zoom key steps the scope through these (1.10035): 1x is the scope as
# it fits itself; 2x and 4x show that much less ground, round the Rhino.
ZOOM_STEPS = (1, 2, 4)
# The zoom key as it ships, for the scope's hint (1.10042).
ZOOM_KEY = "ALT+-"
# Closer than this to the survey centre and the scope does not say how far
# it is: you are on it.
CENTRE_NEAR_M = 50.0
# What the new scope layers are drawn in. Fixed, like GREEN_OK and ALARM_RED
# below: a gold circle and a red ring have to read as those on every theme.
GOLD = "#ffd24a"
TRAIL_COLOUR = "#4aa6b0"
# Guidance (1.10035): the waypoint being driven to and the line from orbit,
# and the pointer to the Rhino or the ship.
WAYPOINT_COLOUR = "#7fd6ff"
POINTER_COLOUR = "#a6e36e"
# The order guidance is shown in, and the colour of each.
GUIDE_ORDER = (("wp", WAYPOINT_COLOUR), ("ship", POINTER_COLOUR),
               ("rhino", POINTER_COLOUR), ("orbit", WAYPOINT_COLOUR))
RADAR_COLOURS = {"ok": "#5fd068", "edge": "#ffb545", "close": "#ff2a1a"}
DEFAULT_MAX_RADIUS_M = PV.MAX_MAP_RADIUS_M

# Cockpit palette, the same one edsmt.py draws the main window with. It is
# repeated rather than imported because importing the application from the
# overlay it owns is a circle - colour_for() goes through the app for the
# same reason.
VOID = "#0b0705"
SCOPE = "#0a0704"
RULE = "#3d2404"
ORANGE = "#ff7a18"
AMBER = "#ffb545"
TEXT = "#e9dccd"
DIM = "#9c6a3c"
FAINT = "#6d4826"
# A depleted deposit is a grey ring, whatever the theme (1.10035).
SPENT = "#8b929c"
CYAN = "#37c6d4"
# Wingmates' Rhinos and rigs (wing link, beta): a colour nothing else on the
# scope uses, so another commander's rig is never read as one of yours.
WING_COLOUR = "#c77dff"
SCAN_RING = "#2a5f66"
# The glass the concept panels sit on. Deliberately close to the background:
# furniture must never read as a contact.
GLASS = "#081311"
RED = "#d1483a"
# The rig about to be lost. Not in any theme: a warning that goes pastel on
# the ice theme is not a warning.
ALARM_RED = "#ff2a1a"
# The ship's hold with room in it. Fixed for the same reason.
GREEN_OK = "#5fd068"
# Ground the scanner has already been over, on the scope. The same dark teal
# as the main map, so the part of the survey area still dark is the part
# still to drive.
SWEPT_SCOPE = "#10282a"

# ---------------------------------------------------------------------------
# Themes
# ---------------------------------------------------------------------------
# The colours above are the defaults, not the values. THEMES re-points them
# at runtime, because "pick a colour" that only tinted one line of the tape
# was the whole of the theming this app had - everything else was a hex
# constant baked in at import, so choosing a colour visibly did nothing.
#
# Each theme names only what differs. Anything it leaves out keeps the
# cockpit value, so a theme is a short readable dict rather than a wall of
# hexes nobody can check.
BASE_THEME = {
    "VOID": "#050505", "SCOPE": "#0a0704", "RULE": "#3d2404",
    "ORANGE": "#ff7a18", "AMBER": "#ffb56a", "TEXT": "#e9dccd",
    "DIM": "#c45a10", "FAINT": "#7a4518", "CYAN": "#37c6d4",
    "SCAN_RING": "#2a5f66", "RED": "#e0523c",
    "GLASS": "#081311", "SWEPT_SCOPE": "#10282a",
}
# Every theme is a whole palette, the app's and the overlay's, so the main
# window and the boxes over the game can wear the same one. Fourteen, all on
# a dark ground - the overlay sits over a cockpit and the app beside one.
# tests/test_themes.py holds every one of them to contrast ratios worked out
# the WCAG way, so no theme can ship with text you have to squint at.
PALETTE_KEYS = ("VOID", "PANEL", "RAIL", "STEEL", "RULE", "ORANGE", "AMBER",
                "TEXT", "MUTED", "DIM", "FAINT", "GRID", "GREEN", "SWEPT",
                "RED", "CYAN", "WARN", "DANGER")
PALETTES = {
    "cockpit": {
        "VOID": "#050505", "PANEL": "#100e0b", "RAIL": "#1b130c", "STEEL": "#241a10", "RULE": "#3d2404", "ORANGE": "#ff7a18",
        "AMBER": "#ffb56a", "TEXT": "#e9dccd", "MUTED": "#c46e28", "DIM": "#c45a10", "FAINT": "#7a4518", "GRID": "#1e1409",
        "GREEN": "#4ad991", "SWEPT": "#12292b", "RED": "#e0523c", "CYAN": "#37c6d4", "WARN": "#6b4a1f", "DANGER": "#5a3330",
    },
    "elite": {
        "VOID": "#080604", "PANEL": "#130d07", "RAIL": "#1a1109", "STEEL": "#26190c", "RULE": "#4a2a06", "ORANGE": "#ff7100",
        "AMBER": "#ffa030", "TEXT": "#ffe2c2", "MUTED": "#c9a47a", "DIM": "#b07028", "FAINT": "#7a4a18", "GRID": "#1f1307",
        "GREEN": "#3ddc84", "SWEPT": "#14292a", "RED": "#e0503f", "CYAN": "#40c8d8", "WARN": "#6e4512", "DANGER": "#5c2e28",
    },
    "signal": {
        "VOID": "#03100f", "PANEL": "#071816", "RAIL": "#0a1e1c", "STEEL": "#0f2a27", "RULE": "#1d4f4a", "ORANGE": "#4fe3d0",
        "AMBER": "#7ff2e2", "TEXT": "#d8f3ef", "MUTED": "#96c9c2", "DIM": "#5fa39b", "FAINT": "#3d716c", "GRID": "#0b2220",
        "GREEN": "#8be36b", "SWEPT": "#123a36", "RED": "#ff6b5b", "CYAN": "#9fd8ff", "WARN": "#1f5048", "DANGER": "#4f2c2a",
    },
    "ice": {
        "VOID": "#05080d", "PANEL": "#0b111a", "RAIL": "#0e1621", "STEEL": "#14202f", "RULE": "#20364f", "ORANGE": "#79b8ff",
        "AMBER": "#a8d4ff", "TEXT": "#e1ecf9", "MUTED": "#a3b8cf", "DIM": "#6c8aab", "FAINT": "#47617d", "GRID": "#0d1826",
        "GREEN": "#4fe0a0", "SWEPT": "#12283a", "RED": "#ff6f61", "CYAN": "#79ffe1", "WARN": "#28476a", "DANGER": "#51303a",
    },
    "phosphor": {
        "VOID": "#040a04", "PANEL": "#081208", "RAIL": "#0a170a", "STEEL": "#0f210f", "RULE": "#1e4a1e", "ORANGE": "#5cff8f",
        "AMBER": "#9dffbc", "TEXT": "#d8ffe2", "MUTED": "#9fd6ae", "DIM": "#5aa46e", "FAINT": "#3a6b48", "GRID": "#0c1d0c",
        "GREEN": "#c8ff5c", "SWEPT": "#103a24", "RED": "#ff6b5b", "CYAN": "#5cffd6", "WARN": "#245a2c", "DANGER": "#4d2a24",
    },
    "amber": {
        "VOID": "#0a0600", "PANEL": "#140c02", "RAIL": "#1a1003", "STEEL": "#241604", "RULE": "#4a2e05", "ORANGE": "#ffb000",
        "AMBER": "#ffd060", "TEXT": "#ffe9bf", "MUTED": "#d6b87a", "DIM": "#b8862e", "FAINT": "#7c5a1c", "GRID": "#1e1403",
        "GREEN": "#ffd060", "SWEPT": "#2a2208", "RED": "#ff6a3d", "CYAN": "#ffd89a", "WARN": "#6a4a0e", "DANGER": "#5a2a14",
    },
    "crimson": {
        "VOID": "#0c0506", "PANEL": "#170a0c", "RAIL": "#1d0d10", "STEEL": "#281216", "RULE": "#4e1e25", "ORANGE": "#ff4d5e",
        "AMBER": "#ff8a95", "TEXT": "#f4dfe1", "MUTED": "#c9a3a8", "DIM": "#b0636d", "FAINT": "#7a3f47", "GRID": "#1f0b0e",
        "GREEN": "#48d38a", "SWEPT": "#122628", "RED": "#ff9f43", "CYAN": "#5ccfe6", "WARN": "#6a2830", "DANGER": "#3a1f24",
    },
    "violet": {
        "VOID": "#08050e", "PANEL": "#110c1c", "RAIL": "#161024", "STEEL": "#1f1732", "RULE": "#3a2a5c", "ORANGE": "#b98bff",
        "AMBER": "#d8bfff", "TEXT": "#ece4fb", "MUTED": "#b7a8d4", "DIM": "#8b75b8", "FAINT": "#5e4d80", "GRID": "#150f24",
        "GREEN": "#5fe0a8", "SWEPT": "#1a2438", "RED": "#ff6b8b", "CYAN": "#7fd8ff", "WARN": "#46306e", "DANGER": "#4a2438",
    },
    "gold": {
        "VOID": "#070810", "PANEL": "#0e1120", "RAIL": "#121629", "STEEL": "#1a1f38", "RULE": "#353c63", "ORANGE": "#f5c542",
        "AMBER": "#ffe08a", "TEXT": "#f3efe2", "MUTED": "#c7c0a3", "DIM": "#a8974f", "FAINT": "#6f6536", "GRID": "#12162a",
        "GREEN": "#5fe0a0", "SWEPT": "#172a38", "RED": "#ff6f5e", "CYAN": "#8fd4ff", "WARN": "#4d4424", "DANGER": "#4a2a30",
    },
    "fleet": {
        "VOID": "#04070c", "PANEL": "#0a1119", "RAIL": "#0d1620", "STEEL": "#122030", "RULE": "#23405e", "ORANGE": "#4aa3ff",
        "AMBER": "#8ec5ff", "TEXT": "#e2edf8", "MUTED": "#a6b9cc", "DIM": "#6b8eb0", "FAINT": "#48617c", "GRID": "#0c1724",
        "GREEN": "#43d18c", "SWEPT": "#10283a", "RED": "#ff6b57", "CYAN": "#6fe8ff", "WARN": "#27496e", "DANGER": "#4a2c33",
    },
    "xeno": {
        "VOID": "#040806", "PANEL": "#09110d", "RAIL": "#0c1611", "STEEL": "#111f18", "RULE": "#244232", "ORANGE": "#9dff3c",
        "AMBER": "#c8ff8a", "TEXT": "#e4f7df", "MUTED": "#a8c9a2", "DIM": "#72a066", "FAINT": "#4a6e45", "GRID": "#0c1a12",
        "GREEN": "#56f0c8", "SWEPT": "#10302a", "RED": "#ff5f7a", "CYAN": "#3cf0ff", "WARN": "#2e5222", "DANGER": "#4a2430",
    },
    "nebula": {
        "VOID": "#0b0510", "PANEL": "#150a1d", "RAIL": "#1b0d25", "STEEL": "#261333", "RULE": "#4b2463", "ORANGE": "#ff5fb4",
        "AMBER": "#ff9ad2", "TEXT": "#f7e3f0", "MUTED": "#cfa6c3", "DIM": "#b36b9e", "FAINT": "#7a4570", "GRID": "#1c0c24",
        "GREEN": "#6be3b0", "SWEPT": "#1e2240", "RED": "#ffb347", "CYAN": "#8ad8ff", "WARN": "#5a2856", "DANGER": "#4a2233",
    },
    "contrast": {
        "VOID": "#000000", "PANEL": "#0b0b0b", "RAIL": "#111111", "STEEL": "#1a1a1a", "RULE": "#5a5a5a", "ORANGE": "#ffd400",
        "AMBER": "#fff27a", "TEXT": "#ffffff", "MUTED": "#d8d8d8", "DIM": "#b0b0b0", "FAINT": "#7a7a7a", "GRID": "#161616",
        "GREEN": "#3dff8f", "SWEPT": "#0e2a2e", "RED": "#ff5a4a", "CYAN": "#4ae8ff", "WARN": "#5c5200", "DANGER": "#5a1f1a",
    },
    "colourblind": {
        "VOID": "#05070b", "PANEL": "#0c1118", "RAIL": "#10161f", "STEEL": "#172030", "RULE": "#2d4460", "ORANGE": "#56b4e9",
        "AMBER": "#9fd3f2", "TEXT": "#eef3f8", "MUTED": "#b3c1cf", "DIM": "#7d93aa", "FAINT": "#526577", "GRID": "#0f1824",
        "GREEN": "#009e73", "SWEPT": "#0f2833", "RED": "#e69f00", "CYAN": "#cc79a7", "WARN": "#5a4a10", "DANGER": "#4a3020",
    },
}
THEME_NAMES = {"cockpit": "Radio Raxxla cockpit", "elite": "Elite orange", "signal": "Signal teal", "ice": "Ice blue", "phosphor": "Green phosphor", "amber": "Amber terminal", "crimson": "Crimson alert", "violet": "Deep space violet", "gold": "Imperial gold", "fleet": "Fleet blue", "xeno": "Xeno green", "nebula": "Nebula pink", "contrast": "High contrast", "colourblind": "Colour-safe (blue/orange)"}
# 1.10039 (#287): the game's own HUD colours as a theme, and one theme per
# Powerplay Power. "game" starts as the standard orange and is re-pointed at
# every start by set_game_palette, once gametheme has read what the game is
# really using. Each Power is one line: its key, its name and its accent;
# the rest of the palette is derived from the accent and pushed to the same
# contrast rules as every theme above, so a corrected accent is a one-line
# change. The accents are this project's own picks for how each Power is
# shown in the galaxy map's Powerplay view - not published values.
GAME_THEME = "game"
PALETTES[GAME_THEME] = GT.standard_palette()
POWERPLAY = (
    ("pp_aisling", "Aisling Duval", "#ff6ec7"),
    ("pp_lavigny", "Arissa Lavigny-Duval", "#b36bff"),
    ("pp_delaine", "Archon Delaine", "#ff4b4b"),
    ("pp_patreus", "Denton Patreus", "#3fd6c8"),
    ("pp_mahon", "Edmund Mahon", "#4fd65c"),
    ("pp_winters", "Felicia Winters", "#8fd3ff"),
    ("pp_archer", "Jerome Archer", "#5a7dff"),
    ("pp_yongrui", "Li Yong-Rui", "#e8b931"),
    ("pp_kaine", "Nakato Kaine", "#ff8a5b"),
    ("pp_antal", "Pranav Antal", "#f5e663"),
    ("pp_grom", "Yuri Grom", "#d8506a"),
    ("pp_torval", "Zemina Torval", "#2ea8e6"),
)
for _key, _power, _accent in POWERPLAY:
    PALETTES[_key] = GT.palette_from_accent(_accent)
    THEME_NAMES[_key] = "Powerplay - " + _power
THEME_NAMES[GAME_THEME] = "Match my in-game HUD colours"
THEME_ORDER = tuple(PALETTES)


def set_game_palette(palette):
    """Make `palette` the "game" theme, in place, for the app and the overlay.

    In place, because anything holding PALETTES["game"] or THEMES["game"]
    keeps holding the live one. A palette missing a key, or carrying a
    value that is not a colour, is refused and the last one kept - the
    game's files are not this app's to trust. Returns the palette worn.
    """
    worn = PALETTES[GAME_THEME]
    try:
        fresh = {key: str(palette[key]).strip().lower() for key in PALETTE_KEYS}
    except (KeyError, TypeError, AttributeError):
        return worn
    if not all(is_colour(value) and value != CHROMA for value in fresh.values()):
        return worn
    worn.clear()
    worn.update(fresh)
    THEMES[GAME_THEME].clear()
    THEMES[GAME_THEME].update(overlay_palette(worn))
    return worn


def _mix(a, b, share):
    """a, `share` of the way to b, as #rrggbb."""
    a, b = a.lstrip("#"), b.lstrip("#")
    out = []
    for i in (0, 2, 4):
        x, y = int(a[i:i + 2], 16), int(b[i:i + 2], 16)
        out.append(round(x + (y - x) * share))
    return "#%02x%02x%02x" % tuple(out)


def overlay_palette(full):
    """The overlay's colours out of a whole palette.

    The scope's dish and the glass behind the cards are the ground; the
    scanner ring is the telemetry colour sunk most of the way into it, so
    it reads as furniture and never as a contact.
    """
    return {
        "VOID": full["VOID"], "SCOPE": full["VOID"], "RULE": full["RULE"],
        "ORANGE": full["ORANGE"], "AMBER": full["AMBER"], "TEXT": full["TEXT"],
        "DIM": full["DIM"], "FAINT": full["FAINT"], "CYAN": full["CYAN"],
        "SCAN_RING": _mix(full["CYAN"], full["VOID"], 0.6), "RED": full["RED"],
        "GLASS": _mix(full["PANEL"], full["VOID"], 0.5),
        "SWEPT_SCOPE": full["SWEPT"],
    }


def theme_palette(name):
    """The whole palette for a theme name; the cockpit for anything unknown."""
    return dict(PALETTES.get(str(name or "cockpit").strip().lower(),
                             PALETTES["cockpit"]))


# The marker for you - the Rhino, or the ship - in a colour of its own
# (1.10040, #304): a cyan, the first of these that is far enough from every
# colour the theme uses for something else. A palette carrying an "SRV" of
# its own keeps it, and Settings -> Theme can pick any colour at all.
SRV_CANDIDATES = ("#00e5ff", "#00ffff", "#7df9ff")
# How far apart, in plain RGB distance, two colours must be to be told apart
# at a glance on a scope.
SRV_APART = 60.0


def _rgb_apart(a, b):
    a, b = a.lstrip("#"), b.lstrip("#")
    return sum((int(a[i:i + 2], 16) - int(b[i:i + 2], 16)) ** 2
               for i in (0, 2, 4)) ** 0.5


def srv_default(full):
    """The marker colour a whole palette gives."""
    own = str((full or {}).get("SRV") or "").strip()
    if is_colour(own):
        return own.lower()
    taken = [full[key] for key in ("ORANGE", "AMBER", "CYAN", "GREEN", "RED", "TEXT")
             if is_colour((full or {}).get(key))]
    best, best_gap = SRV_CANDIDATES[0], -1.0
    for colour in SRV_CANDIDATES:
        gap = min((_rgb_apart(colour, other) for other in taken), default=999.0)
        if gap >= SRV_APART:
            return colour
        if gap > best_gap:
            best, best_gap = colour, gap
    return best


def srv_colour(theme):
    """A theme's own marker colour."""
    return srv_default(theme_palette(theme))


def marker_colour(settings, theme=None):
    """The colour you are drawn in: the one picked in Settings when it is a
    colour, otherwise the theme's - `theme`, or the one the overlay wears."""
    settings = settings or {}
    own = str(settings.get("srv_colour") or "").strip()
    if is_colour(own):
        return own.lower()
    return srv_colour(theme if theme is not None else worn_theme(settings))


# What each theme changes on the overlay. Kept under the old name because
# the overlay has always asked THEMES for it.
THEMES = {name: overlay_palette(full) for name, full in PALETTES.items()}


def dot(canvas, x, y, radius, fill, outline, shared=False, spent=False):
    """One deposit on a map. Yours are round; another commander's are a
    diamond, so the two are told apart at a glance whatever the colour -
    a difference of shape survives every theme, a difference of shade
    does not. A depleted one (`spent`) is a grey ring, empty inside."""
    width = 1
    if spent:
        fill, outline, width = "", SPENT, 2
    if shared:
        r = radius * 1.25
        return canvas.create_polygon(x, y - r, x + r, y, x, y + r, x - r, y,
                                     fill=fill, outline=outline or fill,
                                     width=width)
    return canvas.create_oval(x - radius, y - radius, x + radius, y + radius,
                              fill=fill, outline=outline, width=width)


def worn_theme(settings):
    """The theme the overlay wears: the app's while "Overlay uses the app
    theme" is on (1.10040, #316), its own otherwise."""
    settings = settings or {}
    if settings.get("overlay_follows_app"):
        return settings.get("app_theme") or "cockpit"
    return settings.get("overlay_theme", "cockpit")


def apply_theme(name, accent=None):
    """Re-point every colour in this module. Returns the palette applied.

    Module globals rather than a dict every drawing call has to thread
    through: the drawing code is forty functions deep in `fill=ORANGE`, and
    rewriting all of it to carry a palette argument would be the ground-up
    rewrite this project has already been burned by once.

    `accent` overrides the theme's instrument colour, so "pick any #rrggbb"
    still works and now actually re-tints the whole overlay instead of one
    line of the tape.
    """
    palette = dict(BASE_THEME)
    palette.update(THEMES.get(str(name or "cockpit").strip().lower(),
                              THEMES["cockpit"]))
    if accent and is_colour(accent):
        palette["ORANGE"] = accent
    globals().update(palette)
    return palette


def is_colour(text):
    """#rrggbb, and nothing else. Repeated from edsmt.py rather than
    imported, because importing the app from the overlay it owns is a
    circle."""
    text = str(text or "").strip()
    return (len(text) == 7 and text.startswith("#")
            and all(c in "0123456789abcdefABCDEF" for c in text[1:]))

# Settings keys the radar understands that DEFAULT_SETTINGS in edsmt.py does
# not carry yet. Every one of them is read with an inline fallback, so the
# overlay behaves correctly on a settings file that has never heard of them;
# this list is what says so out loud, and tests/test_overlay.py fails if an
# entry here is ever added to DEFAULT_SETTINGS without being deleted from
# here. Remove an entry the moment edsmt.py grows the key.
# Keys the overlay reads that DEFAULT_SETTINGS does not carry yet. Every
# one must be read with its fallback spelled out, so a settings file that
# has never heard of it still opens a working overlay. overlay_mode and
# overlay_centre have graduated: they are in DEFAULT_SETTINGS and pickable
# in Settings, because a mode nobody can select is a mode nobody has.
PENDING_SETTINGS = {
    "overlay_radar_size": 0,               # pixels square, 0 = fit my screen
    "overlay_max_radius_m": DEFAULT_MAX_RADIUS_M,
    "overlay_scope_fill": False,           # a filled dish hides the ground
    # Overrides the theme's instrument colour with any #rrggbb. There is no
    # control for it on purpose: a theme picker AND a colour picker are two
    # rows doing one job, and the second one is the one people bounce off.
    # Hand-edit settings.json if you want a colour no theme offers.
    "overlay_colour": "",
}

# ---------------------------------------------------------------------------
# Panels
# ---------------------------------------------------------------------------
# The overlay is not one window any more. It is a set of small windows, each
# placed where its owner wants it, because no two commanders have the same
# screen, the same resolution, or the same idea of what the cockpit already
# covers. Unlock, drag each one where it belongs, resize it by its corner,
# lock. That is the whole workflow, and it never goes near settings.json.
TARGETS = "targets"
STATUS = "status"
DEPOSIT = "deposit"
GUIDE = "guide"
# 1.204: the reference card - rigs in a fixed order, top patches, minerals.
CARD = "card"
# 1.202: the hologram - the face of the voice that is speaking, or a signal
# ring for a voice with no face. Not one of the boxes of words: it has a
# place and a size like them, but it is up only while a voice speaks (or
# while the boxes are being arranged), and it is drawn by set_hologram, many
# times a second while it is up and not at all otherwise.
HOLOGRAM = "hologram"

# The work keys as they ship: Left Alt and the number row, numbered in the
# order a signal is worked, so the key for step 3 is Alt+3. The rigs take
# the rest of the row: Alt+4 to Alt+9 put rigs 1 to 6 down, and the same
# number with AltGr - Ctrl+Alt on a keyboard without one - picks that rig
# up. AltGr+3 updates the deposit Alt+3 marked, AltGr+0 is every rig up.
# None of these is bound by any of the game's own control schemes (every
# .binds file shipped with 4.4 was checked), and nothing in Windows, NVIDIA,
# AMD, Steam or Discord uses them. One table - the app's defaults, its
# buttons, Settings' Reset and this overlay's hints all read it, so no
# screen can go on naming a key that moved.
RIG_SLOTS = 6
WORK_KEYS = {
    "hotkey_location": "ALT+1",    # log the signal and set the centre
    "hotkey_border": "ALT+2",      # the survey border, at the edge
    "hotkey_deposit": "ALT+3",     # mark the deposit
    "hotkey_update": "CTRL+ALT+3",  # update the deposit you are on
    "hotkey_trace": "CTRL+ALT+2",  # rig planner: trace the deposit's edge
    "hotkey_rigs": "",             # the next free rig, for a spare key
    "hotkey_allup": "CTRL+ALT+0",  # every rig up
}
WORK_KEYS.update({"hotkey_rig%d" % n: "ALT+%d" % (n + 3)
                  for n in range(1, RIG_SLOTS + 1)})
WORK_KEYS.update({"hotkey_rig%dup" % n: "CTRL+ALT+%d" % (n + 3)
                  for n in range(1, RIG_SLOTS + 1)})
# The second Rhino's rigs (1.202): the same keys with Shift added. Down is
# Shift+Alt+4 to Shift+Alt+9, up Shift+AltGr+4 to Shift+AltGr+9.
WORK_KEYS.update({"hotkey_rigB%d" % n: "SHIFT+ALT+%d" % (n + 3)
                  for n in range(1, RIG_SLOTS + 1)})
WORK_KEYS.update({"hotkey_rigB%dup" % n: "SHIFT+CTRL+ALT+%d" % (n + 3)
                  for n in range(1, RIG_SLOTS + 1)})

_ALTGR = {}


def altgr_layout():
    """True when the keyboard layout in use has an AltGr key.

    On those - UK and most of Europe - the right-hand Alt IS Ctrl+Alt, so a
    key bound to Ctrl+Alt+4 is pressed as AltGr+4 and should be written that
    way. On a US layout the right Alt is plain Alt and the key has to be
    written Ctrl+Alt+4, or it is pressed as Alt+4 and drops a rig instead of
    picking one up. Asked once: a layout with AltGr turns Ctrl+Alt plus one
    of these keys into a character (UK AltGr+4 is the euro sign), a layout
    without one does not. Never raises; False anywhere but Windows.
    """
    if "on" in _ALTGR:
        return _ALTGR["on"]
    found = False
    if os.name == "nt":
        try:
            user32 = ctypes.WinDLL("user32")
            layout = user32.GetKeyboardLayout(0)
            state = (ctypes.c_ubyte * 256)()
            state[0x11] = 0x80          # VK_CONTROL
            state[0x12] = 0x80          # VK_MENU (Alt)
            out = ctypes.create_unicode_buffer(8)
            for vk in (0x32, 0x33, 0x34, 0x37, 0x45, 0x51):   # 2 3 4 7 E Q
                scan = user32.MapVirtualKeyExW(vk, 0, layout)
                # 0x4: do not change the keyboard's dead-key state.
                got = user32.ToUnicodeEx(vk, scan, state, out, 8, 0x4, layout)
                if got > 0 and out.value.strip():
                    found = True
                    break
        except Exception:
            found = False
    _ALTGR["on"] = found
    return found


def key_words(binding):
    """"ALT+1" as a person writes it: "Alt+1". "CTRL+ALT+4" is "AltGr+4"
    on a keyboard that has an AltGr key, "Ctrl+Alt+4" on one that does not.
    Blank stays blank."""
    parts = [part for part in str(binding or "").split("+") if part]
    if not parts:
        return ""
    mods = [part.upper() for part in parts[:-1]]
    if sorted(mods) == ["ALT", "CTRL"] and altgr_layout():
        return "AltGr+" + parts[-1]
    if sorted(mods) == ["ALT", "CTRL", "SHIFT"] and altgr_layout():
        return "Shift+AltGr+" + parts[-1]
    names = {"ALT": "Alt", "CTRL": "Ctrl", "SHIFT": "Shift", "WIN": "Win"}
    return "+".join(names.get(part.upper(), part) for part in parts[:-1]) + \
        ("+" if len(parts) > 1 else "") + parts[-1]


def rig_keys_words(settings, up=False, second=False):
    """The six rig keys in one short phrase: "Alt+4-9" when they run on in
    a row with one modifier, as they ship; otherwise the ones that are
    bound, listed. "" when none of them is. `second` is the second Rhino's."""
    settings = settings or {}
    suffix = "up" if up else ""
    bound = []
    for n in range(1, RIG_SLOTS + 1):
        name = "hotkey_rig%s%d%s" % ("B" if second else "", n, suffix)
        bound.append(str(settings.get(name, WORK_KEYS[name]) or "").strip().upper())
    if not any(bound):
        return ""
    heads = {key.rsplit("+", 1)[0] if "+" in key else "" for key in bound if key}
    tails = [key.rsplit("+", 1)[-1] for key in bound]
    if all(bound) and len(heads) == 1 and all(t.isdigit() and len(t) == 1 for t in tails) \
            and [int(t) for t in tails] == list(range(int(tails[0]), int(tails[0]) + len(tails))):
        first = key_words(bound[0])
        return "%s-%s" % (first, tails[-1])
    return ", ".join(key_words(key) for key in bound if key)

PANEL_ORDER = (STRIP, RADAR, TARGETS, STATUS, DEPOSIT, GUIDE, CARD)
PANEL_TITLE = {STRIP: "COMPASS", RADAR: "SCOPE",
               TARGETS: "TARGETS", STATUS: "STATUS",
               DEPOSIT: "MINERAL DEPOSIT", GUIDE: "GUIDE",
               CARD: "REFERENCE",
               HOLOGRAM: "HOLOGRAM"}
PANEL_WHAT = {
    STRIP: "the compass tape - which way to turn",
    RADAR: "the scope - the patch from above",
    TARGETS: "the nearest finds, in order",
    STATUS: "body, count, and what is next",
    DEPOSIT: "one card: the deposit you are on, and a signal radar",
    GUIDE: "step by step: what to do next, and the key for it",
    CARD: "rigs in a fixed order, the top patches, and what is here",
}

# WHERE PANELS LIVE, AND WHY IT IS A FRACTION AND NOT A PIXEL.
#
# A position saved in pixels is a position saved for one monitor. Drag the
# targets box to the right-hand edge of a 3840-wide screen, save 3600, then
# play on the 1920-wide laptop - and it is off the side. Worse, it comes
# back off the side, so the overlay looks broken rather than misplaced.
#
# Every panel is therefore stored as a fraction of the screen it was placed
# on: x, y, w and h, each 0..1. 0.8 across is 0.8 across on any monitor, and
# a box sized to hold six lines on a 4K screen is still sized to hold six
# lines on a 1080p one. Pixels are worked out at the moment the window is
# built, against the screen it is actually being built on.
#
# The default is the layout EDSMT is played with, measured off a real
# screen: the compass across the top of the canopy, the scope and the guide
# down the left edge, the targets on the right, the status along the bottom
# under the console - every box clear of the middle of the screen, where the
# game is flown.
DEFAULT_LAYOUT = {
    STRIP:   {"x": 0.3165, "y": 0.1113, "w": 0.3465, "h": 0.0590},
    RADAR:   {"x": 0.0034, "y": 0.3650, "w": 0.0990, "h": 0.1720},
    TARGETS: {"x": 0.8165, "y": 0.2665, "w": 0.1835, "h": 0.2975},
    STATUS:  {"x": 0.3564, "y": 0.9294, "w": 0.2896, "h": 0.0686},
    DEPOSIT: {"x": 0.3000, "y": 0.6400, "w": 0.4000, "h": 0.2300},
    GUIDE:   {"x": 0.0034, "y": 0.5380, "w": 0.2186, "h": 0.1625},
    # 1.204: under the targets on the right. Off until switched on.
    CARD:    {"x": 0.8165, "y": 0.5800, "w": 0.1835, "h": 0.2500},
}
# 1.202: where the hologram starts - the left edge, above the scope, clear
# of the compass, the scope and the guide on every screen shape. A face is
# upright, about 3 by 4. Kept apart from the boxes of words: it is not one
# of them, and is not switched, reset or preset with them.
HOLOGRAM_LAYOUT = {"x": 0.0034, "y": 0.1150, "w": 0.0990, "h": 0.2350}

# Below these a panel has nothing left to say, so a slip of the mouse on the
# resize grip cannot turn one into a sliver you then cannot grab again.
MIN_PANEL = {STRIP: (260, 74), RADAR: (200, 200),
             TARGETS: (180, 96), STATUS: (220, 48),
             DEPOSIT: (420, 170), GUIDE: (240, 128),
             CARD: (220, 120)}
HOLOGRAM_MIN = (96, 128)


def default_spec(key):
    """Where a box starts when nothing is saved for it."""
    if key == HOLOGRAM:
        return HOLOGRAM_LAYOUT
    return DEFAULT_LAYOUT.get(key, DEFAULT_LAYOUT[STRIP])


def min_panel(key):
    """The least a box may be made, in pixels."""
    if key == HOLOGRAM:
        return HOLOGRAM_MIN
    return MIN_PANEL.get(key, (180, 60))

# Layout presets (1.10033): a whole HUD in one pick, then drag from there.
# Asked for on a 3440x1440 screen: "disable all other windows and have the
# map triple the size". A preset is applied once - it writes the layout and
# which boxes are on, exactly as dragging and the switches would, so every
# box can still be moved afterwards.
LAYOUT_PRESETS = (("Standard", "standard"), ("Map focus", "map"),
                  ("Minimal", "minimal"), ("Streamer", "streamer"))


def preset_layout(name, screen_w=1920, screen_h=1080):
    """(layout, shown) for a preset on a screen this size.

    `layout` is fractions per box, as DEFAULT_LAYOUT; `shown` is the set of
    boxes switched on. The scope is kept square in PIXELS, so it is a round
    dish on a 16:9 screen and on an ultrawide alike."""
    try:
        aspect = float(screen_h) / float(screen_w)
    except (TypeError, ValueError, ZeroDivisionError):
        aspect = 1080.0 / 1920.0
    layout = {key: dict(spec) for key, spec in DEFAULT_LAYOUT.items()}

    def square(height, x, y):
        return {"x": x, "y": y, "w": round(min(0.6, height * aspect), 4),
                "h": height}

    if name == "map":
        # The scope three times the size, on the left, everything else off.
        layout[RADAR] = square(0.66, 0.004, 0.17)
        return layout, {RADAR}
    if name == "minimal":
        return layout, {STRIP, STATUS}
    if name == "streamer":
        # Clear of where a webcam and chat usually sit: compass along the
        # top, the scope bottom left, status along the foot, targets right.
        layout[RADAR] = square(0.36, 0.004, 0.52)
        layout[STATUS] = {"x": 0.30, "y": 0.92, "w": 0.40, "h": 0.07}
        return layout, {STRIP, RADAR, STATUS, TARGETS}
    return layout, {STRIP, RADAR, TARGETS, STATUS, GUIDE}


# How the ground already swept shows on the scope. Faint was the only look
# until 1.10033 - a see-through mesh, so it never hid the game - and on a
# 3440x1440 screen it was "really hard to see what area I already scanned".
SWEPT_LOOKS = (("Faint", "faint"), ("Clear", "clear"), ("Solid", "solid"))


def swept_style(look, base, bright):
    """(fill, stipple) for the swept ground: `base` is the theme's swept
    colour, `bright` its cyan. Clear is half way to cyan through a half
    mesh; Solid a third of the way, filled."""
    look = str(look or "clear").strip().lower()
    if look == "faint":
        return base, "gray25"
    if look == "solid":
        return blend(base, bright, 0.35), ""
    return blend(base, bright, 0.5), "gray50"


# A see-through dark panel behind each box, for bright ground (1.10040): on a
# white or icy body the boxes were hard to read. A mesh rather than an alpha,
# because the window's background is keyed out and Tk has no per-item alpha:
# the mesh's open pixels show the game through it.
BACKDROPS = (("Off", "off"), ("Light", "light"), ("Medium", "medium"),
             ("Strong", "strong"), ("Solid", "solid"))
_BACKDROP_MESH = {"light": "gray25", "medium": "gray50", "strong": "gray75", "solid": ""}
# The ground that is bright from the journal alone: the game says what a body
# is, never how bright it looks on screen.
BRIGHT_GROUND = ("icy body", "rocky ice body")


def backdrop_style(level, auto=False, planet_class=""):
    """The stipple of the backdrop behind a box ("" is filled), or None for
    none. With `auto`, bright ground takes it to at least Medium."""
    level = str(level or "off").strip().lower()
    order = [v for _l, v in BACKDROPS]
    if level not in order:
        level = "off"
    if auto and str(planet_class or "").strip().lower() in BRIGHT_GROUND \
            and order.index(level) < order.index("medium"):
        level = "medium"
    return None if level == "off" else _BACKDROP_MESH[level]


def blend(a, b, share):
    """`share` of the way from colour `a` to colour `b`, as #rrggbb."""
    try:
        ra, ga, ba = (int(a[i:i + 2], 16) for i in (1, 3, 5))
        rb, gb, bb = (int(b[i:i + 2], 16) for i in (1, 3, 5))
    except (TypeError, ValueError, IndexError):
        return a
    mix = lambda x, y: int(round(x + (y - x) * share))
    return "#%02x%02x%02x" % (mix(ra, rb), mix(ga, gb), mix(ba, bb))

# The resize corner, and the bar you drag to move. Both only exist while the
# overlay is unlocked; locked, a panel is scenery and clicks go to the game.
GRIP_PX = 18
HANDLE_PX = 18


def clamp(value, low, high):
    return low if value < low else (high if value > high else value)


def panel_pixels(spec, screen_w, screen_h, key=STRIP):
    """A stored fraction, turned into a rectangle on THIS screen.

    Clamped twice: to something big enough to read, and to somewhere you
    can still reach with a mouse. A panel dragged onto a second monitor
    that has since been unplugged comes back on the monitor that is left,
    not to the coordinates it was saved at.
    """
    spec = dict(spec or {})
    fallback = default_spec(key)
    def part(name):
        try:
            return float(spec.get(name, fallback[name]))
        except (TypeError, ValueError):
            return float(fallback[name])
    min_w, min_h = min_panel(key)
    width = int(round(clamp(part("w"), 0.0, 1.0) * screen_w))
    height = int(round(clamp(part("h"), 0.0, 1.0) * screen_h))
    width = int(clamp(width, min(min_w, screen_w), screen_w))
    height = int(clamp(height, min(min_h, screen_h), screen_h))
    x = int(round(part("x") * screen_w))
    y = int(round(part("y") * screen_h))
    # Leave a grabbable strip on screen whatever was saved.
    x = int(clamp(x, -width + 120, screen_w - 120))
    y = int(clamp(y, 0, max(0, screen_h - 40)))
    return width, height, x, y


def panel_fractions(width, height, x, y, screen_w, screen_h):
    """The other direction: what to write down after a drag."""
    screen_w = max(1, int(screen_w))
    screen_h = max(1, int(screen_h))
    return {"x": round(float(x) / screen_w, 5),
            "y": round(float(y) / screen_h, 5),
            "w": round(float(width) / screen_w, 5),
            "h": round(float(height) / screen_h, 5)}


def relative_bearing(heading, bearing):
    """-180 hard left, 0 dead ahead, +180 behind you."""
    return ((float(bearing) - float(heading) + 540.0) % 360.0) - 180.0


def tape_x(heading, bearing, width, span_deg=DEFAULT_SPAN_DEG):
    """Where along the tape a bearing sits, in pixels. None if off the ends."""
    offset = relative_bearing(heading, bearing)
    half = span_deg / 2.0
    if abs(offset) > half:
        return None
    return (width / 2.0) + (offset / half) * (width / 2.0)


def money(credits):
    """Credits at a glance. 4.2M beats 4,183,000 on a HUD you read at speed."""
    try:
        value = float(credits or 0)
    except (TypeError, ValueError):
        return "0"
    if value >= 1e9:
        return "%.2fB" % (value / 1e9)
    if value >= 1e6:
        return "%.2fM" % (value / 1e6)
    if value >= 1e3:
        return "%.0fk" % (value / 1e3)
    return "%d" % int(value)


def edge_x(heading, bearing, width):
    """Which end to pin an off-tape marker to."""
    return width - 8.0 if relative_bearing(heading, bearing) > 0 else 8.0


def cardinal_marks(heading, width, span_deg=DEFAULT_SPAN_DEG, step=15):
    """The degree ticks along the tape, so it reads like a real compass."""
    marks = []
    half = span_deg / 2.0
    base = int(heading // step) * step
    for offset in range(-int(half // step) - 1, int(half // step) + 2):
        bearing = (base + offset * step) % 360
        x = tape_x(heading, bearing, width, span_deg)
        if x is None:
            continue
        major = bearing % 90 == 0
        label = {0: "N", 90: "E", 180: "S", 270: "W"}.get(bearing)
        if label is None and bearing % 45 == 0:
            label = {45: "NE", 135: "SE", 225: "SW", 315: "NW"}[bearing]
        marks.append({"bearing": bearing, "x": x, "major": major,
                      "label": label, "text": "%03d" % bearing})
    return marks


def target_marks(rows, heading, width, span_deg=DEFAULT_SPAN_DEG, limit=6):
    """Where each deposit sits on the tape, nearest first.

    Anything outside the tape is pinned to the near end with an arrow, so a
    deposit behind you is still visible as "turn round, 400 m" rather than
    silently vanishing - which is the failure that makes an overlay useless
    the moment you drive past something.
    """
    marks = []
    for row in sorted(rows, key=lambda r: float(r.get("range_m") or 0))[:limit]:
        bearing = float(row.get("bearing") or 0.0)
        deposit = row.get("deposit", {})
        x = tape_x(heading, bearing, width, span_deg)
        offscreen = x is None
        marks.append({
            "commodity": str(deposit.get("commodity") or ""),
            "rigs": str(deposit.get("rigs") or ""),
            "range_m": float(row.get("range_m") or 0.0),
            "bearing": bearing,
            "offset": relative_bearing(heading, bearing),
            "x": edge_x(heading, bearing, width) if offscreen else x,
            "offscreen": offscreen,
            "id": deposit.get("id", ""),
        })
    return marks


# Consolas is fixed-pitch, so a label's width is its length times the width
# of one character at that size - near enough to keep labels apart without
# asking Tk to draw each one first to measure it.
CHAR_PX = {7: 5.6, 8: 6.2, 9: 7.0, 10: 7.7, 11: 8.4, 13: 10.0, 17: 13.0}

# The text size of the box being drawn (1.0 is as designed). Set for each box
# as it is drawn and back to 1.0 after. Everything that measures text - how
# wide a label is, whether it fits, where the next row goes - measures it at
# the size it will be DRAWN at. Measured at 100% and drawn at 200%, the
# scope's rows were written over each other (a tester's 200% screenshot,
# 1.10032): the fonts grew and the layout did not.
_TEXT_SCALE = 1.0


def set_text_scale(factor):
    """Set the scale text is measured and laid out at; returns it."""
    global _TEXT_SCALE
    try:
        factor = float(factor)
    except (TypeError, ValueError):
        factor = 1.0
    _TEXT_SCALE = max(0.5, min(3.0, factor))
    return _TEXT_SCALE


# How big text really is while a box is drawn on a real canvas: measured in
# the font Tk will draw with, not read off the table. Consolas is not on
# every machine and what stands in for it is wider, so a name cut "to fit"
# by the table still ran under the count beside it at 200%. Set for each box
# as it is drawn, None otherwise; it answers (width, height) or None.
_MEASURE = None


# Words kept measured, at most; the table starts again past this.
FONT_MEMO_MAX = 6000

# What each box is drawn from, of the things draw() is handed (1.202): a box
# is drawn again only when one of these has changed since it was drawn. Worked
# out from the code - what each draw function, and every method it calls,
# reads - and checked against it by tests/test_1202_ticktime.py, so a box that
# one day reads something more fails there and not on the screen.
_ROWS = ("rows", "heading", "note", "body", "location", "site")
PANEL_USES = {
    "radar": _ROWS + ("rigplan", "rigs", "survey", "target", "wing"),
    "strip": ("rows", "heading", "note", "rigplan", "rigs"),
    "targets": ("rows", "heading", "body", "target", "rigs"),
    "status": _ROWS + ("cargo", "hazard", "lines", "rigplan", "rigs", "survey",
                       "target", "zone"),
    "deposit": ("rows", "heading", "body", "location", "site", "target", "rigs"),
    "guide": ("guide", "hazard", "rigs"),
    "card": ("rows", "body", "rigs"),
}


def set_measure(fn):
    """Measure text with `fn` from now on, or with the table if None."""
    global _MEASURE
    _MEASURE = fn
    return fn


def _real_box(text, size):
    if _MEASURE is None:
        return None
    try:
        return _MEASURE(str(text), size)
    except Exception:
        return None


# How much bigger than 96 dpi Tk draws a point on this screen, while a box is
# drawn. Today Tk starts before the process is made DPI-aware, so this is 1.0
# even on a 4K screen at 150% Windows scaling, and the overlay's words are
# drawn small and sharp. Should Windows or a later Tk ever hand Tk the real
# DPI, every font grows by it - and the rows the words sit on have to grow
# with them, or a 4K screen at 200% scaling writes each line over the next.
# Below 120% it is left at 1.0: a test display at 100 dpi is not a 4K screen.
_DPI = 1.0


def set_dpi(factor):
    """Set how much larger than 96 dpi text is drawn; returns it."""
    global _DPI
    try:
        factor = float(factor)
    except (TypeError, ValueError):
        factor = 1.0
    _DPI = max(1.0, min(4.0, factor)) if factor >= 1.2 else 1.0
    return _DPI


def tk_dpi(widget):
    """How many 96-dpi points one of Tk's points is on `widget`'s screen."""
    try:
        return float(widget.tk.call("tk", "scaling")) / (96.0 / 72.0)
    except Exception:
        return 1.0


def em(px):
    """A distance in the layout that belongs to a line of text - a row
    height, a gap under a heading - at the text size being drawn, on the
    screen it is drawn on."""
    return float(px) * _TEXT_SCALE * _DPI


def drawn_size(size):
    """The point size a font at `size` is actually drawn at."""
    if abs(_TEXT_SCALE - 1.0) < 0.01:
        return int(size)
    return max(6, int(round(abs(int(size)) * _TEXT_SCALE)))


def text_box(text, size=9):
    """(width, height) in pixels of one line of Consolas at `size`, at the
    size it will be drawn."""
    real = _real_box(text, size)
    if real:
        return real
    size = drawn_size(size)
    per = CHAR_PX.get(int(size), size * 0.78)
    return len(str(text)) * per, size + 5


def free_spot(x, y, text, size, gap, taken, bounds=None, measure=None):
    """Where `text` can sit beside (x, y) touching nothing already placed:
    right, left, below, above. The box, or None when every side is taken -
    a label that could only go over another one is left off. `measure`
    gives (width, height) from the real font when there is one."""
    w, h = (measure or text_box)(text, size)
    spots = [(x + gap, y - h / 2.0), (x - gap - w, y - h / 2.0),
             (x - w / 2.0, y + gap - 2), (x - w / 2.0, y - gap - h + 2)]
    for sx, sy in spots:
        box = (sx, sy, sx + w, sy + h)
        if bounds is not None and (box[0] < bounds[0] or box[1] < bounds[1]
                                   or box[2] > bounds[2] or box[3] > bounds[3]):
            continue
        if not any(PV.boxes_touch(box, other, 1.0) for other in taken):
            return box
    return None


def fit_text(text, width_px, size=9):
    """`text` cut to what fits in `width_px`, with a mark where it was cut."""
    real = _real_box("M" * 10, size)
    if real and real[0] > 0:
        per = real[0] / 10.0
    else:
        size = drawn_size(size)
        per = CHAR_PX.get(int(size), size * 0.78)
    room = int(max(0, width_px) // per)
    text = str(text)
    if len(text) <= room:
        return text
    return text[:max(0, room - 1)] + "~" if room > 1 else ""


def fit_guide(text, width_px, size=9):
    """fit_text for a guidance line. The slant distance comes last and is the
    first thing to go: half of a number is worse than none."""
    whole = fit_text(text, width_px, size)
    if whole == str(text):
        return whole
    return fit_text(str(text).split(", slant ")[0], width_px, size)


def rig_tape_marks(rigs, heading, width, span_deg=DEFAULT_SPAN_DEG, gap=30.0):
    """Where each rig sits on the compass tape.

    `rigs` is what the app's watch_rigs hands the overlay. A rig behind you
    is pinned to the near end with an arrow, like a deposit. Two rigs in the
    same direction are nudged apart rather than printed into one square.
    """
    if not isinstance(rigs, dict):
        return []
    try:
        limit = float(rigs.get("limit_m") or 0)
    except (TypeError, ValueError):
        limit = 0.0
    marks = []
    for rig in rigs.get("rigs") or []:
        try:
            bearing = float(rig["bearing"])
            metres = float(rig["range_m"])
        except (KeyError, TypeError, ValueError):
            continue
        x = tape_x(heading, bearing, width, span_deg)
        offscreen = x is None
        offset = relative_bearing(heading, bearing)
        if offscreen:
            # Far enough in from the end for the whole square to show.
            x = 16.0 if offset < 0 else width - 16.0
        watched = rig.get("watched", True) is not False
        marks.append({
            "n": rig.get("n"),
            # "A3" / "B3" with two Rhinos' rigs down, else the number.
            "label": str(rig.get("label") or rig.get("n") or ""),
            "watched": watched,
            "commodity": str(rig.get("commodity") or ""),
            "range_m": metres,
            "offset": offset,
            "x": x,
            "offscreen": offscreen,
            # Only the Rhino being driven is warned about: the other one's
            # rigs are measured from where that Rhino is parked.
            "far": watched and bool(limit) and metres > limit,
            "off_contacts": metres > RIG_CONTACTS_M,
        })
    marks.sort(key=lambda m: m["x"])
    for before, after in zip(marks, marks[1:]):
        if after["x"] - before["x"] < gap:
            after["x"] = min(width - 16.0, before["x"] + gap)
    # And back from the far end: two rigs both off the right of the tape
    # were stopped at the same place, one square on the other.
    for before, after in reversed(list(zip(marks, marks[1:]))):
        if after["x"] - before["x"] < gap:
            before["x"] = max(16.0, after["x"] - gap)
    return marks


def stack(marks, min_gap=74.0):
    """Push overlapping labels onto separate rows instead of over each other.

    Deposits cluster - that is the whole point of a mining location - so
    without this the labels pile into an unreadable smear exactly when there
    is most to read.
    """
    min_gap = em(min_gap)
    rows = []
    for mark in sorted(marks, key=lambda m: m["x"]):
        placed = False
        for index, row in enumerate(rows):
            if all(abs(mark["x"] - other["x"]) >= min_gap for other in row):
                row.append(mark)
                mark["row"] = index
                placed = True
                break
        if not placed:
            mark["row"] = len(rows)
            rows.append([mark])
    return marks


def stack_labels(marks, gap=6.0):
    """Rows for labels that know how wide they are.

    Each mark carries "left" and "right", the ends of its label as drawn.
    Two labels share a row only when they do not touch: a find dead ahead
    and one ten degrees off were written over each other.
    """
    rows = []
    for mark in sorted(marks, key=lambda m: m["left"]):
        for index, row in enumerate(rows):
            if all(mark["left"] >= other["right"] + gap
                   or mark["right"] <= other["left"] - gap for other in row):
                row.append(mark)
                mark["row"] = index
                break
        else:
            mark["row"] = len(rows)
            rows.append([mark])
    return marks


def format_range(metres):
    try:
        value = float(metres)
    except (TypeError, ValueError):
        return "-"
    # Matches _metres() in edsmt.py deliberately: the same distance must
    # read the same on the map, on the rail and on the overlay, and two
    # decimal places on a 50 km number is false precision nobody drives by.
    if value >= 10000:
        return "%.0f km" % (value / 1000.0)
    if value >= 1000:
        return "%.2fkm" % (value / 1000.0)
    return "%.0fm" % value


def turn_arrow(offset):
    """A glyph for which way to swing, readable at a glance in the dark."""
    if abs(offset) < 6:
        return "^"
    if abs(offset) > 150:
        return "v"
    return ">" if offset > 0 else "<"


# ---------------------------------------------------------------------------
# The window
# ---------------------------------------------------------------------------

def rounded_frame(canvas, width, height, colour, radius=14, glow=True):
    """The concept's outer shell: a rounded rectangle with a soft edge.

    Tk canvases have no rounded rectangle and no blur. The corners are arcs,
    the sides are lines, and the "glow" is two more outlines drawn a pixel or
    two out in a dimmer colour - which is all a glow is at this size, and it
    costs nothing next to compositing a real one every frame.
    """
    def shell(inset, shade):
        left, top = inset, inset
        right, bottom = width - inset - 1, height - inset - 1
        if right - left < radius * 2 or bottom - top < radius * 2:
            return
        for x0, y0, start in ((left, top, 90), (right - radius * 2, top, 0),
                              (right - radius * 2, bottom - radius * 2, 270),
                              (left, bottom - radius * 2, 180)):
            canvas.create_arc(x0, y0, x0 + radius * 2, y0 + radius * 2,
                              start=start, extent=90, style="arc",
                              outline=shade)
        canvas.create_line(left + radius, top, right - radius, top, fill=shade)
        canvas.create_line(left + radius, bottom, right - radius, bottom, fill=shade)
        canvas.create_line(left, top + radius, left, bottom - radius, fill=shade)
        canvas.create_line(right, top + radius, right, bottom - radius, fill=shade)

    if glow:
        shell(0, RULE)
        shell(1, RULE)
    shell(2, colour)


def readout_rows(canvas, x, y, width, rows, gap=17, label_colour=None,
                 value_colour=None):
    """Label left, value hard right, one per line.

    The shape every cockpit readout in this game uses, and the reason it is a
    helper rather than four create_texts each time: the values have to align
    on their right edge across every row or the panel reads as a list of
    unrelated facts instead of a table.
    """
    label_colour = label_colour or TEXT
    value_colour = value_colour or AMBER
    for index, (label, value) in enumerate(rows):
        line = y + index * em(gap)
        label = str(label).upper()
        canvas.create_text(x, line, anchor="w", fill=label_colour,
                           font=("Consolas", 10), text=label)
        # The value gets what the label leaves. On a narrow card at a big
        # text size "MINERAL" and "Iridium" were written over each other.
        room = width - text_box(label, 10)[0] - em(8)
        canvas.create_text(x + width, line, anchor="e", fill=value_colour,
                           font=("Consolas", 10, "bold"),
                           text=fit_text(str(value), room, 10))
    return y + max(0, len(rows) - 1) * em(gap)


def value_bars(canvas, x, y, width, height, bars, colour=None, floor=None):
    """The histogram along the bottom of the concept.

    Each bar is one commodity on this body and its height is what it is
    worth, so the shape of the strip is the shape of the money. Labelled
    underneath in whatever room there is, and unlabelled rather than
    overlapping when there is not. `floor` is the lowest line a label may
    reach: the names were cut off by the bottom edge of the box.
    """
    if not bars or width < 20 or height < 8:
        return
    top = max(1, max(value for _name, value in bars))
    step = width / float(len(bars))
    pitch = max(2.0, min(step - 2.0, 9.0))
    for index, (name, value) in enumerate(bars):
        left = x + index * step
        tall = max(1.0, (float(value) / top) * height)
        canvas.create_rectangle(left, y + height - tall, left + pitch, y + height,
                                fill=colour or ORANGE, outline="")
        if step >= max(26, text_box(str(name)[:6].upper(), 7)[0] + 2):
            # Centred on the bar, then moved in so the whole word is inside
            # the strip: the first bar's name was cut at the left edge
            # ("IDIU" for IRIDIUM) and the last one at the right.
            label = str(name)[:6].upper()
            half = text_box(label, 7)[0] / 2.0
            centre = min(max(left + pitch / 2.0, x + half), x + width - half)
            label_y = y + height + 6
            if floor is not None:
                label_y = max(y + height + 1,
                              min(label_y, floor - text_box(label, 7)[1]))
            canvas.create_text(centre, label_y, anchor="n",
                               fill=FAINT, font=("Consolas", 7),
                               text=label, tags=("barlabel",))


class _ScaledCanvas:
    """A panel's canvas with every piece of text drawn at a set size.

    The scope, the compass and the rest are drawn with fixed font sizes, and
    making a box bigger makes the picture bigger without making the words
    any easier to read - which is what a tester asked for: the text on its
    own, independent of the scope. Everything but create_text goes straight
    through to the real canvas."""

    def __init__(self, canvas, factor):
        self._canvas = canvas
        self._factor = factor

    def __getattr__(self, name):
        return getattr(self._canvas, name)

    def create_text(self, *args, **kwargs):
        font = kwargs.get("font")
        if isinstance(font, tuple) and len(font) >= 2:
            try:
                size = int(font[1])
                bigger = max(6, int(round(abs(size) * self._factor)))
                kwargs["font"] = (font[0], bigger if size >= 0 else -bigger) \
                    + tuple(font[2:])
            except (TypeError, ValueError):
                pass
        return self._canvas.create_text(*args, **kwargs)


# A dark outline behind the words, for a stream (1.10040, #148): a copy of
# each piece of text a pixel off on every side, drawn first, in one solid
# colour. Solid because the window keys out CHROMA and Tk has no alpha; a
# soft shadow would key out into a fringe. Never CHROMA itself, or the
# outline would be a hole.
SHADOW = "#000000"
SHADOW_TAG = "textshadow"
SHADOW_OFFSETS = ((-1, 0), (1, 0), (0, -1), (0, 1))


class _ShadowCanvas:
    """A canvas whose words are drawn over a dark outline of themselves.
    Everything but create_text goes straight through, and the item handed
    back is the words' own, so nothing that measures or tags it changes."""

    def __init__(self, canvas):
        self._canvas = canvas

    def __getattr__(self, name):
        return getattr(self._canvas, name)

    def create_text(self, *args, **kwargs):
        words = str(kwargs.get("text", "") or "")
        fill = str(kwargs.get("fill", "") or "").lower()
        numbers = []
        for item in args:
            numbers.extend(item if isinstance(item, (list, tuple)) else [item])
        if words.strip() and fill not in ("", CHROMA.lower()) and len(numbers) >= 2:
            try:
                x, y = float(numbers[0]), float(numbers[1])
            except (TypeError, ValueError):
                x = y = None
            if x is not None:
                behind = dict(kwargs, fill=SHADOW, tags=(SHADOW_TAG,))
                for dx, dy in SHADOW_OFFSETS:
                    self._canvas.create_text(x + dx, y + dy, *numbers[2:], **behind)
        return self._canvas.create_text(*args, **kwargs)


def scaled_canvas(canvas, factor, shadow=False):
    """The canvas itself at 100% with no shadow; otherwise a wrapper that
    draws its text at a set size, over a dark outline when `shadow`."""
    try:
        factor = float(factor)
    except (TypeError, ValueError):
        factor = 1.0
    if canvas is None:
        return canvas
    if abs(factor - 1.0) >= 0.01:
        canvas = _ScaledCanvas(canvas, max(0.5, min(3.0, factor)))
    return _ShadowCanvas(canvas) if shadow else canvas


# The text sizes offered per box, as percentages.
TEXT_SIZES = (80, 90, 100, 115, 130, 150, 175, 200)
# The least text size a layout preset gives the boxes it shows (1.10040,
# #148). At 100% the streamer layout's smallest words are 8 pt - about 11
# pixels on a 1080p capture, and less once a viewer's player shrinks it.
# At 130% none is under 10 pt and most are 12 or 13.
PRESET_TEXT = {"streamer": 130}


class Panel:
    """One box on the screen: its own window, its own place, its own size.

    Drag it anywhere while the overlay is unlocked, pull the bottom-right
    corner to resize it, and the fractions it is stored as mean it lands in
    the same relative place on any monitor. Locked, it stops taking clicks
    at all and the game gets them instead.
    """

    def __init__(self, overlay, key):
        self.overlay = overlay
        self.key = key
        self.window = None
        self.canvas = None
        self._drag = None
        # Whether this box's shape is being edited (1.10039): its corner
        # handles and bend slider are up. Only while the overlay is
        # unlocked; a press on SHAPE in the box's bar turns it on and off.
        self.shaping = False
        self._shape_drag = None

    # -- lifecycle -------------------------------------------------------

    def open(self, tk, parent):
        if self.window is not None:
            return
        win = tk.Toplevel(parent)
        win.title("EDSMT %s" % PANEL_TITLE.get(self.key, self.key))
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        width, height, x, y = self.overlay.panel_geometry(self.key, win)
        win.geometry("%dx%d+%d+%d" % (width, height, x, y))

        canvas = tk.Canvas(win, bg=CHROMA, highlightthickness=0, bd=0)
        canvas.pack(fill="both", expand=True)
        canvas.bind("<Button-1>", self._grab)
        canvas.bind("<B1-Motion>", self._move)
        canvas.bind("<ButtonRelease-1>", self._drop)
        # A box is closed by the app, never by Alt+F4. An unlocked box takes
        # focus while it is being dragged, and a close request landing on it
        # then used to destroy the window out from under the overlay - which
        # went on trying to draw into it, and logged a TclError on every
        # redraw from then on.
        try:
            win.protocol("WM_DELETE_WINDOW", lambda: None)
        except Exception:
            pass

        try:
            win.update_idletasks()
            if self.key == HOLOGRAM:
                # Out of sight until there is something to show in it.
                win.withdraw()
            else:
                win.deiconify()
                win.lift()
        except Exception:
            pass
        self.window, self.canvas = win, canvas

    def close(self):
        # Not remembered on the way out - see Overlay.hide. A box's place is
        # written when it is dropped, and only then.
        if self.window is not None:
            try:
                self.window.destroy()
            except Exception:
                pass
        self.window = self.canvas = None

    def alive(self):
        """Is this box's window still a real window?

        Something other than this code can destroy it - a close request, a
        display change, the parent going away - and a canvas reference that
        outlives its window fails every redraw with "invalid command name".
        Asked of Tk itself, not of our own bookkeeping, because our
        bookkeeping is exactly what was out of date.
        """
        if self.window is None or self.canvas is None:
            return False
        probe = getattr(self.canvas, "winfo_exists", None)
        if not callable(probe):
            return True
        try:
            answer = probe()
        except Exception:
            return False
        # A stand-in canvas with nothing to say is not a dead one.
        if answer is None:
            return True
        try:
            return bool(int(answer))
        except (TypeError, ValueError):
            return True

    def size(self):
        """Real pixels, or the pixels it is about to be.

        An unmapped window answers 1 to winfo_width, and 1 is truthy - which
        is how a whole compass tape once got drawn into a single pixel.
        """
        width = height = 0
        try:
            width = int(self.window.winfo_width())
            height = int(self.window.winfo_height())
        except Exception:
            pass
        if width > 1 and height > 1:
            return width, height
        try:
            planned_w, planned_h, _x, _y = self.overlay.panel_geometry(
                self.key, self.window)
            return planned_w, planned_h
        except Exception:
            return MIN_PANEL.get(self.key, (300, 120))

    # -- being moved -----------------------------------------------------

    def _grab(self, event):
        if self.overlay.locked:
            return
        width, height = self.size()
        if self._grab_shape(event, width, height):
            return
        corner = (event.x >= width - GRIP_PX and event.y >= height - GRIP_PX)
        self._drag = ("resize" if corner else "move", event.x_root, event.y_root,
                      self.window.winfo_x(), self.window.winfo_y(), width, height)

    def _move(self, event):
        if self._shape_drag:
            self._move_shape(event)
            return
        if not self._drag:
            return
        how, sx, sy, wx, wy, ww, wh = self._drag
        dx, dy = event.x_root - sx, event.y_root - sy
        if how == "move":
            self.window.geometry("+%d+%d" % (wx + dx, wy + dy))
            return
        min_w, min_h = min_panel(self.key)
        self.window.geometry("%dx%d+%d+%d" % (max(min_w, ww + dx),
                                              max(min_h, wh + dy), wx, wy))

    def _drop(self, event):
        if self._shape_drag:
            self._drop_shape(event)
            return
        if not self._drag:
            return
        self._drag = None
        self.remember()
        self.overlay.save_layout()
        if self.key == HOLOGRAM:
            self.overlay.hologram_apply(force=True)

    # -- being shaped (1.10039) --------------------------------------------

    def shape_controls(self, width, height):
        """Where the shaping controls are on this box right now: the SHAPE
        button in its bar and, while the shape is being edited, the corner
        handles, the BEND slider and FLAT AGAIN (warp.controls). Worked out
        the same way to draw them and to tell what a click landed on.

        The button goes in the gap the bar leaves between the box's name
        and "drag to move", measured off the character table and not off
        Tk, so the answer is the same whether or not a box is being drawn.
        """
        title = PANEL_TITLE.get(self.key, self.key)
        gap = (6 + len(title) * CHAR_PX[9] + 10,
               width - 6 - len("drag to move") * CHAR_PX[8] - 10)
        editing = bool(self.shaping) and not self.overlay.locked
        return WP.controls(width, height, self.overlay.shape(self.key),
                           editing, gap, HANDLE_PX)

    def _grab_shape(self, event, width, height):
        """A press on one of the shaping controls, if it is on one. True
        when it was: the press is then about the box's shape, not its
        place, and the box does not move or resize."""
        if self.key == HOLOGRAM:
            return False          # a picture: it has no shape to bend
        found = self.shape_controls(width, height)
        what = WP.hit(found, event.x, event.y)
        if what is None:
            return False
        self._shape_drag = {"what": what, "found": found, "width": width,
                            "height": height, "at": (event.x, event.y),
                            # The shape as it was when pressed. Every move
                            # is worked out from it, so a corner pulled
                            # somewhere the shape cannot go stays put.
                            "shape": self.overlay.shape(self.key)}
        return True

    def _move_shape(self, event):
        drag = self._shape_drag
        drag["at"] = (event.x, event.y)
        if drag["what"] in ("toggle", "flat"):
            # Buttons act when let go.
            return
        self.overlay.set_shape(self.key, WP.drag(
            drag["shape"], drag["what"], event.x, event.y,
            drag["width"], drag["height"], drag["found"]))
        self.overlay.redraw(self.key)

    def _drop_shape(self, event):
        drag, self._shape_drag = self._shape_drag, None
        what = drag["what"]
        if what == "toggle":
            self.shaping = not self.shaping
        elif what == "flat":
            self.overlay.set_shape(self.key, None)
            self.overlay.save_layout()
        else:
            x, y = drag["at"] if event is None else (event.x, event.y)
            self.overlay.set_shape(self.key, WP.drag(
                drag["shape"], what, x, y, drag["width"], drag["height"],
                drag["found"]))
            self.overlay.save_layout()
        self.overlay.redraw(self.key)

    def shape_chrome(self, width, height):
        """The SHAPE button in the bar and, while the shape is being edited,
        the shape's outline, a handle on each of its corners, the BEND
        slider and the button that makes the box flat again. Drawn on the
        box's own canvas, flat, after everything else: the window is still
        a rectangle and the controls say so. Every mark carries the
        shapectl tag, so a check can tell them from the box's own marks."""
        canvas = self.canvas
        found = self.shape_controls(width, height)
        on = found["editing"]
        x0, y0, x1, y1 = found["toggle"]
        canvas.create_rectangle(x0, y0, x1, y1, fill=CYAN if on else VOID,
                                outline=CYAN, tags=("shapectl",))
        canvas.create_text((x0 + x1) / 2.0, (y0 + y1) / 2.0,
                           fill=VOID if on else CYAN, font=("Consolas", 8, "bold"),
                           text=WP.TOGGLE_LABEL, tags=("shapectl",))
        if not on:
            return
        canvas.create_polygon(*[c for p in found["quad"] for c in p], fill="",
                              outline=CYAN, dash=(2, 4), tags=("shapectl",))
        half = WP.HANDLE_PX / 2.0
        for hx, hy in found["handles"]:
            canvas.create_rectangle(hx - half, hy - half, hx + half, hy + half,
                                    fill=CYAN, outline=VOID,
                                    tags=("shapectl", "handle"))
        lx, ly = found["bend_label"]
        canvas.create_text(lx, ly, anchor="w", fill=CYAN,
                           font=("Consolas", 8, "bold"), text="BEND",
                           tags=("shapectl",))
        tx0, tx1, ty = found["track"]
        canvas.create_line(tx0, ty, tx1, ty, fill=CYAN, width=2, tags=("shapectl",))
        mid = (tx0 + tx1) / 2.0
        canvas.create_line(mid, ty - 5, mid, ty + 5, fill=CYAN, tags=("shapectl",))
        kx, ky = found["knob"]
        canvas.create_oval(kx - 5, ky - 5, kx + 5, ky + 5, fill=CYAN,
                           outline=VOID, tags=("shapectl",))
        fx0, fy0, fx1, fy1 = found["flat"]
        canvas.create_rectangle(fx0, fy0, fx1, fy1, fill=VOID, outline=CYAN,
                                tags=("shapectl",))
        canvas.create_text((fx0 + fx1) / 2.0, (fy0 + fy1) / 2.0, fill=CYAN,
                           font=("Consolas", 8, "bold"), text=found["flat_label"],
                           tags=("shapectl",))

    def remember(self):
        """Write this panel's place down, as fractions of this screen."""
        if self.window is None:
            return
        try:
            # A withdrawn or never-drawn window measures as 1x1 at 0,0, and
            # writing that down is how a layout got scrambled. Only a box
            # that is actually on screen is measured.
            viewable = getattr(self.window, "winfo_viewable", None)
            if callable(viewable) and not int(viewable() or 0):
                return
            width = int(self.window.winfo_width())
            height = int(self.window.winfo_height())
            if width <= 1 or height <= 1:
                return
            screen_w, screen_h = self.overlay.screen(self.window)
            spec = panel_fractions(width, height,
                                   self.window.winfo_x(), self.window.winfo_y(),
                                   screen_w, screen_h)
        except Exception:
            return
        layout = dict(self.overlay.layout())
        layout[self.key] = spec
        self.overlay.settings["overlay_layout"] = layout

    # -- the furniture that only exists while it is unlocked -------------

    def chrome(self, width, height):
        """Say which box this is, where to grab it, and where to resize it.

        Drawn last, over the panel's own contents, and only while unlocked -
        a locked panel is a HUD, and a HUD with handles on it is a mess.
        """
        canvas = self.canvas
        canvas.create_rectangle(1, 1, width - 2, height - 2,
                                outline=CYAN, dash=(4, 3))
        canvas.create_rectangle(1, 1, width - 2, HANDLE_PX,
                                fill=VOID, outline="")
        canvas.create_text(6, HANDLE_PX / 2 + 1, anchor="w", fill=CYAN,
                           font=("Consolas", 9, "bold"),
                           text=PANEL_TITLE.get(self.key, self.key))
        canvas.create_text(width - 6, HANDLE_PX / 2 + 1, anchor="e", fill=DIM,
                           font=("Consolas", 8), text="drag to move")
        for step in range(3):
            offset = 4 + step * 5
            canvas.create_line(width - 3, height - offset,
                               width - offset, height - 3, fill=CYAN)
        if self.key != HOLOGRAM:
            self.shape_chrome(width, height)


class Overlay:
    """A frameless strip that floats over the game.

    Built lazily and destroyed when switched off, so a commander who never
    turns it on never pays for it. Everything Windows-specific is wrapped:
    on anything else the window still appears, just without transparency or
    click-through, which is enough to develop against.
    """

    def __init__(self, app, tk_module, settings):
        self.app = app
        self.tk = tk_module
        self.settings = settings
        # The planning circle (1.10040, #215): its centre as (east, north)
        # metres from the commander, set by the app before each draw.
        self.planning_ring = None
        # 1.204: the centre line's own window, and the free markers on this
        # body (freemarks.offsets rows) it can point at.
        self.free_marks = []
        self._line_win = None
        self._line_canvas = None
        self._line_up = False
        self.window = None
        self.canvas = None
        self._drag = None
        self.panels = {}
        self._drawing = None
        self._survey = None
        self._rigs = None
        # Whether the boxes are up right now; None until first decided.
        self._shown = None
        # How many finds on this body are away from the signal being worked,
        # and so left off the boxes.
        self._elsewhere = 0
        self._flash_win = None
        self._flash_canvas = None
        self._flash_job = None
        self._alarm_win = None
        self._alarm_canvas = None
        self._alarm_up = False
        self._guide = None
        # What draw() was last given, so one box can be drawn again at once
        # when something about the box itself changes - its shape.
        self._last_draw = None
        # 1.202: what each box was last drawn from (tickcache.Unchanged), so
        # a box whose picture has not changed is not drawn again.
        self._drawn_with = {}
        # 1.202: the hologram. Its box; what makes a film's frames ready
        # (hologram.Projector, handed over by the app - None is the sign
        # for every voice); the picture in the box; what there is to show;
        # what the window was last told, so it is touched only when that
        # changes; and, for a box up without the others, when the game was
        # last asked whether it is in front, and its answer.
        self.holo_panel = None
        self.holo_projector = None
        self.holo_make_photo = None     # a check's own; None is the toolkit's picture
        self._holo_photo = None
        self._holo_view = HG.NOTHING
        self._holo_state = None
        self._holo_front = (None, True)
        self._holo_blind = False        # True once the toolkit could not show a picture

    # -- lifecycle -------------------------------------------------------

    @property
    def showing(self):
        return bool(self.panels) or self.window is not None

    @property
    def locked(self):
        """Locked means clicks go to the game, not to the overlay.

        One key, not two. The lock and the click-through are the same fact
        about the window, and storing it twice is how they end up
        disagreeing - a HUD you can see but not drag, or one you can drag
        but that eats your shots.
        """
        return bool(self.settings.get("overlay_click_through", True))

    def set_locked(self, value):
        """Lock or unlock every panel at once."""
        self.settings["overlay_click_through"] = bool(value)
        if value:
            # Locked, a box's shape is scenery again; the handles come back
            # only when SHAPE is pressed on the next unlock.
            for panel in self.panels.values():
                panel.shaping = False
                panel._shape_drag = None
        self.apply_click_through()
        self.hologram_apply(force=True)
        return bool(value)

    def layout(self):
        """Where each panel sits, as fractions. Defaults filled in."""
        stored = self._stored_layout()
        merged = {}
        for key in PANEL_ORDER:
            spec = stored.get(key)
            merged[key] = (dict(spec) if isinstance(spec, dict)
                           else dict(DEFAULT_LAYOUT[key]))
        return merged

    def _stored_layout(self):
        """Whatever is in settings, believed only if it is a dict."""
        stored = self.settings.get("overlay_layout") or {}
        if isinstance(stored, str):
            try:
                stored = json.loads(stored)
            except Exception:
                stored = {}
        return stored if isinstance(stored, dict) else {}

    def save_layout(self):
        """Hand the layout back to the app so it reaches settings.json.

        Dragging a panel is a settings change like any other; it just does
        not come from the settings window.
        """
        saver = getattr(self.app, "save_settings", None)
        if callable(saver):
            try:
                saver()
            except Exception:
                pass

    def apply_preset(self, name):
        """Lay the HUD out as one of LAYOUT_PRESETS: where each box goes and
        which are on. Returns the set of boxes switched on."""
        width, height = 1920, 1080
        for win in [p.window for p in self.panels.values() if p.window] + \
                [self.window, getattr(self, "app", None)]:
            try:
                width, height = int(win.winfo_screenwidth()), \
                    int(win.winfo_screenheight())
                break
            except Exception:
                continue
        layout, shown = preset_layout(name, width, height)
        self.settings["overlay_layout"] = layout
        for key in PANEL_ORDER:
            self.settings["overlay_show_%s" % key] = key in shown
        # The streamer layout's words, big enough for a stream (1.10040,
        # #148): never made smaller than someone set them.
        least = PRESET_TEXT.get(name)
        for key in shown if least else ():
            try:
                now = float(self.settings.get("overlay_text_%s" % key, 100) or 100)
            except (TypeError, ValueError):
                now = 100.0
            if now < least:
                self.settings["overlay_text_%s" % key] = least
        self.settings["overlay_preset"] = name
        for key in ("overlay_x", "overlay_y"):
            self.settings.pop(key, None)
        self.save_layout()
        return shown

    def reset_layout(self):
        """Put every panel back where it started.

        The escape hatch for a panel dragged somewhere unreachable, and the
        reason a bad drag is never something you edit JSON to undo.
        """
        self.settings["overlay_layout"] = {key: dict(spec)
                                           for key, spec in DEFAULT_LAYOUT.items()}
        for key in ("overlay_x", "overlay_y"):
            self.settings.pop(key, None)
        # And flat again: a box shaped into something unreadable is undone
        # here too, not by editing JSON.
        for key in PANEL_ORDER:
            self.set_shape(key, None)
        self.save_layout()
        self.reposition()

    # -- the shape of a box (1.10039) ------------------------------------

    def shape(self, key):
        """The shape a box is drawn through (a warp.Shape), or None for a
        flat one - which is every box nobody has shaped, and any box whose
        stored shape cannot be drawn into."""
        return WP.parse(self.settings.get("overlay_shape_%s" % key))

    def set_shape(self, key, shape):
        """Keep a box's shape, as fractions of the box so it follows the box
        when it is moved or resized. None, or a flat shape, leaves nothing
        in settings at all."""
        name = "overlay_shape_%s" % key
        kept = WP.stored(shape)
        if kept is None:
            self.settings.pop(name, None)
        else:
            self.settings[name] = kept

    def redraw(self, key):
        """Draw one box again with what every box was last drawn with - for
        a change to the box itself that should not wait for the app's next
        tick. Nothing to draw with yet, nothing happens."""
        if not self._last_draw:
            return
        args, kw = self._last_draw
        kw = dict(kw)
        kw["only"] = (key,)
        self.forget_drawn(key)
        self.draw(*args, **kw)

    def forget_drawn(self, key=None):
        """The next draw puts this box up again (every box with no `key`),
        whatever it was last drawn from."""
        for name, mark in list((getattr(self, "_drawn_with", None) or {}).items()):
            if key is None or name == key:
                mark.forget()

    def drawn_with(self, key, given, context):
        """The mark for one box, and the signature it would be drawn with
        now: what it reads of the arguments of this draw (`given`, by name),
        what else it is drawn from (`context`), its own size and text size."""
        marks = getattr(self, "_drawn_with", None)
        if not isinstance(marks, dict):
            marks = self._drawn_with = {}
        mark = marks.get(key)
        if mark is None:
            mark = marks[key] = TC.Unchanged()
        panel = self.panels.get(key)
        size = panel.size() if panel is not None else None
        uses = PANEL_USES.get(key) or given.names()
        return mark, TC.signature(tuple(given.get(name) for name in uses), context,
                                  key, size, self.text_scale(key), self.locked)

    def all_drawn(self, given, context, only=None):
        """True when every box this draw is for is up, drawn from what it
        would be drawn from now."""
        for key, panel in self.panels.items():
            if only is not None and key not in only:
                continue
            if not panel.alive():
                return False
            mark, sig = self.drawn_with(key, given, context)
            if not mark.same(sig):
                return False
        return True

    def draw_context(self):
        """What a box is drawn from besides what it is handed: the app's
        settings, what the game says about the ship and the ground, the
        ground's class, and the prices asked for. As one number."""
        state = getattr(self.app, "game", None)
        return TC.signature(
            self.settings, getattr(self, "map_prefs", None),
            getattr(self, "guidance", None), getattr(self, "planning_ring", None),
            getattr(state, "in_ship", None), getattr(state, "landed", None),
            getattr(state, "altitude", None), self._ground(), self.prices())

    def active(self):
        """Which panels are switched on.

        With none of them switched on the old single-shape setting still
        decides, so a settings.json written before panels existed opens
        exactly what it always opened.
        """
        chosen = [key for key in PANEL_ORDER if key != GUIDE
                  and self.settings.get("overlay_show_%s" % key)]
        chosen = chosen or [self.mode()]
        # The guide rides along with whichever boxes are up. Counted with
        # them, it would be the one box "switched on", and a new commander
        # would get a guide and no compass.
        if self.settings.get("overlay_show_guide"):
            chosen.append(GUIDE)
        return chosen

    def screen(self, win):
        """The screen this window is actually on, in pixels."""
        try:
            return int(win.winfo_screenwidth()), int(win.winfo_screenheight())
        except Exception:
            return 1920, 1080

    def panel_geometry(self, key, win):
        """Size and position for one panel, on this screen.

        A panel with nothing saved for it falls back to the old
        single-window placement when it is the shape that used to BE the
        overlay, so a commander who had dragged the strip somewhere keeps it
        there. Every other panel starts from the default layout.
        """
        saved = self._stored_layout().get(key)
        if not isinstance(saved, dict):
            if key in (STRIP, RADAR) and key == self.mode():
                return self.placement(win)
            saved = default_spec(key)
        screen_w, screen_h = self.screen(win)
        return panel_pixels(saved, screen_w, screen_h, key)

    def show(self):
        """Open every panel that is switched on."""
        if self.panels:
            return
        tk = self.tk
        for key in self.active():
            panel = Panel(self, key)
            panel.open(tk, self.app)
            self.panels[key] = panel
        if not self.panels:
            return
        # The first panel is also the "the overlay" of the old single-window
        # code: the update check, the click-through tests and anything else
        # that reached for .window still find one.
        primary = self.panels[self.active()[0]]
        self.window, self.canvas = primary.window, primary.canvas
        self.open_hologram()
        self.apply_click_through()
        self.apply_transparency()
        self.draw([], 0.0, "overlay on - waiting for the game")

    def reposition(self):
        """Put every open panel back on the geometry the settings describe.

        Used after a layout reset and after Save in settings, so a change
        lands on the screen instead of at the next restart.
        """
        boxes = list(self.panels.items())
        if self.holo_panel is not None:
            boxes.append((HOLOGRAM, self.holo_panel))
        for key, panel in boxes:
            if panel.window is None:
                continue
            try:
                panel.window.geometry("%dx%d+%d+%d"
                                      % self.panel_geometry(key, panel.window))
            except Exception:
                pass
        self.hologram_apply(force=True)

    def windows(self):
        """Every real window this overlay owns.

        Panels when there are panels, and the bare .window when there are
        not - which is how the Windows plumbing is exercised in tests that
        never open a Toplevel.
        """
        found = [panel.window for panel in self.panels.values()
                 if panel.window is not None]
        if found:
            # 1.202: the hologram's box is one of them - locked, a click
            # goes through it like any other.
            if self.holo_panel is not None and self.holo_panel.window is not None:
                found.append(self.holo_panel.window)
            return found
        return [self.window] if self.window is not None else []

    def mode(self):
        """Which shape is on screen. Anything unrecognised means radar.

        Read with an inline default rather than from DEFAULT_SETTINGS, so a
        settings.json written before the radar existed still opens one.
        """
        wanted = str(self.settings.get("overlay_mode", DEFAULT_MODE) or "").strip().lower()
        return STRIP if wanted == STRIP else RADAR

    def placement(self, win):
        """Size and position, kept on a screen that actually exists.

        Sized from the screen rather than fixed pixels: 900 wide is most of
        a 1080p monitor and a postage stamp on a 4K one. A saved position is
        honoured, but only if it still lands somewhere visible - unplug the
        monitor the overlay was dragged onto and it would otherwise come
        back off-screen and look broken.

        The radar is square and sits top-left, where nothing in the cockpit
        lives. The strip is wide and sits
        top-centre. They keep their own size but share one position, because
        a remembered position is a preference and not worth a settings row
        per shape.
        """
        try:
            screen_w = int(win.winfo_screenwidth())
            screen_h = int(win.winfo_screenheight())
        except Exception:
            screen_w, screen_h = 1920, 1080

        if self.mode() == RADAR:
            side = int(float(self.settings.get("overlay_radar_size", 0) or 0))
            if not side:
                side = max(260, min(int(min(screen_w, screen_h) * 0.34), 900))
            side = max(200, min(side, min(screen_w, screen_h)))
            width = height = side
            home = (int(screen_w * 0.02), int(screen_h * 0.05))
        else:
            default_w = max(640, min(int(screen_w * 0.55), 2200))
            default_h = max(110, int(default_w * 0.14))
            width = int(self.settings.get("overlay_width") or 0) or default_w
            height = int(self.settings.get("overlay_height") or 0) or default_h
            width = max(240, min(width, screen_w))
            height = max(70, min(height, screen_h))
            home = ((screen_w - width) // 2, int(screen_h * 0.04))

        saved_x = self.settings.get("overlay_x")
        saved_y = self.settings.get("overlay_y")
        if saved_x in (None, "") or saved_y in (None, ""):
            x, y = home
        else:
            x, y = int(saved_x), int(saved_y)
        # Keep at least a strip of it on screen.
        x = max(-width + 120, min(x, screen_w - 120))
        y = max(0, min(y, screen_h - 60))
        return width, height, x, y

    def apply_transparency(self):
        """Colour key and opacity, applied AFTER any ex-style change.

        Order matters and getting it wrong is invisible rather than loud.
        Windows drops a layered window's colour key and alpha whenever the
        WS_EX_LAYERED bit is written through SetWindowLongW, so these have
        to be (re)asserted afterwards or the window renders as nothing at
        all - no error, no clue, just an empty screen.
        """
        try:
            opacity = float(self.settings.get("overlay_opacity", 0.9))
        except (TypeError, ValueError):
            opacity = 0.9
        for win in self.windows():
            for name, value in PLATFORM.attributes(opacity):
                try:
                    win.attributes(name, value)
                except Exception:
                    pass                          # an older Tk; still usable
        # The hologram's own light was just written over: put it back.
        if self.holo_panel is not None:
            self.hologram_apply(force=True)

    def stepping_aside(self):
        """Whether the game has a map or a panel open just now and the boxes
        are to keep out of its way (1.204). Never while they are unlocked to
        be arranged. Never raises."""
        if not self.locked or not self.settings.get("overlay_step_aside", True):
            return False
        try:
            return int(getattr(getattr(self.app, "watcher", None), "gui_focus", 0) or 0) != 0
        except (TypeError, ValueError, AttributeError):
            return False

    def follow_game(self):
        """Put the boxes up while the game is in front, take them down when
        it is not, or while a map or a panel is open in it. True if they are
        up.

        Unlocked, they stay up whatever is in front: that is when they are
        being arranged, from EDSMT's own window. Where Windows cannot be
        asked, they stay up, as they always did.
        """
        wanted = True
        if self.locked and self.settings.get("overlay_only_over_game", True):
            front = foreground_is_game()
            wanted = True if front is None else front
        if wanted and self.stepping_aside():
            wanted = False
        if wanted != self._shown:
            for panel in self.panels.values():
                if panel.window is None:
                    continue
                try:
                    if wanted:
                        # Tk shows an override-redirect window without
                        # activating it, so the game keeps the keyboard.
                        panel.window.deiconify()
                        panel.window.lift()
                    else:
                        panel.window.withdraw()
                except Exception:
                    pass
            self._shown = wanted
            self.hologram_apply(force=True)
        if wanted:
            self.follow_screen()
        return wanted

    def follow_screen(self):
        """Put the boxes back in their places when the screen has changed
        size (a monitor unplugged, the game at another resolution): a box
        left where it was can be off the screen. True when it did."""
        win = next((p.window for p in self.panels.values() if p.window is not None), None)
        if win is None:
            return False
        size = self.screen(win)
        was, self._screen_size = getattr(self, "_screen_size", None), size
        if was is None or was == size:
            return False
        self.reposition()
        self.forget_drawn()
        return True

    # -- a word over the game, when a key is pressed -----------------------

    def flash(self, title, detail="", colour=None, seconds=FLASH_SECONDS):
        """Say what a key just did, over the game, for a few seconds.

        With the game in front, EDSMT's own status line cannot be seen, so a
        key pressed in the SRV used to do its work in silence. This is its
        answer: RIG 2 DOWN, SIGNAL 5 LOGGED, and the reason when it could
        not. Its own small window, so it shows whichever boxes are on -
        or none. Only over the game; with anything else in front it says
        nothing, and the app's status line has it.
        """
        if not self.settings.get("overlay_flash", True):
            return False
        # 1.204: in a headset the notice is seen there, whatever has the
        # front of the monitor.
        if foreground_is_game() is False and not getattr(self, "headset_up", False):
            return False
        win = self._flash_window()
        if win is None:
            return False
        canvas = self._flash_canvas
        width, height = 560, 74
        try:
            screen_w = int(win.winfo_screenwidth())
            screen_h = int(win.winfo_screenheight())
        except Exception:
            screen_w, screen_h = 1920, 1080
        win.geometry("%dx%d+%d+%d" % (width, height, (screen_w - width) // 2,
                                      int(screen_h * 0.16)))
        self.theme()
        colour = colour or ORANGE
        canvas.delete("all")
        canvas.create_rectangle(2, 2, width - 2, height - 2, fill=GLASS,
                                outline=colour, width=2)
        canvas.create_rectangle(2, 2, 10, height - 2, fill=colour, outline="")
        canvas.create_text(24, 24, anchor="w", fill=colour,
                           font=("Consolas", 17, "bold"), text=str(title)[:40])
        if detail:
            canvas.create_text(24, 52, anchor="w", fill=TEXT,
                               font=("Consolas", 11), text=str(detail)[:64])
        try:
            win.deiconify()
            win.lift()
        except Exception:
            return False
        if self._flash_job is not None:
            try:
                self.app.after_cancel(self._flash_job)
            except Exception:
                pass
        try:
            self._flash_job = self.app.after(int(seconds * 1000),
                                             self.end_flash)
        except Exception:
            self._flash_job = None
        return True

    def end_flash(self):
        self._flash_job = None
        if self._flash_win is not None:
            try:
                self._flash_win.withdraw()
            except Exception:
                self._flash_win = self._flash_canvas = None

    def _flash_window(self):
        """The flash's window, built once and kept, click-through."""
        win = self._flash_win
        try:
            if win is not None and win.winfo_exists():
                return win
        except Exception:
            pass
        win, canvas = self._hud_window()
        if win is None:
            return None
        self._flash_win, self._flash_canvas = win, canvas
        return win

    # -- the last rig warning, in the middle of the screen ---------------

    def alarm(self, title, detail="", clear=""):
        """A big warning triangle in the middle of the screen, over the game.

        For the one thing worth taking the middle of the screen for: a rig
        about to be destroyed. It stays up for as long as the app keeps
        asking - the app asks every tick while the danger lasts, and calls
        end_alarm the moment it is over, the rig is lost, or ALL UP is
        pressed. Over the game only, like the flash; red whatever the theme.
        """
        # 1.204: in a headset the notice is seen there, whatever has the
        # front of the monitor.
        if foreground_is_game() is False and not getattr(self, "headset_up", False):
            self.end_alarm()
            return False
        win = getattr(self, "_alarm_win", None)
        try:
            alive = win is not None and win.winfo_exists()
        except Exception:
            alive = False
        if not alive:
            win, canvas = self._hud_window()
            if win is None:
                return False
            self._alarm_win, self._alarm_canvas = win, canvas
        canvas = self._alarm_canvas
        width, height = 560, 430
        try:
            screen_w = int(win.winfo_screenwidth())
            screen_h = int(win.winfo_screenheight())
        except Exception:
            screen_w, screen_h = 1920, 1080
        win.geometry("%dx%d+%d+%d" % (width, height, (screen_w - width) // 2,
                                      (screen_h - height) // 2))
        canvas.delete("all")
        top, left, right, base = (width / 2.0, 12), (70, 300), (width - 70, 300), 300
        canvas.create_polygon(top[0], top[1], right[0], right[1], left[0], left[1],
                              fill=ALARM_RED, outline="#ffffff", width=4)
        canvas.create_text(width / 2.0, 200, text="!", fill="#ffffff",
                           font=("Consolas", 110, "bold"))
        canvas.create_rectangle(10, base + 14, width - 10, height - 8,
                                fill=GLASS, outline=ALARM_RED, width=3)
        # 1.204: with a third line the first two move up to make room for it.
        canvas.create_text(width / 2.0, base + (40 if clear else 48), text=str(title)[:26],
                           fill=ALARM_RED, font=("Consolas", 26, "bold"))
        if detail:
            canvas.create_text(width / 2.0, base + (75 if clear else 92), text=str(detail)[:44],
                               fill="#ffffff", font=("Consolas", 14, "bold"))
        if clear:
            canvas.create_text(width / 2.0, base + 102, text=fit_text(clear, width - 40, 11),
                               fill="#ffffff", font=("Consolas", 11), tags=("alarmclear",))
        try:
            win.deiconify()
            win.lift()
        except Exception:
            return False
        self._alarm_up = True
        return True

    # -- a hairline down the middle of the screen (1.204) -----------------

    def centre_line(self, rows, heading, target=None):
        """The centre line over the game: a hairline down the middle of the
        screen and, with something to drive to, the turn to it. Up only
        with its switch on, the boxes locked and the game in front; clicks
        go through it. True when it is up."""
        # Without click-through (Linux) it would be a solid box in the
        # middle of the screen, so there it is left off.
        if not self.settings.get("overlay_centre_line") or not self.locked \
                or not PLATFORM.click_through or self.stepping_aside() \
                or foreground_is_game() is False:
            self.end_centre_line()
            return False
        win = self._line_win
        try:
            alive = win is not None and win.winfo_exists()
        except Exception:
            alive = False
        if not alive:
            win, canvas = self._hud_window()
            if win is None:
                return False
            self._line_win, self._line_canvas = win, canvas
        canvas = self._line_canvas
        try:
            screen_w = int(win.winfo_screenwidth())
            screen_h = int(win.winfo_screenheight())
        except Exception:
            screen_w, screen_h = 1920, 1080
        width, height, x, y = CL.box(screen_w, screen_h,
                                     self.settings.get("centre_line_length", 34))
        what = CL.view(heading, CL.pick(rows, target, self.free_marks))
        drawn = (width, height, x, y, what["words"], what["on_it"])
        if drawn != getattr(self, "_line_drawn", None) or not self._line_up:
            self._line_drawn = drawn
            win.geometry("%dx%d+%d+%d" % (width, height, x, y))
            colour = GREEN_OK if what["on_it"] else ORANGE
            canvas.delete("all")
            mid = width / 2.0
            canvas.create_line(mid, CL.WORDS_PX, mid, height, fill=colour, width=1)
            for share in (0.25, 0.5, 0.75):
                tick = CL.WORDS_PX + (height - CL.WORDS_PX) * share
                canvas.create_line(mid - 5, tick, mid + 6, tick, fill=colour, width=1)
            if what["words"]:
                canvas.create_text(mid, CL.WORDS_PX / 2.0, text=what["words"], fill=colour,
                                   font=("Consolas", 11, "bold"))
        try:
            win.deiconify()
            win.lift()
        except Exception:
            return False
        self._line_up = True
        return True

    def end_centre_line(self):
        """Take the centre line down. Safe to call when it is not up."""
        self._line_up = False
        win = getattr(self, "_line_win", None)
        if win is not None:
            try:
                win.withdraw()
            except Exception:
                self._line_win = self._line_canvas = None

    def end_alarm(self):
        """Take the warning triangle down. Safe to call when it is not up."""
        self._alarm_up = False
        win = getattr(self, "_alarm_win", None)
        if win is not None:
            try:
                win.withdraw()
            except Exception:
                self._alarm_win = self._alarm_canvas = None

    def _hud_window(self):
        """A frameless, click-through, see-through window over the game.

        (window, canvas), or (None, None) where Tk will not make one. Shared
        by the flash and the rig alarm, which need exactly the same plumbing:
        topmost, never takes focus, never takes a click, and the chroma
        colour shows the game through it."""
        try:
            win = self.tk.Toplevel(self.app)
            win.withdraw()
            win.title("EDSMT")
            win.overrideredirect(True)
            win.attributes("-topmost", True)
            canvas = self.tk.Canvas(win, bg=CHROMA, highlightthickness=0, bd=0)
            canvas.pack(fill="both", expand=True)
        except Exception:
            return None, None
        if not PLATFORM.click_through:
            return win, canvas                    # Linux: a plain panel
        try:
            win.attributes("-transparentcolor", CHROMA)
        except Exception:
            pass
        try:
            import ctypes
            GWL_EXSTYLE, WS_EX_TRANSPARENT = -20, 0x20
            WS_EX_NOACTIVATE = 0x08000000
            user32 = ctypes.windll.user32
            win.update_idletasks()
            handle = self.handle(win)
            if handle:
                style = user32.GetWindowLongW(handle, GWL_EXSTYLE)
                user32.SetWindowLongW(handle, GWL_EXSTYLE,
                                      style | WS_EX_TRANSPARENT | WS_EX_NOACTIVATE)
            # The colour key again, after the style write - see
            # apply_transparency for why the order matters.
            win.attributes("-transparentcolor", CHROMA)
        except Exception:
            pass
        return win, canvas

    def hide(self):
        """Close every box. Where they were is NOT written down here.

        It used to be: each box measured itself on the way out and saved
        that. But the boxes are withdrawn whenever the game is not in front
        - which is exactly when Overlay off, Save, or Save and restart get
        pressed, from EDSMT's own window - and a withdrawn window measures
        as nonsense. Every theme change went through here and scrambled the
        layout people had spent time on. A box's place is saved when it is
        dropped after a drag, and nowhere else."""
        self.end_alarm()
        self.end_centre_line()
        for panel in list(self.panels.values()):
            panel.close()
        self.panels = {}
        self._shown = None
        # 1.202: the hologram's box stays when it is set to show whenever a
        # voice speaks; with the other boxes only, it goes with them.
        self.sync_hologram()
        if self.window is not None:
            try:
                self.window.destroy()
            except Exception:
                pass
        self.window = None
        self.canvas = None
        self._drawing = None

    def headset_boxes(self):
        """Every box that is up now, for showing somewhere a window cannot
        go (1.204): a list of (key, title, canvas, (x, y, width, height),
        (screen width, screen height), how solid 0-1, pictures by name).

        Where each box sits is taken from where it is kept, not asked of
        its window: a box withdrawn because the game is not in front
        measures as nonsense, and in a headset the game often is not. An
        empty list while the boxes step aside for a map or a panel."""
        found = []
        if self.stepping_aside():
            return found
        for key, panel in list(self.panels.items()):
            if not panel.alive():
                continue
            try:
                _w, _h, x, y = self.panel_geometry(key, panel.window)
                width, height = panel.size()
                screen = self.screen(panel.window)
            except Exception:
                continue
            found.append((key, PANEL_TITLE.get(key, key), panel.canvas,
                          (x, y, width, height), screen, 1.0, None))
        panel, state = self.holo_panel, self._holo_state
        if panel is not None and panel.alive() and state and state != ("down",):
            try:
                _w, _h, x, y = self.panel_geometry(HOLOGRAM, panel.window)
                width, height = panel.size()
                screen = self.screen(panel.window)
                opacity = float(self.settings.get("overlay_opacity", 0.9)) or 0.9
                solid = max(0.0, min(1.0, float(state[2]) / opacity))
                kept = self._holo_photo or {}
                pictures = ({str(kept.get("photo")): kept.get("picture")}
                            if kept.get("picture") is not None else None)
                found.append((HOLOGRAM, PANEL_TITLE[HOLOGRAM], panel.canvas,
                              (x, y, width, height), screen, solid, pictures))
            except Exception:
                pass
        for key, title, win, canvas, up, size, drop in (
                ("flash", "NOTICE", self._flash_win, self._flash_canvas,
                 self._flash_job is not None, (560, 74), 0.16),
                ("alarm", "WARNING", getattr(self, "_alarm_win", None),
                 getattr(self, "_alarm_canvas", None),
                 bool(getattr(self, "_alarm_up", False)), (560, 430), None)):
            if not up or win is None or canvas is None:
                continue
            screen = self.screen(win)
            y = (screen[1] - size[1]) // 2 if drop is None else int(screen[1] * drop)
            found.append((key, title, canvas,
                          ((screen[0] - size[0]) // 2, y, size[0], size[1]),
                          screen, 1.0, None))
        return found

    def theme(self):
        """Apply the commander's theme to this module's palette.

        Called before every redraw rather than once at startup: the theme
        can change while the overlay is up, and a HUD that needs a restart
        to change colour is a HUD that looks like the setting did nothing.
        """
        return apply_theme(worn_theme(self.settings),
                           self.settings.get("overlay_colour", ""))

    def refresh_settings(self, settings):
        """Take a changed settings dict, and act on it now.

        A panel switched on or off in Settings has to appear or disappear on
        Save, not at the next restart - "I ticked it and nothing happened"
        is indistinguishable from "it is broken".
        """
        self.settings = settings
        if not self.panels:
            # 1.202: with the boxes down, the hologram's own box still
            # follows its settings - there, or not, as they now say.
            self.sync_hologram()
            if self.window is None:
                return
            try:
                self.window.geometry("%dx%d+%d+%d" % self.placement(self.window))
            except Exception:
                pass
            return self.apply_click_through()

        wanted = self.active()
        for key in [k for k in self.panels if k not in wanted]:
            self.panels.pop(key).close()
        for key in wanted:
            if key not in self.panels:
                panel = Panel(self, key)
                try:
                    panel.open(self.tk, self.app)
                except Exception:
                    continue
                self.panels[key] = panel
        # Keep the panels in a fixed order, so "the first one" is a stable
        # thing to mean by "the overlay window".
        self.panels = {key: self.panels[key] for key in PANEL_ORDER
                       if key in self.panels}
        primary = next(iter(self.panels.values()), None)
        self.window = primary.window if primary else None
        self.canvas = primary.canvas if primary else None
        self.sync_hologram()
        self.reposition()
        self.apply_click_through()

    # -- the hologram (1.202) ------------------------------------------------

    def hologram_on(self):
        """Whether the hologram is switched on in Settings (it is unless it
        has been switched off)."""
        return (self.settings or {}).get("hologram", True) is not False

    def hologram_alone(self):
        """Whether the hologram is set to show whenever a voice speaks -
        in the ship and on foot too, with the other boxes down - and not
        only while the overlay is up. Never with the overlay switched off
        altogether: nothing is put over the game then."""
        settings = self.settings or {}
        return (self.hologram_on() and bool(settings.get("overlay_enabled", True))
                and HG.clean_when(settings.get("hologram_when")) == HG.WHEN_VOICE)

    def sync_hologram(self):
        """Have the hologram's box open or closed as the settings and the
        other boxes now stand: open with them, and without them too when it
        is set to show whenever a voice speaks."""
        if self.hologram_on() and (self.panels or self.hologram_alone()):
            self.open_hologram()
            self.hologram_apply(force=True)
        else:
            self.close_hologram()

    def open_hologram(self):
        """Open the hologram's box, out of sight until there is something
        to show in it."""
        if self.holo_panel is not None or not self.hologram_on() \
                or not (self.panels or self.hologram_alone()):
            return
        panel = Panel(self, HOLOGRAM)
        try:
            panel.open(self.tk, self.app)
        except Exception:
            return
        self.holo_panel = panel
        self._holo_photo = None
        self._holo_state = None
        self.hologram_apply(force=True)

    def close_hologram(self):
        panel, self.holo_panel = self.holo_panel, None
        self._holo_photo = None
        self._holo_state = None
        if panel is not None:
            panel.close()
        projector = self.holo_projector
        if projector is not None:
            try:
                projector.clear()
            except Exception:
                pass

    def set_projector(self, projector):
        """What makes a voice's films ready to show (hologram.Projector), or
        None for the sign whatever the voice. Handed over by the app."""
        self.holo_projector = projector
        self._holo_photo = None
        return self.hologram_apply(force=True)

    def set_hologram(self, view):
        """What to show right now (hologram.Timeline.view). Called many
        times a second while a voice speaks, and not at all otherwise: the
        window is touched only when what it shows has changed. True when it
        was."""
        self._holo_view = view if view is not None else HG.NOTHING
        return self.hologram_apply()

    def _holo_over_game(self):
        """For the hologram up without the other boxes: whether it may show
        this moment - with "only over the game" on, only while the game is
        the window in front, and not over a map or a panel. Windows is
        asked twice a second at most."""
        if self.stepping_aside():
            return False
        if not self.settings.get("overlay_only_over_game", True):
            return True
        now = time.monotonic()
        asked, answer = self._holo_front
        if asked is None or now - asked > 0.5:
            front = foreground_is_game()
            answer = True if front is None else bool(front)
            self._holo_front = (now, answer)
        return answer

    def _holo_layout(self, width, height):
        """How the box is laid out: (the frame's style, (x, y, width,
        height) of the part the film or the sign is drawn in, where the
        voice's name goes or None, how tall its band is)."""
        style = HG.clean_frame(self.settings.get("hologram_frame"))
        if style == HG.FRAME_NONE:
            return style, (2, 2, max(8, width - 4), max(8, height - 4)), None, 0
        band = max(12, int(round(height * 0.085)))
        if style == HG.FRAME_COMMS:
            return style, (4, band + 5, max(8, width - 8), max(8, height - band - 9)), (7, band // 2 + 2), band
        return (style, (6, 6, max(8, width - 12), max(8, height - 12 - band)),
                (width // 2, height - 6 - band // 2), band)

    def _holo_picture(self, view, box):
        """What the box shows for a view: (picture, x, y) for a film's
        frame; HG.WAIT while that is still being made; None for the sign.
        A film is shown in the overlay's own colour, as the game shows a
        hologram, unless that is switched off."""
        film, projector = view.film, self.holo_projector
        if not film or projector is None or self._holo_blind:
            return None
        try:
            colour = HG.key_rgb(ORANGE) if self.settings.get("hologram_tint", True) is not False else None
            found = projector.frame(film[0], film[1], (box[2], box[3]), HG.key_rgb(CHROMA), colour)
            if isinstance(found, tuple):
                return found[0], found[1] + box[0], found[2] + box[1]
            return found
        except Exception:
            return None           # no picture is the sign, never a fault over the game

    def _holo_sign(self, canvas, sign, theme, age, box, fresh):
        """Draw, or move on, what stands for a voice with no film: the
        sign's lines for this moment, in the overlay's own colours, with the
        see-through rows the game's holograms are drawn in."""
        side = min(box[2], box[3])
        left, top = box[0] + (box[2] - side) / 2.0, box[1] + (box[3] - side) / 2.0
        most = HG.sign_most(sign, theme)
        if fresh:
            thick = max(2.0, side / 80.0)
            for index in range(most):
                canvas.create_line(0, 0, 0, 0, fill=ORANGE, width=thick, state="hidden",
                                   tags=("s%d" % index, "sign"))
            for row in range(int(top), int(top + side) + 1, HG.scan_period(side)):
                canvas.create_line(left - 2, row, left + side + 2, row, fill=CHROMA, width=1, tags=("rows",))
        _index, lines = HG.sign_at(sign, theme, age)
        for index in range(most):
            if index < len(lines):
                weight, points = lines[index]
                canvas.coords("s%d" % index, *[value for x, y in points
                                               for value in (left + x * side, top + y * side)])
                canvas.itemconfigure("s%d" % index, fill=ORANGE if weight else DIM, state="normal")
            else:
                canvas.itemconfigure("s%d" % index, state="hidden")

    def _holo_show(self, canvas, found):
        """Put a film's frame in the box: the same Tk picture written over
        while the size is the same, so nothing is made anew each frame."""
        picture, x, y = found
        kept = self._holo_photo
        if kept is None or kept["size"] != picture.size:
            make = self.holo_make_photo
            if make is None:
                from PIL import ImageTk
                photo = ImageTk.PhotoImage(image=picture, master=self.app)
            else:
                photo = make(picture)
            canvas.delete("holo")
            canvas.create_image(x, y, anchor="nw", image=photo, tags=("holo",))
            canvas.tag_lower("holo")
            self._holo_photo = {"size": picture.size, "photo": photo, "picture": picture}
        else:
            kept["photo"].paste(picture)
            kept["picture"] = picture

    def hologram_apply(self, force=False):
        """Bring the hologram's window into line with what there is to show.

        Locked, it is up only while a voice speaks: the voice's film for
        what it is saying, or for a line with none the sign picked in
        Settings - after the game's target hologram, its scanner or a comms
        portrait - in the overlay's own colours and in the box picked there.
        Either one is drawn in from the top as it comes up, its light
        following the loudness and never quite steady, a bright line
        crossing it now and then. With nothing to show - or no sign wanted
        and no film - the window is withdrawn: it covers nothing and takes
        no click. Unlocked with the other boxes up, it is there in full with
        its handles, so it can be placed. True when the window was told
        anything."""
        panel = self.holo_panel
        if panel is None or panel.window is None or panel.canvas is None:
            return False
        view = self._holo_view
        boxes = bool(self.panels)
        arranging = boxes and not self.locked
        seen = (self._shown is not False) if boxes else self._holo_over_game()
        up = (arranging or view.alpha > 0.0) and seen
        sign = HG.clean_sign(self.settings.get("hologram_sign"))
        found, style, box, name_at, band, width, height = None, HG.FRAME_NONE, (0, 0, 8, 8), None, 0, 0, 0
        if up:
            if not panel.alive():
                # Something else took the window away: a new one, next time.
                self.close_hologram()
                self.open_hologram()
                return True
            width, height = panel.size()
            style, box, name_at, band = self._holo_layout(width, height)
            found = None if arranging else self._holo_picture(view, box)
            if found is None and sign == HG.SIGN_NONE:
                if arranging:
                    sign = HG.SIGN_TARGET         # something to see while it is placed
                else:
                    up = False                    # only a voice with films is shown
        if not up:
            if self._holo_state == ("down",) and not force:
                return False
            self._holo_state = ("down",)
            try:
                panel.window.withdraw()
            except Exception:
                pass
            return True
        level = view.level if view.speaking else 0.0
        kind = "sign" if found is None else ("wait" if found == HG.WAIT else "film")
        theme = str(view.theme or self.settings.get("voice_theme") or "")
        name = HG.caption(theme) if name_at is not None and theme else ""
        try:
            opacity = float(self.settings.get("overlay_opacity", 0.9))
        except (TypeError, ValueError):
            opacity = 0.9
        if arranging:
            solid, top, bottom, line, age = round(opacity, 2), 0.0, 1.0, None, 0.0
        else:
            solid = round(opacity * HG.shine(view.alpha) * HG.pulse(level) * HG.flicker(view.age), 2)
            top, bottom = HG.reveal(view.alpha, view.rising)
            # The bright line: at the edge of the picture while it is drawn
            # in or sinks away, and crossing it now and then after.
            line = HG.sweep(view.age) if view.alpha >= 1.0 else (bottom if view.rising else top)
            age = view.age
        cover = (int(round(top * height)), int(round(bottom * height)))
        line_y = None if line is None or kind == "wait" else min(height - 1, int(round(line * height)))
        what = id(found[0]) if kind == "film" else HG.sign_at(sign, theme, age)[0]
        scene = (kind, sign, style, name, width, height, arranging)
        state = (scene, what, solid, cover, line_y)
        old = self._holo_state
        if state == old and not force:
            return False
        self._holo_state = state
        canvas, win = panel.canvas, panel.window
        try:
            fresh = force or old is None or len(old) != 5 or old[0] != scene
            if fresh:
                self.theme()
                canvas.delete("all")
                self._holo_photo = None
                # In the overlay's own colours - the commander's HUD colours
                # where the theme follows the game - and the box picked.
                lettering = ("Consolas", drawn_size(max(7, int(round(band * 0.5)))), "bold")
                if style == HG.FRAME_CARD:
                    rounded_frame(canvas, width, height, ORANGE)
                    if name:
                        canvas.create_text(name_at[0], name_at[1], text=name, fill=ORANGE, font=lettering,
                                           tags=("name",))
                elif style == HG.FRAME_COMMS:
                    canvas.create_rectangle(1, 1, width - 2, height - 2, outline=ORANGE, width=1, tags=("frame",))
                    canvas.create_rectangle(1, 1, width - 2, band + 2, fill=ORANGE, outline=ORANGE, tags=("frame",))
                    if name:
                        canvas.create_text(name_at[0], name_at[1], text=name, anchor="w", fill=VOID,
                                           font=lettering, tags=("name",))
                if kind == "sign":
                    self._holo_sign(canvas, sign, theme, age, box, True)
                # What hides the part not drawn in yet (the key colour: it
                # is see-through), and the bright line.
                canvas.create_rectangle(0, 0, 0, 0, fill=CHROMA, outline="", state="hidden",
                                        tags=("cover",))
                canvas.create_line(0, 0, 0, 0, fill=ORANGE, width=2, state="hidden", tags=("sweep",))
                if arranging:
                    panel.chrome(width, height)
            if kind == "film":
                if fresh or old[1] != what:
                    try:
                        self._holo_show(canvas, found)
                    except Exception:
                        # The toolkit cannot show a picture here at all:
                        # the sign from now on, at the next look.
                        self._holo_blind = True
                        self._holo_state = None
                        return True
            elif kind == "sign" and not fresh and old[1] != what:
                self._holo_sign(canvas, sign, theme, age, box, False)
            if fresh or old[3] != cover:
                if cover[0] > 0:
                    canvas.coords("cover", 0, 0, width, cover[0])
                    canvas.itemconfigure("cover", state="normal")
                elif cover[1] < height:
                    canvas.coords("cover", 0, cover[1], width, height)
                    canvas.itemconfigure("cover", state="normal")
                else:
                    canvas.itemconfigure("cover", state="hidden")
                canvas.tag_raise("cover")
            if fresh or old[4] != line_y:
                if line_y is None:
                    canvas.itemconfigure("sweep", state="hidden")
                else:
                    canvas.coords("sweep", box[0], line_y, box[0] + box[2], line_y)
                    canvas.itemconfigure("sweep", state="normal")
                    canvas.tag_raise("sweep")
            if force or old is None or len(old) != 5:
                # Coming up. Tk shows an override-redirect window without
                # activating it, so the game keeps the keyboard. A click
                # must go through it the moment it is there, and the colour
                # key is put back after the style is written (see
                # apply_click_through).
                win.deiconify()
                win.lift()
                self._click_through([win], self.locked)
                for name, value in PLATFORM.attributes(solid):
                    try:
                        win.attributes(name, value)
                    except Exception:
                        pass                      # an older Tk; still usable
            elif old[2] != solid:
                win.attributes("-alpha", solid)
        except Exception:
            self._holo_state = None      # a window dying mid-draw: tried again at the next look
        return True

    def remember_position(self):
        """Keep where everything was put, so it comes back the same.

        Panels write fractions. The legacy overlay_x/overlay_y are still
        written for the primary window so a downgrade is not a disaster.
        """
        for panel in self.panels.values():
            panel.remember()
        if self.window is None:
            return
        try:
            self.settings["overlay_x"] = self.window.winfo_x()
            self.settings["overlay_y"] = self.window.winfo_y()
        except Exception:
            pass

    # -- windows plumbing ------------------------------------------------

    def apply_click_through(self):
        """Let clicks fall through to the game, or not.

        With this on the strip is scenery: you cannot drag it, but you also
        cannot accidentally click it instead of the game, which is what you
        want once it is positioned.

        WS_EX_LAYERED IS DELIBERATELY NOT TOUCHED. Tk sets it itself when
        -transparentcolor is applied, and owns the colour key that goes with
        it. Writing that bit again through SetWindowLongW invalidates the
        layered attributes, and a layered window with no colour key and no
        alpha draws nothing whatsoever. That is what made the overlay
        invisible on every machine it was tried on: the window was there,
        on top, the right size, drawing correctly - and completely
        transparent. Only WS_EX_TRANSPARENT gets flipped here.
        """
        windows = self.windows()
        if not windows:
            return
        if PLATFORM.click_through:
            self._click_through(windows, self.locked)
        # Belt and braces: even though the layered bit is untouched now,
        # re-asserting costs nothing and the failure it prevents is silent.
        self.apply_transparency()

    def _click_through(self, windows, wanted):
        """Flip WS_EX_TRANSPARENT on these windows, and nothing else."""
        if not PLATFORM.click_through:
            return
        try:
            import ctypes
            GWL_EXSTYLE, WS_EX_TRANSPARENT = -20, 0x20
            user32 = ctypes.windll.user32
            for win in windows:
                handle = self.handle(win)
                if not handle:
                    continue
                style = user32.GetWindowLongW(handle, GWL_EXSTYLE)
                if wanted:
                    style |= WS_EX_TRANSPARENT
                else:
                    style &= ~WS_EX_TRANSPARENT
                user32.SetWindowLongW(handle, GWL_EXSTYLE, style)
        except Exception:
            pass      # the window is not realised yet

    def handle(self, win=None):
        """The real top-level window handle.

        Tk's winfo_id() gives the frame it draws into, whose parent is the
        actual top-level window on Windows - but for an overrideredirect
        window GetParent can also answer 0 or the desktop, and setting
        styles on the desktop is a bad afternoon.
        """
        win = win if win is not None else self.window
        if win is None:
            return 0
        try:
            import ctypes
            user32 = ctypes.windll.user32
            child = win.winfo_id()
            parent = user32.GetParent(child)
            desktop = user32.GetDesktopWindow()
            if parent and parent != desktop:
                return parent
            return child
        except Exception:
            return 0

    def _grab(self, event):
        if self.settings.get("overlay_click_through", True):
            return
        self._drag = (event.x_root, event.y_root,
                      self.window.winfo_x(), self.window.winfo_y())

    def _move(self, event):
        if not self._drag:
            return
        sx, sy, wx, wy = self._drag
        self.window.geometry("+%d+%d" % (wx + event.x_root - sx,
                                         wy + event.y_root - sy))

    def _drop(self, _event):
        if self._drag:
            self._drag = None
            self.remember_position()

    # -- drawing ---------------------------------------------------------

    def panel_size(self):
        """How big the window really is, in pixels.

        "or default" is wrong here: an unmapped window answers 1, and 1 is
        truthy, so the whole tape used to be drawn into a single pixel. The
        planned size is the right answer while it is still coming up,
        because that is the size it is about to be.
        """
        if self._drawing is not None:
            return self._drawing.size()
        width = height = 0
        try:
            width = int(self.window.winfo_width())
            height = int(self.window.winfo_height())
        except Exception:
            pass
        if width > 1 and height > 1:
            return width, height
        try:
            planned_w, planned_h, _x, _y = self.placement(self.window)
        except Exception:
            planned_w, planned_h = (380, 380) if self.mode() == RADAR else (900, 120)
        return (width if width > 1 else planned_w,
                height if height > 1 else planned_h)

    def colour(self, commodity):
        """A commodity's colour, asked of the app.

        So a commodity is the same colour on the map and on the overlay.
        overlay.py cannot import edsmt.py - that would be a circle - so it
        goes through the window instead, and falls back to the accent colour
        when there is no window (the tests) or the app is older.
        """
        if hasattr(self.app, "colour_for"):
            try:
                return self.app.colour_for(commodity)
            except Exception:
                pass
        # ORANGE, not the raw setting: apply_theme has already folded any
        # hand-set overlay_colour into it, so reading the setting again here
        # is how a commodity ends up the one thing on screen still wearing
        # the old palette.
        return ORANGE

    def text_scale(self, key):
        """This box's text size from settings: 1.0 is as designed. Two
        sizes up while streamer mode's bigger text is on (1.10040)."""
        try:
            percent = float(self.settings.get("overlay_text_%s" % key, 100) or 100)
        except (TypeError, ValueError):
            return 1.0
        if self.settings.get("streamer_mode") and self.settings.get("streamer_big_text", True):
            percent = ST.step_up(percent, TEXT_SIZES)
        return percent / 100.0

    def draw(self, rows, heading, note="", body="", location="", site=None,
             survey=None, rigs=None, guide=None, target=None, only=None,
             cargo=None, hazard=None, rigplan=None, wing=None, zone=None,
             lines=None):
        """Redraw. Called from the same poll that moves the map.

        `rows` are Survey.near rows, measured from the commander. The three
        optional arguments are what the app knows and the rows do not:
        `body` the body name for the header, `location` which mining signal
        to centre on, and `site` that signal's own position as (east, north)
        metres from the commander. All three are optional on purpose - with
        none of them the radar works out the site centre from the deposits
        themselves, which is one fewer thing a commander has to place.

        `only` names the boxes to redraw and leaves the rest as they are -
        the app's fast loop redraws the compass and the scope ten times a
        second and everything else at its own pace.
        """
        # Kept so one box can be drawn again at once (redraw) - every call
        # carries the full set, whichever boxes `only` names.
        self._last_draw = ((rows, heading, note), dict(
            body=body, location=location, site=site, survey=survey, rigs=rigs,
            guide=guide, target=target, cargo=cargo, hazard=hazard,
            rigplan=rigplan, wing=wing, zone=zone, lines=lines))
        # 1.202: boxes whose picture has not changed are left as they are.
        given = TC.Texts(dict(rows=rows, heading=heading, note=note, body=body,
                              location=location, site=site, survey=survey, rigs=rigs,
                              guide=guide, target=target, cargo=cargo, hazard=hazard,
                              rigplan=rigplan, wing=wing, zone=zone, lines=lines))
        try:
            self.centre_line(rows, heading, target)
        except Exception:
            pass        # a hairline that cannot be drawn is not a fault
        context = None
        if self.panels:
            context = self.draw_context()
            if self.all_drawn(given, context, only) and self.follow_game():
                return
        # The survey area, if one is set: drawn by the scope and summed up
        # by STATUS. Kept rather than threaded through every draw call.
        self._survey = survey if isinstance(survey, dict) else None
        # A deposit picked in the app to be guided to: GO instead of NEXT on
        # the scope and STATUS, and first in TARGETS. None is nearest-first.
        self._target_id = str(target) if target else None
        # Where the rigs are from here. When "far" is set, every box carries
        # the warning - whichever boxes a commander has on, they see it.
        self._rigs = rigs if isinstance(rigs, dict) else None
        # The step the guide is on, worked out by the app - it is the one
        # that knows what has been logged, marked and sold.
        self._guide = guide if isinstance(guide, dict) else None
        # What is in the ship and the Rhino, during a session - STATUS shows
        # it so "is the ship full yet" is answered without leaving the SRV.
        self._cargo = cargo if isinstance(cargo, dict) else None
        # A reason to be careful on this body - high gravity - said on the
        # GUIDE and STATUS boxes for as long as you are on it.
        self._hazard = hazard if isinstance(hazard, dict) else None
        # The rig planner (beta): the traced edge and the pins for the rigs,
        # as east/north metres from the commander. The scope closes in on
        # them while the Rhino is near, and STATUS says which pin is next.
        self._plan = rigplan if isinstance(rigplan, dict) else None
        # The wing link (beta): the other Rhinos on this body and their rigs.
        self._wing = wing if isinstance(wing, dict) else None
        # The mining location you are in (1.10038): its number and top
        # finds, worked out by the app from your own and shared finds.
        # STATUS names it in place of the SITE label.
        self._zone = zone if isinstance(zone, dict) else None
        # The extra STATUS lines (1.10042): SRV fuel, t/h, merits.
        self._lines = lines if isinstance(lines, dict) else None
        # The signal being worked, and nothing else. A body can hold finds
        # thousands of kilometres apart, and the boxes used to list and point
        # at all of them: a scope sized to 50 km with 9,698 km arrows at its
        # rim, a NEAREST list of finds three thousand kilometres away. They
        # are counted, and the note says so.
        #
        # And only the signal you are AT. "RADAR ZOOM - only focus on the
        # signal source we are at": with the box still on a signal 40 km
        # back, the scope stretched to hold it and you, and read MAP RADIUS
        # 50 km. A signal further off than SIGNAL_REACH_M is not the one
        # being worked; the scope shows the ground round the SRV instead,
        # and says where that signal is.
        view = PV.signal_focus(rows, location, anchor=site,
                               near_m=PV.SIGNAL_REACH_M)
        self._elsewhere = len(view["away"])
        # Where the signal in the box is, when it is not the one you are at.
        # The scope's header says so; nothing else about it is drawn.
        self._far = view["far"]
        rows = view["here"]
        if view["far"]:
            site, location = None, ""
        if not rows and self._elsewhere and not view["far"]:
            note = ("nothing at signal %s yet - %d elsewhere on this body"
                    % (location, self._elsewhere)) if location else \
                   ("nothing here yet - %d elsewhere on this body"
                    % self._elsewhere)
        if self.panels and not self.follow_game():
            return
        if not self.panels:
            # The single-window path, still here because the overlay can be
            # driven without ever opening a Panel - that is how it is tested.
            if self.canvas is None:
                return
            self.theme()
            self.canvas.delete("all")
            width, height = self.panel_size()
            if self.mode() == RADAR:
                self.draw_radar(rows, heading, note, width, height,
                                body=body, location=location, site=site)
            else:
                self.draw_strip(rows, heading, note, width, height)
            self._rig_banner(width, height)
            return

        self.theme()
        gone = getattr(self.tk, "TclError", None)
        rebuilt = False
        fault = None
        for key, panel in list(self.panels.items()):
            if only is not None and key not in only:
                continue
            if not panel.alive():
                # Put it back rather than skip it. A box that vanished is a
                # box the commander switched on and still wants, and the
                # alternative is a HUD that silently loses a panel for the
                # rest of the session.
                panel.window = panel.canvas = None
                self.forget_drawn(key)
                try:
                    panel.open(self.tk, self.app)
                except Exception:
                    continue
                if not panel.alive():
                    continue
                rebuilt = True
            mark, sig = self.drawn_with(key, given, context)
            if mark.same(sig):
                continue
            self._drawing = panel
            set_text_scale(self.text_scale(key))
            set_dpi(tk_dpi(panel.canvas))
            self.check_scaling(panel.canvas)
            width, height = panel.size()
            # A shaped box is drawn through its shape (1.10039); a flat one
            # is drawn on its own canvas, exactly as before - wrap() hands
            # back the canvas itself when there is no shape.
            self.canvas = scaled_canvas(
                WP.wrap(panel.canvas, self.shape(key), width, height),
                self.text_scale(key),
                shadow=bool(self.settings.get("overlay_text_shadow")))
            set_measure(self._real_measure)
            try:
                self.canvas.delete("all")
                if key == RADAR:
                    self.draw_radar(rows, heading, note, width, height,
                                    body=body, location=location, site=site)
                elif key == STRIP:
                    self.draw_strip(rows, heading, note, width, height)
                elif key == TARGETS:
                    self.draw_targets(rows, heading, width, height, body)
                elif key == STATUS:
                    self.draw_status(rows, heading, width, height, body,
                                     location, note, site)
                elif key == DEPOSIT:
                    self.draw_deposit(rows, heading, width, height, body,
                                      location, site)
                elif key == GUIDE:
                    self.draw_guide(width, height)
                elif key == CARD:
                    self.draw_card(rows, heading, width, height, body)
                self._rig_banner(width, height)
                if not self.locked:
                    panel.chrome(width, height)
                mark.drawn(sig)
            except Exception as exc:
                # Only a window dying mid-draw is forgiven here, and only
                # for this box: it is dropped and rebuilt on the next tick.
                # Anything else is a real bug and goes to crash.log as before.
                if gone is None or not isinstance(exc, gone):
                    # 1.204: the other boxes are still drawn, then it is
                    # raised. This one is not marked as drawn, so the next
                    # draw tries it again.
                    fault = fault or exc
                    continue
                panel.window = panel.canvas = None
        self._drawing = None
        set_text_scale(1.0)
        set_dpi(1.0)
        set_measure(None)
        if rebuilt:
            self.apply_click_through()
            self.apply_transparency()
        primary = next((p for p in self.panels.values() if p.canvas), None)
        self.window = primary.window if primary else None
        self.canvas = primary.canvas if primary else None
        if fault is not None:
            raise fault

    def draw_strip(self, rows, heading, note, width, height):
        """The compass tape: which way to turn, and how far."""
        canvas = self.canvas
        self._backdrop(width, height)
        span = float(self.settings.get("overlay_span_deg", DEFAULT_SPAN_DEG))
        limit = int(self.settings.get("overlay_targets", 6))
        accent = ORANGE
        dim = "#8a5a2c"

        # Low enough that N, E, S and W sit inside the box. At 26 their tops
        # were cut off by the top edge on every screen (#169).
        baseline = em(30)
        canvas.create_line(0, baseline, width, baseline, fill=dim)

        # Where the rigs' own labels will be written, found first: a compass
        # letter under one is left off, as it is at the ends of the tape.
        rig_marks = rig_tape_marks(self._rigs, heading, width, span)
        for mark in rig_marks:
            label = format_range(mark["range_m"])
            if mark.get("commodity"):
                label = "%s %s" % (mark["commodity"][:8], label)
            if mark["offscreen"]:
                label = ("< " + label) if mark["offset"] < 0 else (label + " >")
            mark["text"] = label
            wide = text_box(label, 8)[0]
            if mark["x"] < width / 2.0:
                mark["left"] = mark["x"] + em(10)
                mark["right"] = mark["left"] + wide
            else:
                mark["right"] = mark["x"] - em(10)
                mark["left"] = mark["right"] - wide
        # The nearest rig's words first; one that would be written over
        # them is left to its numbered square.
        written = []
        for mark in sorted(rig_marks, key=lambda m: m["range_m"]):
            mark["worded"] = not any(mark["left"] < other["right"] + 4
                                     and mark["right"] > other["left"] - 4
                                     for other in written)
            if mark["worded"]:
                written.append(mark)
        rig_marks = [dict(m, left=m["left"] if m["worded"] else m["x"],
                          right=m["right"] if m["worded"] else m["x"])
                     for m in rig_marks]

        for mark in cardinal_marks(heading, width, span):
            tall = 12 if mark["major"] else 6
            canvas.create_line(mark["x"], baseline - tall, mark["x"], baseline,
                               fill=accent if mark["major"] else dim)
            if mark["label"]:
                # A letter whose tick is near an end is left off rather
                # than drawn half over the edge: at 200% "NW" hung off the
                # left of the box. The tick still shows where it is.
                half = text_box(mark["label"], 11)[0] / 2.0
                if mark["x"] - half < 1 or mark["x"] + half > width - 1:
                    continue
                # And off the top or the bottom: in a strip squashed short
                # at the very largest sizes the letters no longer fit at all.
                rise = text_box(mark["label"], 11)[1] / 2.0
                letter_y = baseline - tall - em(8)
                if letter_y - rise < -1 or letter_y + rise > height + 1:
                    continue
                if any(mark["x"] + half > rig["left"] - 2
                       and mark["x"] - half < rig["right"] + 2
                       for rig in rig_marks):
                    continue
                canvas.create_text(mark["x"], letter_y,
                                   text=mark["label"], fill=accent,
                                   font=("Consolas", 11, "bold"))

        # where you are pointing
        centre = width / 2.0
        canvas.create_polygon(centre, baseline + 9, centre - 7, baseline + 1,
                              centre + 7, baseline + 1, fill="#37c6d4", outline="")

        marks = target_marks(rows, heading, width, span, limit)
        for mark in marks:
            label = "%s %s %s" % (turn_arrow(mark["offset"]),
                                  mark["commodity"][:14],
                                  format_range(mark["range_m"]))
            if mark["rigs"]:
                label += " %sR" % mark["rigs"]
            mark["text"] = label
            wide = text_box(label, 11)[0]
            if mark["x"] < width / 2:
                mark["left"], mark["right"] = mark["x"], mark["x"] + wide
            else:
                mark["left"], mark["right"] = mark["x"] - wide, mark["x"]
        for mark in stack_labels(marks):
            row = mark.get("row", 0)
            y = baseline + em(22) + row * em(20)
            if y + text_box("M", 11)[1] / 2.0 > height - 1:
                continue
            colour = self.colour(mark["commodity"])
            label = mark["text"]
            if not mark["offscreen"]:
                canvas.create_line(mark["x"], baseline + 2, mark["x"], y - em(8),
                                   fill=colour)
            anchor = "w" if mark["x"] < width / 2 else "e"
            canvas.create_text(mark["x"], y, text=label, fill=colour,
                               anchor=anchor, font=("Consolas", 11, "bold"))

        # The rigs, on the tape itself: numbered squares where they are,
        # amber, red past the warning distance. Past the Contacts panel's
        # reach the tape is the only thing still pointing at them.
        for mark in rig_marks:
            # In the colour of what it is mining, so the tape says which rig
            # is on which deposit; red round the edge past the warning.
            what = mark.get("commodity") or ""
            tint = self.colour(what) if what else AMBER
            colour = RED if mark["far"] else tint
            x, y = mark["x"], baseline
            half = em(7) + (2 if len(str(mark.get("label") or "")) > 1 else 0)
            canvas.create_rectangle(x - half, y - em(7), x + half, y + em(7),
                                    fill=GLASS, outline=colour, width=2,
                                    tags=("rigtape",))
            canvas.create_text(x, y, text=mark.get("label") or str(mark["n"]),
                               fill=colour,
                               font=("Consolas", 8, "bold"), tags=("rigtape",))
            if not mark["worded"]:
                continue
            label = mark["text"]
            right = x < width / 2.0
            # Its foot on the top edge of the squares, so the words run over
            # no other rig's numbered square whatever the height of the font.
            canvas.create_text(x + (em(10) if right else -em(10)), y - em(7),
                               anchor="sw" if right else "se", text=label,
                               fill=colour, font=("Consolas", 8, "bold"),
                               tags=("rigtape",))

        # The rig planner's next pin on the tape too (1.10032): the scope
        # shows the pins from above, the tape says which way to turn for the
        # next one - an amber diamond, pinned to the near end with an arrow
        # when it is behind you.
        planned = getattr(self, "_plan", None) or {}
        pin = planned.get("next_pin") if not planned.get("tracing") else None
        if pin:
            try:
                bearing = (float(heading) + float(pin.get("offset") or 0.0)) % 360.0
                x = tape_x(heading, bearing, width, span)
                offscreen = x is None
                if offscreen:
                    x = 16.0 if float(pin.get("offset") or 0.0) < 0 else width - 16.0
                y = baseline
                canvas.create_polygon(x, y - 8, x + 8, y, x, y + 8, x - 8, y,
                                      fill=GLASS, outline=AMBER, width=2,
                                      tags=("pintape",))
                label = "P%d %s" % (pin["n"], format_range(pin["range_m"]))
                if offscreen:
                    label = ("< " + label) if float(pin.get("offset") or 0) < 0 \
                        else (label + " >")
                right = x < width / 2.0
                canvas.create_text(x + (em(11) if right else -em(11)), y + em(12),
                                   anchor="w" if right else "e", text=label,
                                   fill=AMBER, font=("Consolas", 9, "bold"),
                                   tags=("pintape",))
            except (KeyError, TypeError, ValueError):
                pass

        self._guidance_tape(canvas, heading, width, height, baseline, span)

        if note:
            canvas.create_text(6, height - 8, text=note, fill=dim, anchor="sw",
                               font=("Consolas", 9))
        if not self.locked:
            canvas.create_text(width - 6, height - 8, text=self.key_hint(),
                               fill=dim, anchor="se", font=("Consolas", 9))

    # -- the two list panels ---------------------------------------------

    def ranked(self, rows, heading, limit=12, guided=True):
        """The finds, nearest first, with the turn worked out.

        Worked-out deposits sort after live ones rather than disappearing:
        knowing a patch is stripped is worth knowing, and driving back to
        one you already mined is the mistake this tool exists to stop.
        With `guided`, the deposit picked to be guided to comes first.
        """
        wanted = getattr(self, "_target_id", None) if guided else None
        ranked = []
        for row in rows or []:
            deposit = row.get("deposit") or {}
            try:
                range_m = float(row.get("range_m") or 0.0)
                bearing = float(row.get("bearing") or 0.0)
            except (TypeError, ValueError):
                continue
            spent = str(deposit.get("amount") or "").strip().lower() == "depleted"
            ranked.append({
                "commodity": str(row.get("commodity")
                                 or deposit.get("commodity") or "deposit"),
                "range_m": range_m,
                "bearing": bearing,
                "offset": relative_bearing(heading, bearing),
                "rigs": str(deposit.get("rigs") or "").strip(),
                "spent": spent,
                "target": bool(wanted) and str(deposit.get("id") or "") == wanted,
            })
        ranked.sort(key=lambda item: (not item["target"], item["spent"],
                                      item["range_m"]))
        return ranked[:max(0, int(limit))]

    def draw_targets(self, rows, heading, width, height, body=""):
        """A plain list: what is near, which way, how far, how many rigs.

        The scope shows a patch and the tape shows a heading. Neither of
        them answers "what is the next thing worth driving to" without
        being read, and that is the question being asked.
        """
        canvas = self.canvas
        top = HANDLE_PX + 2 if not self.locked else 4
        # Never higher than half its own height below the top, or its top
        # is cut off at the very largest sizes.
        canvas.create_text(6, top + max(em(6), text_box("M", 10)[1] / 2.0),
                           anchor="w", fill=TEXT,
                           font=("Consolas", 10, "bold"),
                           text=fit_text("NEAREST  %s" % (body or "")[:18],
                                         width - 12, 10))
        canvas.create_line(4, top + em(16), width - 4, top + em(16), fill=RULE)

        # The strip along the bottom is the shape of the money on this body -
        # one bar per commodity, height by what it is worth. A count of dots
        # says nothing about that: six rigs of a cheap metal draw the same
        # picture as six rigs of a gemstone.
        prices = self.prices()
        bar_h = 22 if height >= 190 else 0
        line_h = em(16)
        room = max(0, int((height - (top + em(26)) - bar_h) // line_h))
        found = self.ranked(rows, heading, limit=room)
        if not found:
            canvas.create_text(6, top + em(30), anchor="w", fill=DIM,
                               font=("Consolas", 9),
                               text="nothing logged here yet")
            return
        if bar_h:
            worth = {}
            for row in rows or []:
                name = str(row.get("commodity")
                           or (row.get("deposit") or {}).get("commodity") or "")
                if name:
                    worth[name] = worth.get(name, 0) + PV.deposit_value(row, prices)
            bars = sorted(((n, v) for n, v in worth.items() if v > 0),
                          key=lambda pair: -pair[1])[:8]
            if bars:
                value_bars(canvas, 6, height - bar_h - 10, width - 12,
                           bar_h - 8, bars, colour=ORANGE, floor=height - 1)
        for index, item in enumerate(found):
            y = top + em(26) + index * line_h
            colour = FAINT if item["spent"] else self.colour(item["commodity"])
            tail = format_range(item["range_m"])
            if item["rigs"]:
                tail += "  %sR" % item["rigs"]
            if item["spent"]:
                tail = "mined"
            canvas.create_text(6, y, anchor="w", fill=colour,
                               font=("Consolas", 10, "bold"),
                               text=fit_text("%s %s" % (turn_arrow(item["offset"]),
                                                        item["commodity"][:13]),
                                             width - 18 - text_box(tail, 10)[0], 10))
            canvas.create_text(width - 6, y, anchor="e", fill=colour,
                               font=("Consolas", 10), text=tail)
        self._brackets(width, height)

    def draw_card(self, rows, heading, width, height, body=""):
        """The reference card (1.204): the rigs that are down, always in
        the order of their numbers; the top patches; and what is on this
        body with what the last market seen pays for it. What goes on it
        is worked out in refcard; this only puts it on the box."""
        canvas = self.canvas
        top = HANDLE_PX + 2 if not self.locked else 4
        canvas.create_text(6, top + max(em(6), text_box("M", 10)[1] / 2.0),
                           anchor="w", fill=TEXT, font=("Consolas", 10, "bold"),
                           text=fit_text("REFERENCE  %s" % (body or "")[:18],
                                         width - 12, 10))
        canvas.create_line(4, top + em(16), width - 4, top + em(16), fill=RULE)
        line_h = em(15)
        first = top + em(27)
        room = max(0, int((height - first - 4) // line_h) + 1)
        prefs = self._map_prefs()
        lines = RC.sections(rows, self.prices(), getattr(self, "_rigs", None),
                            lines=room, radius_m=prefs.get("golden_radius_m"))
        for index, line in enumerate(lines):
            y = first + index * line_h
            if line[0] == RC.HEAD:
                canvas.create_text(6, y, anchor="w", fill=DIM,
                                   font=("Consolas", 8, "bold"),
                                   text=fit_text(line[1], width - 12, 8),
                                   tags=("cardhead",))
                continue
            if line[0] == RC.NOTE:
                canvas.create_text(6, y, anchor="w", fill=DIM, font=("Consolas", 9),
                                   text=fit_text(line[1], width - 12, 9))
                continue
            _kind, left, right, kind, name = line
            if kind == "far":
                colour = RED
            elif kind == "patch":
                colour = GOLD
            elif kind == "mineral" or name:
                colour = self.colour(name)
            else:
                colour = AMBER
            canvas.create_text(width - 6, y, anchor="e", fill=colour,
                               font=("Consolas", 9), text=right, tags=("cardrow",))
            canvas.create_text(6, y, anchor="w", fill=colour,
                               font=("Consolas", 9, "bold"),
                               text=fit_text(left, width - 20 - text_box(right, 9)[0], 9),
                               tags=("cardrow",))
        self._brackets(width, height)

    def draw_guide(self, width, height):
        """What to do next, the key that does it, and how far along you are.

        The app decides the step from what it can see - the DSS, the ground,
        a logged signal, a border, a marked deposit, rigs, the hold, a sale -
        so the guide moves on by itself as the work gets done, and a step
        already done is never asked for.
        """
        canvas = self.canvas
        guide = getattr(self, "_guide", None) or {}
        top = HANDLE_PX + 4 if not self.locked else 6
        total = int(guide.get("total") or 0)
        step = int(guide.get("step") or 0)
        # Progress as pips: how much is left is a shape, not a sum. The
        # title gets the room the pips leave, and says less when that is
        # short - at 200% on a small screen it ran under them and off the
        # box.
        pip = em(7)
        pips = total * (pip + 4) if total else 0
        title = "EDSMT GUIDE  %d/%d" % (step, total) if total else "EDSMT GUIDE"
        if total and text_box(title, 9)[0] > width - 16 - pips - em(6):
            title = "GUIDE %d/%d" % (step, total)
        if total and text_box(title, 9)[0] > width - 16 - pips - em(6):
            # No room for both: the words say how far along, so the pips go.
            pips = 0
        room = width - 16 - pips - (em(6) if pips else 0)
        canvas.create_text(8, top + em(8), anchor="w", fill=DIM,
                           font=("Consolas", 9, "bold"),
                           text=fit_text(title, room, 9))
        if total and pips:
            x = width - 8 - pips
            for index in range(total):
                colour = ORANGE if index < step - 1 else (
                    AMBER if index == step - 1 else RULE)
                canvas.create_rectangle(x, top + em(5), x + pip,
                                        top + em(5) + pip,
                                        fill=colour, outline="", tags=("pip",))
                x += pip + 4
        canvas.create_line(6, top + em(18), width - 6, top + em(18), fill=RULE)
        self._hazard_bar(width, height)
        title = str(guide.get("title") or "Waiting for the game")
        canvas.create_text(8, top + em(34), anchor="w", fill=ORANGE,
                           font=("Consolas", 13, "bold"),
                           text=fit_text(title[:30], width - 16, 13),
                           tags=("guide-title",))
        detail = str(guide.get("detail") or "")[:160]
        following = str(guide.get("next") or "")
        following = following if following and height >= top + em(118) else ""
        # As many wrapped lines as the box has room for above the "then:"
        # line, and a mark where it stops - at a large text size the box
        # ends before the sentence does.
        floor = height - 4 - (text_box("M", 9)[1] + 4 if following else 0)
        per_line = max(1, int(max(60, width - 16)
                              // max(1.0, text_box("M" * 10, 10)[0] / 10.0)))
        lines = int((floor - (top + em(50))) // max(1.0, text_box("M", 10)[1]))
        if detail and lines < 1:
            detail = ""
        elif len(detail) > per_line * lines:
            detail = detail[:max(0, per_line * lines - per_line // 2 - 1)].rstrip() + "~"
        if detail:
            canvas.create_text(8, top + em(50), anchor="nw", fill=TEXT,
                               font=("Consolas", 10), width=max(60, width - 16),
                               text=detail, tags=("guide-detail",))
        if following:
            canvas.create_text(8, height - 8, anchor="sw", fill=DIM,
                               font=("Consolas", 9),
                               text=("then: " + following)[:48],
                               tags=("guide-next",))

    def _hazard_bar(self, width, height):
        """HIGH GRAVITY across the foot of a box, in the alarm red.

        Over the bottom of the box rather than beside anything, so it
        cannot be missed and cannot be printed over."""
        hazard = getattr(self, "_hazard", None)
        if not hazard or not hazard.get("text"):
            return False
        canvas = self.canvas
        tall = em(18)
        # Red by default; a rig to pick up is the one cue that is good news
        # (1.10034: COLLECT RIG n) and carries its own colour.
        fill = str(hazard.get("colour") or ALARM_RED)
        canvas.create_rectangle(2, height - tall - 2, width - 2, height - 2,
                                fill=fill, outline=fill, tags=("hazard",))
        canvas.create_text(width / 2.0, height - 2 - tall / 2.0,
                           fill="#000000" if hazard.get("kind") == "collect" else "#ffffff",
                           font=("Consolas", 10, "bold"), tags=("hazard",),
                           text=fit_text("/!\\ " + str(hazard["text"]),
                                         width - 12, 10))
        return True

    def _cargo_text(self):
        """"SHIP 233/256t  RHINO 12t", or "" outside a session."""
        cargo = getattr(self, "_cargo", None)
        if not cargo:
            return ""
        bits = []
        ship = cargo.get("ship_t")
        if ship is not None:
            capacity = cargo.get("capacity")
            bits.append("SHIP %d%st" % (int(ship), "/%d" % int(capacity)
                                        if capacity else ""))
        rhino = cargo.get("rhino_t")
        if rhino is not None:
            bits.append("RHINO %dt" % int(rhino))
        return "  ".join(bits)

    def _hold_card(self, width, height):
        """The ship's hold card, along the foot of the STATUS box while in
        the Rhino (1.10035, #240): what is in the ship against what it holds,
        a fill bar, HOLD FULL, the loads left - or, when this session has not
        seen the ship's hold, how much the Rhino has unloaded and that the total is
        counted from transfers, not a total that would be a guess. False when there
        is no card to draw."""
        card = (getattr(self, "_cargo", None) or {}).get("hold")
        if not isinstance(card, dict) or not card.get("title"):
            return False
        canvas = self.canvas
        state = card.get("state")
        tint = {"full": RED, "near": AMBER, "unknown": AMBER}.get(state, GREEN_OK)
        text = card["title"] + "  " + card["detail"]
        if card.get("known") and card.get("trip_t"):
            text += "  UNLOADED %dt" % int(card["trip_t"])
        rhino = card.get("rhino_t")
        if rhino is None:
            rhino = (getattr(self, "_cargo", None) or {}).get("rhino_t")
        if rhino is not None:
            text += "  RHINO %dt" % int(rhino)
        bar = card.get("fraction")
        room = width - 24
        if bar is not None:
            # The bar under the words, the width of the box less its margin.
            x0, x1 = 12, width - 12
            y1 = height - 4
            y0 = y1 - 5
            canvas.create_rectangle(x0, y0, x1, y1, outline=RULE, fill="",
                                    tags=("hold",))
            fill_to = x0 + (x1 - x0) * float(bar)
            if fill_to > x0:
                canvas.create_rectangle(x0, y0, fill_to, y1, outline=tint,
                                        fill=tint, tags=("hold",))
            base = y0 - 3
        else:
            base = height - 6
        canvas.create_text(width / 2.0, base, anchor="s", fill=tint,
                           font=("Consolas", 9, "bold"),
                           text=fit_text(text, room, 9), tags=("hold",))
        # Where the card starts, for whatever is drawn above it.
        self._hold_top = base - text_box("M", 9)[1]
        return True

    def draw_status(self, rows, heading, width, height, body="", location="",
                    note="", site=None):
        """One line of context, and one line of what to do next.

        Small enough to tuck under the radar in the cockpit, and the only
        panel that says which keys log a site and a deposit - the two
        things a new commander cannot guess.
        """
        canvas = self.canvas
        rows = list(rows or [])
        top = HANDLE_PX + 2 if not self.locked else 3
        found = PV.site_centre(rows, location or None)
        rigs = 0
        for row in rows:
            try:
                rigs += int(str((row.get("deposit") or {}).get("rigs") or 0))
            except (TypeError, ValueError):
                pass
        count = "%d DEP  %dR" % (len(rows), rigs)
        canvas.create_text(6, top + em(8), anchor="w", fill=TEXT,
                           font=("Consolas", 10, "bold"),
                           text=fit_text((body or self._body_of(rows) or "-")[:24],
                                         width - 24 - text_box(count, 10)[0], 10))
        canvas.create_text(width - 6, top + em(8), anchor="e", fill=AMBER,
                           font=("Consolas", 10, "bold"), text=count)
        canvas.create_line(4, top + em(18), width - 4, top + em(18), fill=RULE)
        # What the patch is worth, stated as an estimate, because the price
        # is the part nobody can promise. A tall STATUS box gets the full
        # readout; a short one keeps the line that answers "is this trip
        # worth making" and drops the rest.
        readout_end = 0
        if height >= top + em(78):
            worth = PV.value_of(rows, self.prices())
            tail = ("" if not worth["unpriced"]
                    else "  +%d unpriced" % worth["unpriced"])
            readout_end = text_box("M", 10)[1] / 2.0 + readout_rows(
                canvas, 6, top + em(48), width - 12, [
                ("est. value", "%s Cr%s" % (money(worth["credits"]), tail)),
                ("route", format_range(PV.drive_route(rows)["total_m"])),
            ])

        # The extra lines (1.10042): a row each under the readout when the
        # box has room for all of them. When it has not - the box as it
        # comes, or a large text size - they are drawn as one short line
        # lower down, so a line that is switched on is never left off
        # without a word.
        extra = SL.rows(getattr(self, "_lines", None))
        brief = ("", False)
        if extra:
            first = top + em(48) + (2 * em(17) if readout_end else 0)
            room = (int((height - em(34) - first) // em(17)) + 1
                    if height >= top + em(78) else 0)
            if room >= len(extra):
                readout_end = text_box("M", 10)[1] / 2.0 + readout_rows(
                    canvas, 6, first, width - 12, extra)
            else:
                brief = SL.compact(getattr(self, "_lines", None))
        # Whether the bottom row will be there, known before the second line
        # is laid out: with no bottom row the short line takes the key hint's
        # place on the second line.
        low_row = height - em(6) - em(12) >= max(top + em(30) + em(8),
                                                 readout_end + 2)

        nearest = self.ranked(rows, heading, limit=1)
        planned = getattr(self, "_plan", None) or {}
        pin = planned.get("next_pin") if planned.get("near") else None
        # The right-hand end first, so the left-hand line is cut to what is
        # left: at a large text size the two used to run into each other.
        left = None
        if pin:
            # A pin from another commander's layout says so (#218).
            left = ("%sPIN %d %s %s  (%d/%d)" % (
                "SHARED " if planned.get("shared") else "WING " if planned.get("wing") else "",
                pin["n"], turn_arrow(pin.get("offset", 0.0)),
                format_range(pin["range_m"]), planned.get("done", 0),
                len(planned.get("pins") or [])), AMBER, 10, True)
        elif nearest:
            item = nearest[0]
            left = ("%s %s %s %s" % (
                "GO" if item["target"] else "NEXT", turn_arrow(item["offset"]),
                item["commodity"][:12], format_range(item["range_m"])),
                self.colour(item["commodity"]), 10, True)
        elif note:
            left = (note[:40], DIM, 9, False)
        rigs = getattr(self, "_rigs", None)
        if rigs:
            # How many rigs are down and how far the farthest is, instead of
            # the key hint, while any are down.
            right = "%dR  FAR %s %s" % (
                int(rigs.get("count") or 0),
                turn_arrow(float(rigs.get("offset") or 0)),
                format_range(rigs.get("range_m")))
            right_colour, right_font = (RED if rigs.get("far") else AMBER,
                                        ("Consolas", 9, "bold"))
        elif brief[0] and not low_row:
            # No bottom row to carry the short line: it has the key hint's
            # place, cut to what the left-hand line leaves.
            right_colour, right_font = (RED if brief[1] else AMBER,
                                        ("Consolas", 9, "bold"))
            need = text_box(left[0], left[2])[0] if left else 0
            right = fit_text(brief[0], max(0, width - 18 - need), 9)
            if len(right) < 6:
                right = ""
            else:
                brief = ("", False)
        else:
            right_colour, right_font = FAINT, ("Consolas", 9)
            # The key hint gives way first: down to the two keys a new
            # commander cannot guess, then, if even that would take more than
            # half a box the left-hand line cannot share, altogether.
            need = text_box(left[0], left[2])[0] if left else 0
            right = self.key_hint(short=True)
            if need + text_box(right, 9)[0] + 18 > width:
                right = self.key_hint(short=True, essential=True)
            if need + text_box(right, 9)[0] + 18 > width \
                    and text_box(right, 9)[0] > (width - 12) * 0.5:
                right = ""
        room = width - 18 - (text_box(right, 9)[0] if right else 0)
        # A short box at a large text size has room for one line: the
        # second is left off rather than drawn half out of the box.
        if top + em(30) + text_box("M", 10)[1] / 2.0 > height:
            left = right = None
        if left:
            text, colour, size, bold = left
            canvas.create_text(6, top + em(30), anchor="w", fill=colour,
                               font=("Consolas", size, "bold") if bold
                               else ("Consolas", size),
                               text=fit_text(text, room, size))
        if right:
            canvas.create_text(width - 6, top + em(30), anchor="e",
                               fill=right_colour, font=right_font, text=right)
        # The bottom row only when it clears the second line, and the
        # readout when there is one.
        bottom_room = height - em(6) - em(12) >= max(top + em(30) + em(8),
                                                     readout_end + 2)
        # The hold card is drawn first, so the two small lines under the box
        # know where it starts: they sit above it, and are left off when
        # there is no room above it, rather than printed through it.
        carded = self._hold_card(width, height) if bottom_room else False
        base = height - 6
        side_room = bottom_room
        if carded:
            base = getattr(self, "_hold_top", height - 6) - 3
            side_room = base - text_box("M", 8)[1] >= max(top + em(30) + em(8),
                                                          readout_end + 2)
        survey = getattr(self, "_survey", None)
        swept = survey.get("percent") if survey else None
        zone = getattr(self, "_zone", None)
        if side_room and brief[0]:
            # The short line of SRV fuel, t/h and merits has the bottom-left
            # place while there is something to say, cut to the room left of
            # the swept figure and of the hold's own line.
            room_left = width - 12
            if swept is not None:
                room_left -= text_box("AREA SWEPT 100%", 8)[0] + 8
            hold = self._cargo_text() if bottom_room and not carded else ""
            if hold:
                room_left = min(room_left, width / 2.0
                                - text_box(hold, 9)[0] / 2.0 - 12)
            canvas.create_text(6, base, anchor="sw",
                               fill=RED if brief[1] else AMBER,
                               font=("Consolas", 8, "bold"),
                               text=fit_text(brief[0], max(0, room_left), 8),
                               tags=("lines",))
        elif side_room and zone and str(zone.get("signal") or "").strip():
            # The location you are in and what is known to be in it, cut to
            # the room left of the swept figure.
            text = ("LOC %s  %s" % (zone["signal"], zone.get("summary") or "")).strip()
            room_left = width - 12
            if swept is not None:
                room_left -= text_box("AREA SWEPT 100%", 8)[0] + 8
            canvas.create_text(6, base, anchor="sw", fill=DIM,
                               font=("Consolas", 8),
                               text=fit_text(text, room_left, 8))
        elif side_room and found.get("label") and len(rows):
            canvas.create_text(6, base, anchor="sw", fill=DIM,
                               font=("Consolas", 8),
                               text="SITE %s" % str(found["label"])[:16])
        if side_room and swept is not None:
            done = swept
            canvas.create_text(width - 6, base, anchor="se",
                               fill=AMBER if done < 100 else CYAN,
                               font=("Consolas", 8, "bold"),
                               text="AREA SWEPT %d%%" % done)
        cargo = self._cargo_text() if bottom_room and not carded else ""
        if cargo:
            full = self._cargo or {}
            capacity = full.get("capacity")
            canvas.create_text(width / 2.0, height - 6, anchor="s",
                               fill=AMBER if capacity and full.get("ship_t", 0)
                               >= capacity else GREEN_OK,
                               font=("Consolas", 9, "bold"), text=cargo,
                               tags=("cargo",))
        self._brackets(width, height)
        self._hazard_bar(width, height)

    def draw_deposit(self, rows, heading, width, height, body="", location="",
                     site=None):
        """One card: what you are standing on, and a small signal radar.

        The readout on the left is the deposit under you - what the scanner
        named, how much of it, how dense, how many rigs. The radar on the
        right is the rest of the signal, so the card answers "what is this"
        and "what else is here" without being two panels.

        Everything on it comes from a find already logged or from the
        scanner. Nothing is invented to fill a row: a field the game has
        not named reads "-", because a HUD that guesses is a HUD you stop
        trusting the moment you catch it.
        """
        canvas = self.canvas
        rows = list(rows or [])
        prices = self.prices()
        top = HANDLE_PX + 4 if not self.locked else 8
        split = int(width * 0.54)

        # -- header
        canvas.create_polygon(16, top + em(9), 16 + em(7), top + em(2),
                              16 + em(14), top + em(9), 16 + em(7), top + em(16),
                              fill="", outline=ORANGE)
        canvas.create_text(24 + em(16), top + em(9), anchor="w", fill=TEXT,
                           font=("Consolas", 14, "bold"),
                           text=fit_text("MINERAL DEPOSIT",
                                         split - 30 - em(16), 14))
        canvas.create_text(split + 12, top + em(6), anchor="w", fill=DIM,
                           font=("Consolas", 9), text="SIGNAL RADAR")
        canvas.create_line(12, top + em(24), width - 12, top + em(24), fill=RULE)

        # -- the readout, left
        # The card is the deposit you are nearest, whatever you are being
        # guided to - it is the one you are standing on.
        nearest = self.ranked(rows, heading, limit=1, guided=False)
        here = nearest[0] if nearest else None
        deposit = {}
        if here:
            for row in rows:
                name = str(row.get("commodity")
                           or (row.get("deposit") or {}).get("commodity") or "")
                if name == here["commodity"]:
                    deposit = row.get("deposit") or {}
                    break
        worth = PV.value_of(rows, prices)
        readout = [
            ("mineral", (here["commodity"] if here else "-")[:18]),
            ("range", format_range(here["range_m"]) if here else "-"),
            ("rigs", str(deposit.get("rigs") or "-")),
            ("density", str(deposit.get("density") or "-")),
            ("amount", str(deposit.get("amount") or "-")),
        ]
        # As many rows as fit above the signal line at the foot of the card,
        # measured at the size they are drawn: a row's lower half and the
        # signal line's upper half both take room, and at 200% on a
        # 1080-line screen RANGE was written over SIGNAL POINT.
        row_half = text_box("M", 10)[1] / 2.0
        line_top = height - em(12) - text_box("M", 10)[1] / 2.0
        fits = int((line_top - row_half - em(2) - (top + em(40))) // em(18)) + 1
        shown = readout[:max(0, min(len(readout), fits))]
        last = readout_rows(canvas, 16, top + em(40), split - 30, shown, gap=18)

        # -- telemetry, under a rule, the way the card does it - and only if
        # it clears the signal line too. On a 768-line screen it was written
        # over SIGNAL POINT at 100%.
        foot = last + em(16)
        if len(shown) == len(readout) and \
                foot + em(20) + text_box("M", 10)[1] / 2.0 < line_top - em(2):
            canvas.create_line(12, foot - em(8), split - 8, foot - em(8), fill=RULE)
            canvas.create_text(16, foot + em(4), anchor="w", fill=DIM,
                               font=("Consolas", 9), text="TELEMETRY")
            canvas.create_text(16, foot + em(20), anchor="w", fill=AMBER,
                               font=("Consolas", 10, "bold"),
                               text="ON THIS SIGNAL: %d DEP   ~%s Cr"
                                    % (len(rows), money(worth["credits"])))

        # -- the radar, right
        scope_r = min((width - split) / 2.0 - 16, (height - top - em(54)) / 2.0)
        if scope_r >= 26:
            cx = split + (width - split) / 2.0
            cy = top + em(34) + scope_r
            for step in (0.33, 0.66, 1.0):
                r = scope_r * step
                canvas.create_oval(cx - r, cy - r, cx + r, cy + r,
                                   outline=RULE if step == 1.0 else "#1d4f4a")
            canvas.create_line(cx, cy - scope_r, cx, cy + scope_r, fill="#1d4f4a")
            canvas.create_line(cx - scope_r, cy, cx + scope_r, cy, fill="#1d4f4a")
            reach = max((r.get("range_m") or 0) for r in rows) if rows else 1.0
            for row in rows:
                try:
                    rng, brg = float(row.get("range_m") or 0), float(row.get("bearing") or 0)
                except (TypeError, ValueError):
                    continue
                offset = math.radians(brg - heading)
                pull = (rng / reach) * scope_r * 0.92 if reach else 0
                px = cx + math.sin(offset) * pull
                py = cy - math.cos(offset) * pull
                shade = self.colour(str(row.get("commodity") or ""))
                theirs = bool((row.get("deposit") or {}).get("shared")
                              or row.get("shared"))
                dot(canvas, px, py, 3 if not theirs else 4, shade, "",
                    shared=theirs,
                    spent=str((row.get("deposit") or {}).get("amount")
                              or "").strip().lower() == "depleted")
            canvas.create_polygon(PV.arrow_points(cx, cy, 0, 8),
                                  fill=marker_colour(self.settings), outline="",
                                  tags=("me",))

        # -- the value strip along the bottom right, and the signal name
        bars = {}
        for row in rows:
            name = str(row.get("commodity")
                       or (row.get("deposit") or {}).get("commodity") or "")
            if name:
                bars[name] = bars.get(name, 0) + PV.deposit_value(row, prices)
        bars = sorted(((n, v) for n, v in bars.items() if v > 0),
                      key=lambda pair: -pair[1])[:8]
        if bars and height - (top + em(40)) > em(90):
            value_bars(canvas, split + 10, height - em(34), width - split - 22,
                       18, bars, colour=ORANGE, floor=height - 1)
        canvas.create_text(16, height - em(12), anchor="w", fill=CYAN,
                           font=("Consolas", 10, "bold"),
                           text="\u25b2 SIGNAL POINT %s" % (location or "-"))
        self._brackets(width, height)

    def key_hint(self, short=False, essential=False, more=False):
        """What to press, in the keys this commander actually bound.

        Short on the status strip, which is narrow by design; spelled out
        everywhere there is room for it. essential is the site and deposit
        keys alone, for a box too narrow for the rest. more (1.10042) adds
        the scope's zoom key and the rig planner's, for the scope's foot.
        """
        if not self.locked:
            return "unlocked - drag me"

        def key(name):
            return key_words(self.settings.get(name, WORK_KEYS[name]))

        # In the order a signal is worked: centre, border, deposit, rig.
        wanted = [(key("hotkey_location"), "SITE"),
                  (key("hotkey_border"), "BORDER"),
                  (key("hotkey_deposit"), "DEP" if short else "DEPOSIT"),
                  (rig_keys_words(self.settings) or key("hotkey_rigs"), "RIG")]
        if short:
            wanted = [pair for pair in wanted if pair[1] != "BORDER"]
        if essential:
            wanted = [pair for pair in wanted if pair[1] in ("SITE", "DEP", "DEPOSIT")]
        if more:
            wanted += [(key_words(self.settings.get("hotkey_zoom", ZOOM_KEY)), "ZOOM"),
                       (key("hotkey_trace"), "PLAN")]
        return "  ".join("%s %s" % (bound, what) for bound, what in wanted if bound)

    # -- the radar -------------------------------------------------------
    #
    # A round scope centred on a mining location signal, which is the shape
    # this tool wanted from the start: the deposits are a patch on the
    # ground, and a patch is a picture, not a list of bearings. All of the
    # geometry is planview.py - the same functions the main window's plan
    # view is drawn from - so the overlay and the map can never disagree
    # about where something is.

    def draw_radar(self, rows, heading, note, width, height,
                   body="", location="", site=None):
        rows = MF.apply(list(rows or []), self._map_prefs())
        heading = float(heading or 0.0)
        # Above the scope: the two header rows, and the N over the dish.
        # Grown text needs the N clear of the header, so the head grows by
        # more than the text does - nothing changes at 100%.
        head, foot = em(38) + (em(16) - 16), em(30)

        # Centred on the signal for planning, on the SRV for driving. With
        # nothing recorded there is no signal to centre on, so it says SRV
        # rather than drawing a marker for a site it invented.
        centred = str(self.settings.get("overlay_centre", "site")
                      or "").strip().lower() != "srv"
        found = PV.site_centre(rows, location or None)
        placed = found["count"] > 0
        if site is not None:
            try:
                found = dict(found, east_m=float(site[0]), north_m=float(site[1]))
                placed = True
            except (TypeError, ValueError, IndexError, KeyError):
                pass
        centred = centred and placed
        origin = (found["east_m"], found["north_m"]) if centred else (0.0, 0.0)

        # Auto-zoom: the signal being worked and nothing else - its finds,
        # its survey border and the rigs on it. You are in the picture while
        # you are at the signal; further out you are a chevron on the rim
        # with the range, which says which way is back without shrinking the
        # patch to a dot. It used to hold you wherever you were, capped at
        # 50 km, and that was the MAP RADIUS 50 km scope.
        points = [(east - origin[0], north - origin[1])
                  for east, north in (PV.to_offset(row.get("range_m"),
                                                   row.get("bearing"))
                                      for row in rows)]
        extra = []
        survey = getattr(self, "_survey", None) or {}
        if survey.get("centre") and survey.get("border_m"):
            ce, cn = survey["centre"]
            reach = float(survey["border_m"])
            extra += [(ce - origin[0] + de, cn - origin[1] + dn)
                      for de, dn in ((reach, 0), (-reach, 0), (0, reach), (0, -reach))]
        rigs = getattr(self, "_rigs", None) or {}
        extra += [(m["east"] - origin[0], m["north"] - origin[1])
                  for m in rigs.get("rigs") or []
                  if isinstance(m, dict) and "east" in m and "north" in m]
        # A border or a rig left at some other signal is not this one's.
        points += [p for p in extra
                   if math.hypot(p[0], p[1]) <= PV.SIGNAL_REACH_M]
        # You, for as long as this is the signal being worked - out to
        # SIGNAL_REACH_M, the same reach that decides which signal that is.
        # It used to stop at SIGNAL_AT_M, 5 km, and setting a border is
        # exactly the job that takes you past that: the scope froze at
        # 1.5 km round the centre with the Rhino pinned to the rim at
        # 5.91 km, pointing nowhere.
        if math.hypot(origin[0], origin[1]) <= PV.SIGNAL_REACH_M:
            points.append((-origin[0], -origin[1]))
        try:
            cap = float(self.settings.get("overlay_max_radius_m",
                                          DEFAULT_MAX_RADIUS_M)
                        or DEFAULT_MAX_RADIUS_M)
        except (TypeError, ValueError):
            cap = DEFAULT_MAX_RADIUS_M
        cap = min(cap, PV.SIGNAL_VIEW_CAP_M)
        floor = self._radar_floor_m(rows)
        extent = PV.extent_for(points, floor_m=floor, headroom=1.25, cap_m=max(cap, floor))
        # The rig planner: near its pins the scope is about metres, not
        # kilometres - it centres on you and holds the pins and the traced
        # edge, so a pin 78 m from the last one is a pin you can drive to.
        planned = getattr(self, "_plan", None) or {}
        if planned.get("near"):
            origin = (0.0, 0.0)
            centred = False
            close = [(0.0, 0.0)]
            close += [(p["east"], p["north"]) for p in planned.get("pins") or []]
            close += [tuple(p) for p in planned.get("outline") or []]
            extent = PV.extent_for(close, floor_m=PLAN_VIEW_FLOOR_M,
                                   headroom=1.3, cap_m=PLAN_VIEW_CAP_M)
        # The zoom key: past 1x the scope is round the Rhino, not the signal,
        # and shows 1/2 or 1/4 of the ground. The planner's close-up above
        # is already as close as it goes.
        zoom = self.scope_zoom()
        if zoom > 1 and not planned.get("near"):
            origin = (0.0, 0.0)
            centred = False
            extent = max(PV.ZOOM_CLOSEST_M, extent / zoom)

        # The header and footer eat into the window, so the scope is nudged
        # down between them rather than centred on a window it does not own
        # all of.
        viewport = PV.Viewport(width, height, extent,
                               margin=max(head, foot) + 10,
                               pan=(0.0, (head - foot) / 2.0))
        plan = PV.layout(rows, viewport, heading=heading, origin=origin,
                         clip="circle")

        patch = PV.best_patch(plan["items"])
        prices = self.prices()
        # Two patches, not one. best_patch is where the most rigs are;
        # value_patch is where the most money is. They are the same answer on
        # a single-commodity body and disagree exactly when it matters.
        rich = PV.value_patch(plan["items"], prices) if prices else None
        route = PV.drive_route(plan["items"], prices)
        # Everything that is a word goes through one list of what is already
        # on the scope, so nothing prints over anything else: the header and
        # footer strips, every dot and the commander first, then the labels
        # in order of how much they matter. A label with nowhere to go is
        # left off and counted, not printed into somebody else's.
        self._scope_taken = [(0, 0, width, head), (0, height - foot, width, height)]
        self._scope_bounds = (0, head, width, height - foot)
        self._scope_hidden = 0
        self._north_box = None
        self._scope_queue = []
        self._scope(viewport, plan)
        self._survey_marks(viewport, origin)
        self._plan_marks(viewport, origin)
        self._wing_marks(viewport, origin)
        self._rig_marks(viewport, origin)
        self._map_marks(viewport, plan, origin)
        self._guidance_marks(viewport, plan, origin)
        self._scanner(viewport, plan)
        self._planning_ring(viewport, plan, origin)
        self._deposit_links(viewport, plan)
        if patch:
            self._patch(patch)
        if rich and (not patch or (rich["x"], rich["y"]) != (patch["x"], patch["y"])):
            self._rich(rich)
        self._pins(plan, route)
        if centred:
            self._centre_mark(viewport, found)
        self._commander(viewport, plan)
        self._radar_me(plan)
        self._scope_labels(plan)
        # Last, and only where it touches nothing: a find's name matters
        # more than the scale bar does.
        self._scale_bar(viewport)
        self._header(width, plan, found, centred, body, rows)
        self._footer(width, height, plan, note)
        self._brackets(width, height)

    def _wing_areas(self, viewport, origin, kept):
        """1.204: the survey areas the wing had set here, from what is kept:
        the centre as a small cross, the border as a dashed ring."""
        if not isinstance(kept, dict) or not self._layer("wingkept"):
            return
        for area in kept.get("areas") or []:
            x, y = viewport.to_canvas(area["east"] - origin[0], area["north"] - origin[1])
            for line in ((x - 5, y, x + 5, y), (x, y - 5, x, y + 5)):
                self.canvas.create_line(*line, fill=WING_COLOUR, tags=("wingkept", "wingarea"))
            if area.get("border_m"):
                r_px = viewport.radius_px(area["border_m"])
                self.canvas.create_oval(x - r_px, y - r_px, x + r_px, y + r_px, dash=(8, 5),
                                        outline=WING_COLOUR, tags=("wingkept", "wingarea"))

    def _wing_marks(self, viewport, origin):
        """Wingmates on the scope: a diamond for each Rhino with the name
        beside it, and their rigs as small squares with their initial - in
        a colour of their own, so theirs never read as yours. Since 1.10040
        each wingmate has their own colour, and the line they have swept
        and the finds they marked are drawn in it too."""
        wing = getattr(self, "_wing", None)
        if not wing:
            return
        canvas = self.canvas
        self._wing_areas(viewport, origin, wing.get("kept"))
        for mate in wing.get("mates") or []:
            name = str(mate.get("name") or "wingmate")
            tag = name.replace("CMDR", "").strip()[:1].upper() or "W"
            colour = mate.get("colour") or WING_COLOUR
            # 1.204: their survey's centre and border, on the border's switch.
            area = mate.get("area")
            if area and self._layer("border"):
                x, y = viewport.to_canvas(area["east"] - origin[0], area["north"] - origin[1])
                if area.get("border_m"):
                    r = viewport.radius_px(area["border_m"])
                    canvas.create_oval(x - r, y - r, x + r, y + r, outline=colour, width=1,
                                       dash=(8, 4), tags=("wingmark", "wingborder"))
                for dx, dy in ((5, 0), (0, 5)):
                    canvas.create_line(x - dx, y - dy, x + dx, y + dy, fill=colour,
                                       tags=("wingmark", "wingborder"))
            line = []
            for east, north in mate.get("sweep") or []:
                line.extend(viewport.to_canvas(east - origin[0], north - origin[1]))
            if len(line) >= 4:
                canvas.create_line(*line, fill=colour, width=1, dash=(3, 5),
                                   tags=("wingmark", "wingtrail"))
            for find in mate.get("finds") or []:
                x, y = viewport.to_canvas(find["east"] - origin[0],
                                          find["north"] - origin[1])
                if not (0 <= x <= viewport.width and 0 <= y <= viewport.height):
                    continue
                canvas.create_oval(x - 5, y - 5, x + 5, y + 5, outline=colour,
                                   width=1, dash=(2, 2) if find.get("depleted") else None,
                                   tags=("wingmark", "wingfind"))
            for rig in mate.get("rigs") or []:
                x, y = viewport.to_canvas(rig["east"] - origin[0],
                                          rig["north"] - origin[1])
                if not (0 <= x <= viewport.width and 0 <= y <= viewport.height):
                    continue
                canvas.create_rectangle(x - 5, y - 5, x + 5, y + 5,
                                        outline=colour, width=1,
                                        tags=("wingmark",))
                canvas.create_text(x, y, text="%s%s" % (tag, rig.get("n") or ""),
                                   fill=colour, font=("Consolas", 6, "bold"),
                                   tags=("wingmark",))
                self._taken().append((x - 6, y - 6, x + 6, y + 6))
            # 1.10042: a rig they have collected stays in the game until you
            # leave the planet; kept here too, dashed and empty.
            for rig in mate.get("collected") or []:
                x, y = viewport.to_canvas(rig["east"] - origin[0],
                                          rig["north"] - origin[1])
                if not (0 <= x <= viewport.width and 0 <= y <= viewport.height):
                    continue
                canvas.create_rectangle(x - 5, y - 5, x + 5, y + 5, outline=colour,
                                        width=1, dash=(2, 2),
                                        tags=("wingmark", "wingcollected"))
            x, y = viewport.to_canvas(mate["east"] - origin[0],
                                      mate["north"] - origin[1])
            if not (0 <= x <= viewport.width and 0 <= y <= viewport.height):
                continue
            canvas.create_polygon(x, y - 6, x + 6, y, x, y + 6, x - 6, y,
                                  outline=colour, fill="", width=2,
                                  tags=("wingmark",))
            canvas.create_text(x + 9, y, anchor="w", text=name[:18],
                               fill=colour, font=("Consolas", 8),
                               tags=("wingmark",))
            self._taken().append((x - 7, y - 7, x + 9 + 7 * len(name[:18]), y + 7))

    def _plan_marks(self, viewport, origin):
        """The rig planner on the scope: the edge that was driven, and a
        ring for each rig where it fits, numbered in driving order. Green
        once a rig is down on it; the next one to drive to is bright."""
        planned = getattr(self, "_plan", None)
        if not planned:
            return
        canvas = self.canvas
        edge = [viewport.to_canvas(e - origin[0], n - origin[1])
                for e, n in planned.get("outline") or []]
        if len(edge) >= 2:
            flat = [c for point in edge for c in point]
            if not planned.get("tracing"):
                flat += list(edge[0])
            canvas.create_line(*flat, fill=CYAN, width=1,
                               dash=(3, 3) if planned.get("tracing") else None,
                               tags=("planmark",))
        spacing = float(planned.get("spacing") or 0)
        ring = max(4.0, viewport.radius_px(spacing / 2.0)) if spacing and \
            hasattr(viewport, "radius_px") else 7.0
        following = planned.get("next")
        for pin in planned.get("pins") or []:
            x, y = viewport.to_canvas(pin["east"] - origin[0],
                                      pin["north"] - origin[1])
            if not (0 <= x <= viewport.width and 0 <= y <= viewport.height):
                continue
            colour = GREEN_OK if pin.get("done") else (
                AMBER if pin.get("n") == following else DIM)
            # 1.10040 (#172): a wingmate's pin, in their colour, dashed and
            # with their initial - yours stay as they always were.
            theirs = pin.get("mine") is False
            if theirs and not pin.get("done"):
                colour = pin.get("colour") or WING_COLOUR
            initial = str(pin.get("owner") or "").replace("CMDR", "").strip()[:1].upper() \
                if theirs else ""
            canvas.create_oval(x - ring, y - ring, x + ring, y + ring,
                               outline=colour, width=2 if pin.get("n") == following
                               else 1, dash=(3, 3) if theirs else None,
                               tags=("planmark",))
            canvas.create_text(x, y, text="P%d%s" % (pin["n"], initial), fill=colour,
                               font=("Consolas", 8, "bold"), tags=("planmark",))
            self._taken().append((x - 8, y - 8, x + 8, y + 8))

    def _rig_marks(self, viewport, origin):
        """Each rig on the scope: a small numbered square, red past the limit."""
        rigs = getattr(self, "_rigs", None)
        if not rigs:
            return
        canvas = self.canvas
        limit = float(rigs.get("limit_m") or 0)
        for mark in rigs.get("rigs") or []:
            x, y = viewport.to_canvas(mark["east"] - origin[0],
                                      mark["north"] - origin[1])
            if not (0 <= x <= viewport.width and 0 <= y <= viewport.height):
                continue
            what = str(mark.get("commodity") or "")
            tint = self.colour(what) if what else AMBER
            colour = RED if (limit and mark["range_m"] > limit
                             and mark.get("watched", True) is not False) else tint
            canvas.create_rectangle(x - 5, y - 5, x + 5, y + 5, outline=colour,
                                    width=2, tags=("rigmark",))
            canvas.create_text(x, y, text=mark.get("label") or str(mark["n"]),
                               fill=colour,
                               font=("Consolas", 7, "bold"), tags=("rigmark",))
            self._taken().append((x - 6, y - 6, x + 6, y + 6))
            if what:
                self._later(5, x, y, what[:8], tint, 7, 8, False,
                            ("rigmark", "rigtype"))

    # -- 1.10035: zoom steps, the trail, the lines, golden groups, the rig
    #    radar ----------------------------------------------------------------

    def scope_zoom(self):
        """The scope's zoom step: 1, 2 or 4. The one it was left on at the
        last run until the key is pressed (1.10042)."""
        step = getattr(self, "_zoom_step", None)
        if step is None:
            try:
                step = int((self.settings or {}).get("scope_zoom") or 1)
            except (TypeError, ValueError, AttributeError):
                step = 1
        return step if step in ZOOM_STEPS else 1

    def set_zoom(self, step):
        """Put the scope on a step, and write it down in the settings so a
        restart keeps it. Anything that is not a step is 1x."""
        self._zoom_step = step if step in ZOOM_STEPS else 1
        if isinstance(self.settings, dict):
            self.settings["scope_zoom"] = self._zoom_step
        return self._zoom_step

    def _layer(self, name):
        """Is this layer of the map and the scope drawn (mapkey.LAYERS)?"""
        return MK.shown(self._map_prefs(), name)

    def _me_size(self, standard=11):
        """Your marker's size on the scope: the old size times the setting."""
        return MK.marker_size(self._map_prefs().get("marker_size"), standard)

    def _deposit_links(self, viewport, plan):
        """At 2x and 4x, with the switch on (1.10042): a thin line from
        each deposit to the one nearest it, and its length where it fits."""
        if not self._layer("links") or not PV.links_wanted(
                viewport.extent_m, None, self.scope_zoom()) or self.scope_zoom() < 2:
            return
        for link in PV.deposit_links(plan["items"]):
            a, b = link["a"], link["b"]
            self.canvas.create_line(a["x"], a["y"], b["x"], b["y"], fill=DIM,
                                    dash=(4, 3), tags=("deplink",))
            self._later(7, (a["x"] + b["x"]) / 2.0, (a["y"] + b["y"]) / 2.0,
                        format_range(link["range_m"]), DIM, 7, 3, False,
                        ("deplink", "deplinklabel"))

    def _scale_bar(self, viewport):
        """A scale bar in the dish's bottom right corner (1.10042): a round
        length drawn to the scope's own scale, and that length in words.
        Left off where it would touch anything already there."""
        try:
            found = PV.scale_bar(1.0 / viewport.scale, min(90.0, viewport.width * 0.28))
        except (AttributeError, ZeroDivisionError):
            return
        if not found:
            return
        metres, px = found
        text = PV.scale_text(metres)
        w, h = self._measure(text, 8, False)
        bounds = getattr(self, "_scope_bounds", None) or (0, 0, viewport.width, viewport.height)
        x1 = viewport.width - 8
        y = bounds[3] - em(30)
        box = (x1 - max(px, w) - 2, y - h - 5, x1 + 2, y + 4)
        if box[0] < bounds[0] + 2 or box[1] < bounds[1] + 2 or not self._free(box):
            return
        canvas = self.canvas
        canvas.create_line(x1 - px, y, x1, y, fill=DIM, tags=("scalebar",))
        canvas.create_line(x1 - px, y - 3, x1 - px, y + 1, fill=DIM, tags=("scalebar",))
        canvas.create_line(x1, y - 3, x1, y + 1, fill=DIM, tags=("scalebar",))
        canvas.create_text(x1, y - 3, anchor="se", fill=DIM, font=("Consolas", 8),
                           text=text, tags=("scalebar",))
        self._taken().append(box)

    def cycle_zoom(self):
        """The next step, round to 1x again. What the zoom key does."""
        at = ZOOM_STEPS.index(self.scope_zoom())
        return self.set_zoom(ZOOM_STEPS[(at + 1) % len(ZOOM_STEPS)])

    def _map_prefs(self):
        prefs = getattr(self, "map_prefs", None)
        return prefs if isinstance(prefs, dict) else {}

    def _map_marks(self, viewport, plan, origin):
        """The driven trail, golden groups, rig rings and the lines to the
        nearest deposits, under the dots; their words are queued so they are
        placed after the finds are named. Everything is cut at the rim of
        the dish. Only what Settings has switched on."""
        prefs = self._map_prefs()
        if not prefs:
            return
        canvas = self.canvas
        survey = getattr(self, "_survey", None) or {}
        dish = ((0.0, 0.0), viewport.extent_m)

        def draw_run(points, colour, width=1, dash=None, tags=()):
            for run in PV.clip_polyline(points, dish[0], dish[1]):
                flat = []
                for east, north in run:
                    flat.extend(viewport.to_canvas(east, north))
                canvas.create_line(*flat, fill=colour, width=width, dash=dash,
                                   tags=tags)

        def shift(points):
            return [(e - origin[0], n - origin[1]) for e, n in points]

        scan = survey.get("scan_m") or PV.SCANNER_RANGE_M
        if prefs.get("trail_paint") and survey.get("points") and not survey.get("border_m"):
            fill, mesh = swept_style(self.settings.get("overlay_swept", "clear"),
                                     SWEPT_SCOPE, CYAN)
            for shape in PV.swept_shapes(PV.thin_points(survey.get("paint", survey["points"]), scan / 4.0),
                                         scan, None, None, view=(origin, viewport.extent_m)):
                if shape[0] == "disc":
                    x, y = viewport.to_canvas(shape[1] - origin[0], shape[2] - origin[1])
                    r = viewport.radius_px(shape[3])
                    canvas.create_oval(x - r, y - r, x + r, y + r, fill=fill,
                                       outline="", stipple=mesh, tags=("swept", "trailpaint"))
                else:
                    flat = []
                    for east, north in shape[1]:
                        flat.extend(viewport.to_canvas(east - origin[0], north - origin[1]))
                    canvas.create_polygon(flat, fill=fill, outline="", stipple=mesh,
                                          tags=("swept", "trailpaint"))
        if prefs.get("trail") and survey.get("trail"):
            draw_run(shift(survey["trail"]), TRAIL_COLOUR, 1, None, ("trail",))

        me = plan["commander"]
        if prefs.get("golden"):
            groups = PV.golden_groups(plan["items"], self.prices(),
                                      prefs.get("golden_radius_m"),
                                      start=(me["east_m"], me["north_m"]))
            self._golden_groups = groups
            for group in groups:
                east, north, reach = group["east_m"], group["north_m"], group["radius_m"]
                draw_run(PV.circle_points(east, north, reach), GOLD, 2, None, ("golden",))
                rate = group.get("cr_per_h")
                text = "P%d %dR %s" % (group["n"], group["rigs"],
                                       ("%s/h" % money(rate)) if rate else "no price")
                spots = [viewport.to_canvas(east + dx * reach, north + dy * reach)
                         for dx, dy in ((0, 1), (0, 0), (1, 0), (-1, 0), (0, -1))]
                self._later(1, spots[0][0], spots[0][1], text, GOLD, 8, 6, True,
                            ("golden", "goldlabel"), points=spots[1:])
        else:
            self._golden_groups = []

        radar = (getattr(self, "_rigs", None) or {}).get("radar") if prefs.get("radar") else None
        if radar:
            # Each rig is a band, 76 m to 80 m at the usual spacing. The
            # bands are red while the rig's spot is inside 80 m of any rig,
            # green once it is clear of every one.
            band = radar.get("band") or ("green" if all(
                r["state"] == "ok" for r in radar["rings"]) else "red")
            colour = RADAR_COLOURS["close" if band == "red" else "ok"]
            for ring in radar["rings"]:
                inner = ring.get("inner", ring["radius"] - 2.0)
                outer = ring.get("outer", ring["radius"] + 2.0)
                thick = max(2, int(round(viewport.radius_px(outer - inner))))
                for reach, line in ((inner, 1), ((inner + outer) / 2.0, thick), (outer, 1)):
                    draw_run(shift(PV.circle_points(ring["east"], ring["north"], reach)),
                             colour, line, None, ("rigring", "rigband"))
            legal = radar.get("legal")
            if radar["state"] == "close" and legal:
                sx, sy = viewport.to_canvas(radar["spot"][0] - origin[0],
                                            radar["spot"][1] - origin[1])
                lx, ly = viewport.to_canvas(legal[0] - origin[0], legal[1] - origin[1])
                canvas.create_line(sx, sy, lx, ly, fill=RADAR_COLOURS["edge"],
                                   dash=(3, 3), tags=("rigring",))
                canvas.create_oval(lx - 4, ly - 4, lx + 4, ly + 4,
                                   outline=RADAR_COLOURS["ok"], width=2, tags=("rigring",))
            bounds = getattr(self, "_scope_bounds", None) or (0, 0, viewport.width, 0)
            text = fit_text(radar["text"], viewport.width - 16, 9)
            colour = RADAR_COLOURS.get(radar["state"], DIM)
            width, height = self._measure(text, 9)
            top = bounds[1] + 4
            canvas.create_text(8, top, anchor="nw", fill=colour,
                               font=("Consolas", 9, "bold"), text=text, tags=("radar",))
            self._taken().append((6, top - 1, 10 + width, top + height + 1))
            below = top + height + 3
            # 1.204: a wide view draws the rings too small to see, and says so.
            note = RP.rings_note(radar, viewport.radius_px(radar["spacing"]), 5)
            if note:
                note = fit_text(note, viewport.width - 16, 8)
                width, height = self._measure(note, 8)
                canvas.create_text(8, below, anchor="nw", fill=DIM, font=("Consolas", 8),
                                   text=note, tags=("ringnote",))
                self._taken().append((6, below - 1, 10 + width, below + height + 1))
                below += height + 2
        else:
            below = None
        if prefs.get("golden"):
            self._golden_list(viewport, self._golden_groups, below)

        if prefs.get("lines"):
            focus = PV.focus_commodity(plan["items"], prefs.get("target"), prefs.get("last"))
            lines = PV.nearest_lines(plan["items"], self.prices(), focus)
            self._map_lines = lines
            for kind in ("same", "cheaper"):
                found = lines.get(kind)
                if not found:
                    continue
                item = found["item"]
                end = item["edge"] if item["offscreen"] else (item["x"], item["y"])
                colour = self.colour(found["commodity"])
                canvas.create_line(me["x"], me["y"], end[0], end[1], fill=colour,
                                   width=2 if kind == "same" else 1,
                                   dash=None if kind == "same" else (2, 4),
                                   tags=("mapline", "line_" + kind))
                self._later(3, (me["x"] + end[0]) / 2.0, (me["y"] + end[1]) / 2.0,
                            format_range(found["range_m"]), colour, 8, 4, True,
                            ("mapline",))
        else:
            self._map_lines = None

    # -- guidance: waypoints, the Rhino, the ship, orbit (1.10035) -----------

    def _guidance_data(self):
        """What the app handed over to say where to go next, or {}."""
        guide = getattr(self, "guidance", None)
        return guide if isinstance(guide, dict) else {}

    def _guidance_lines(self):
        """[(key, text, colour, item)] for each piece of guidance, in the
        order they are shown."""
        guide = self._guidance_data()
        return [(key, guide[key]["text"], colour, guide[key])
                for key, colour in GUIDE_ORDER if guide.get(key)]

    def _guidance_tape(self, canvas, heading, width, height, baseline, span):
        """Guidance on the compass: a chevron on the tape where it lies, and
        the words under it - WP 3/12: 1.50 km, bearing 087."""
        row = 0
        for key, text, colour, item in self._guidance_lines():
            y = baseline + em(12) + row * em(11)
            if y + text_box("M", 9)[1] / 2.0 > height - 1:
                break
            row += 1
            if item.get("complete") or "bearing" not in item:
                canvas.create_text(width / 2.0, y, fill=colour,
                                   font=("Consolas", 9, "bold"), tags=("wptape", key),
                                   text=fit_guide(text, width - 12, 9))
                continue
            offset = relative_bearing(heading, item["bearing"])
            x = tape_x(heading, item["bearing"], width, span)
            if x is None:
                x = 16.0 if offset < 0 else width - 16.0
            canvas.create_polygon(x - 8, baseline - 7, x, baseline + 3, x + 8, baseline - 7,
                                  x, baseline - 2, fill=colour, outline=VOID,
                                  tags=("wptape", key, "chevron"))
            right = x < width / 2.0
            room = (width - x - em(11) - 6) if right else (x - em(11) - 6)
            canvas.create_text(x + (em(11) if right else -em(11)), y,
                               anchor="w" if right else "e", fill=colour,
                               font=("Consolas", 9, "bold"), tags=("wptape", key),
                               text=fit_guide(text, max(20, room), 9))

    def _guidance_marks(self, viewport, plan, origin):
        """Guidance on the scope: the waypoints as dots with the current one
        ringed, a chevron beside you pointing at each thing to go to, and the
        words along the foot of the dish."""
        lines = self._guidance_lines()
        if not lines:
            return
        canvas = self.canvas
        extent = viewport.extent_m
        me = plan["commander"]
        mx, my = (me["edge"] if me["offscreen"] else (me["x"], me["y"]))

        def spot(east, north):
            return viewport.to_canvas(east - origin[0], north - origin[1])

        def within(east, north):
            return math.hypot(east - origin[0], north - origin[1]) <= extent

        for key, text, colour, item in lines:
            if key == "wp" and not item.get("complete") and self._layer("waypoints"):
                for point in item.get("points") or []:
                    if not within(point["east"], point["north"]):
                        continue
                    x, y = spot(point["east"], point["north"])
                    if point.get("landed"):
                        # Waypoint 1 is where you touched down (1.10042).
                        self._later(6, x, y, "LANDED", colour, 7, 5, False,
                                    ("wp", "wplanded"))
                    if point["state"] == "current":
                        r = max(6.0, viewport.radius_px(item.get("arrive_m") or 250.0))
                        canvas.create_oval(x - r, y - r, x + r, y + r, outline=colour,
                                           width=2, tags=("wp", "wpnow"))
                        canvas.create_oval(x - 3, y - 3, x + 3, y + 3, fill=colour,
                                           outline="", tags=("wp", "wpnow"))
                        self._later(1, x, y, "WP %d" % point["n"], colour, 8, r + 3, True,
                                    ("wp", "wplabel"))
                        self._taken().append((x - r, y - r, x + r, y + r))
                    elif point["state"] == "todo":
                        canvas.create_oval(x - 2, y - 2, x + 2, y + 2, outline=colour,
                                           tags=("wp", "wpnext"))
                    else:
                        canvas.create_oval(x - 1, y - 1, x + 1, y + 1, fill=FAINT,
                                           outline="", tags=("wp", "wpdone"))
            if item.get("complete") or "bearing" not in item or not self._layer("pointer"):
                continue
            # 1.10042: a line with a dot, out from beside you - never the
            # same arrow as yours.
            inner = self._me_size() + 3
            shape = PV.pointer_shape(mx, my, item["bearing"], inner=inner,
                                     outer=inner + 16, dot=3.0)
            canvas.create_line(*shape["line"], fill=colour, width=2, tags=("chevron", key))
            canvas.create_oval(*shape["dot"], fill=colour, outline=VOID,
                               tags=("chevron", key))
        # The words, along the foot of the dish, the newest line lowest.
        bounds = getattr(self, "_scope_bounds", None) or (0, 0, viewport.width, viewport.height)
        y = bounds[3] - 4
        for key, text, colour, item in reversed(lines):
            text = fit_guide(text, viewport.width - 16, 9)
            w, h = self._measure(text, 9)
            canvas.create_text(8, y, anchor="sw", fill=colour,
                               font=("Consolas", 9, "bold"), text=text,
                               tags=("wptext", key))
            self._taken().append((6, y - h - 1, 10 + w, y + 1))
            y -= h + 3

    def _golden_list(self, viewport, groups, below=None):
        """The golden groups, top right under the header: most rigs first,
        what each is worth an hour with the drive, how far it is. They start
        under the rig radar's line when there is one."""
        bounds = getattr(self, "_scope_bounds", None) or (0, 0, viewport.width, 0)
        top = bounds[1] + 4 if below is None else below
        for group in groups:
            rate = group.get("cr_per_h")
            text = fit_text("P%d %dR %s %s" % (group["n"], group["rigs"],
                                               ("%s/h" % money(rate)) if rate else "-",
                                               format_range(group["range_m"])),
                            viewport.width - 16, 8)
            width, height = self._measure(text, 8)
            self.canvas.create_text(viewport.width - 8, top, anchor="ne", fill=GOLD,
                                    font=("Consolas", 8, "bold"), text=text,
                                    tags=("golden", "goldlist"))
            self._taken().append((viewport.width - 10 - width, top - 1,
                                  viewport.width - 6, top + height + 1))
            top += height + 2

    def _radar_me(self, plan):
        """The Rhino's arrow in the colour of the rig radar's verdict: green
        where the next rig can go, amber near a ring's edge, red inside one."""
        prefs = self._map_prefs()
        radar = (getattr(self, "_rigs", None) or {}).get("radar") if prefs.get("radar") else None
        me = plan["commander"]
        if not radar or me["offscreen"]:
            return
        self.canvas.create_polygon(
            PV.arrow_points(me["x"], me["y"], plan["heading"], self._me_size()),
            fill=RADAR_COLOURS.get(radar["state"], DIM), outline=VOID,
            tags=("radar",))

    def _survey_marks(self, viewport, origin):
        """The survey area on the scope: the ground already swept, the
        border, the circles still to drive, and where the gaps are.

        The swept ground is a dim fill, kept inside the border exactly as on
        the main map, so the patch not yet driven shows as the dark part of
        the circle - that is what you steer for. Everything else is lines."""
        survey = getattr(self, "_survey", None)
        if not survey:
            return
        canvas = self.canvas
        # The swept ground only means something inside a border: it is how
        # the part of the area still to drive shows up. Before there is a
        # border it was a solid teal plate over most of the scope - the
        # scanner reaches 2 km, so a few hundred metres of driving painted
        # the whole 1.5 km view - and it hid the game. Now it waits for the
        # border, and it is a see-through mesh, not a plate.
        shapes = PV.swept_shapes(survey.get("paint", survey.get("points")), survey.get("scan_m"),
                                 survey.get("centre"), survey.get("border_m"),
                                 view=(origin, viewport.extent_m)) \
            if survey.get("border_m") else []
        fill, mesh = swept_style(self.settings.get("overlay_swept", "clear"),
                                 SWEPT_SCOPE, CYAN)
        for shape in shapes:
            if shape[0] == "disc":
                east, north = shape[1] - origin[0], shape[2] - origin[1]
                x, y = viewport.to_canvas(east, north)
                r = viewport.radius_px(shape[3])
                canvas.create_oval(x - r, y - r, x + r, y + r, fill=fill,
                                   outline="", stipple=mesh,
                                   tags=("swept",))
            else:
                flat = []
                for east, north in shape[1]:
                    flat.extend(viewport.to_canvas(east - origin[0],
                                                   north - origin[1]))
                canvas.create_polygon(flat, fill=fill, outline="",
                                      stipple=mesh, tags=("swept",))
        if not survey.get("centre"):
            return
        ce, cn = survey["centre"]
        cx, cy = viewport.to_canvas(ce - origin[0], cn - origin[1])
        # 1.10042: each of these has a switch (mapkey.LAYERS).
        if self._layer("drive"):
            for ring in survey.get("rings") or []:
                r = viewport.radius_px(ring)
                canvas.create_oval(cx - r, cy - r, cx + r, cy + r,
                                   outline=SCAN_RING, dash=(4, 6), tags=("survey", "drive"))
        border = survey.get("border_m")
        if self._layer("border"):
            if border:
                r = viewport.radius_px(border)
                canvas.create_oval(cx - r, cy - r, cx + r, cy + r,
                                   outline=AMBER, width=2, tags=("survey", "border"))
            canvas.create_line(cx - 5, cy, cx + 5, cy, fill=AMBER, tags=("survey", "border"))
            canvas.create_line(cx, cy - 5, cx, cy + 5, fill=AMBER, tags=("survey", "border"))
        if self._layer("gaps"):
            for gap in survey.get("gaps") or []:
                gx, gy = viewport.to_canvas(gap["east"] - origin[0],
                                            gap["north"] - origin[1])
                canvas.create_text(gx, gy, fill=RED, font=("Consolas", 8, "bold"),
                                   text="GAP", tags=("gap",))
        done = survey.get("percent")
        # 1.10042: the ground swept in km2 beside the share of the area.
        try:
            area = float(survey.get("painted_km2") or 0.0)
        except (TypeError, ValueError):
            area = 0.0
        words = []
        if done is not None:
            words.append("SWEPT %d%%" % done)
        if area >= 0.05:
            words.append("%.1f km2" % area if words else "SWEPT %.1f km2" % area)
        if words:
            text = fit_text("  ".join(words), viewport.width - 16, 9)
            if self._measure(text, 9)[0] > viewport.width - 16:
                text = words[0]
            canvas.create_text(viewport.width - 8, viewport.height - em(44),
                               anchor="e", font=("Consolas", 9, "bold"),
                               fill=AMBER if (done is None or done < 100) else CYAN,
                               text=text, tags=("swept_words",))

    def framed(self):
        """Whether the panel being drawn wears a border.

        Off for the scope, on for the cards, and overridable - some people
        want the edges marked on a dark cockpit and some want nothing on
        screen that is not information.
        """
        key = self._drawing.key if self._drawing is not None else self.mode()
        wanted = str(self.settings.get("overlay_frame", "cards")
                     or "cards").strip().lower()
        if wanted == "none":
            return False
        if wanted == "all":
            return True
        return key not in (RADAR,)

    def _backdrop(self, width, height):
        """The see-through dark panel behind this box, under everything on
        it, when one is asked for or the ground is bright."""
        mesh = backdrop_style(self.settings.get("overlay_backdrop", "off"),
                              self.settings.get("overlay_backdrop_auto", True),
                              self._ground())
        if mesh is not None:
            self.canvas.create_rectangle(1, 1, width - 1, height - 1, fill=VOID, outline="",
                                         stipple=mesh, tags=("backdrop",))
            self.canvas.tag_lower("backdrop")

    def _radar_floor_m(self, rows=True):
        """How far the scope reaches at least: the Rhino's floor on the
        ground; in the ship (1.10040, #126) twice the height, so the body's
        sites fit round a ship that covers ground fast."""
        floor = MIN_RADIUS_M if rows else PV.SIGNAL_VIEW_EMPTY_M
        state = getattr(self.app, "game", None)
        if state is not None and getattr(state, "in_ship", False) and not getattr(state, "landed", False):
            import shipview
            return shipview.range_floor_m(getattr(state, "altitude", None), floor)
        return floor

    def _in_ship(self):
        state = getattr(self.app, "game", None)
        return bool(state is not None and getattr(state, "in_ship", False)
                    and not getattr(state, "landed", False))

    def _ground(self):
        """The journal's PlanetClass for the body under us, from the app."""
        getter = getattr(self.app, "planet_class", None)
        if callable(getter):
            try:
                return getter() or ""
            except Exception:
                return ""
        return ""

    def prices(self):
        """What the app knows a commodity sells for, or nothing.

        Asked of the window for the same reason colour() is: overlay.py
        cannot import edsmt.py, and the app is the end that has both the
        published table and whatever the community has seen this week.
        """
        getter = getattr(self.app, "market_prices", None)
        if callable(getter):
            try:
                return getter() or {}
            except Exception:
                pass
        return {}

    def _scope(self, viewport, plan):
        """The dish: a dark disc, range rings in metres, crosshair, north."""
        canvas = self.canvas
        cx, cy = viewport.centre
        outer = viewport.radius_px(plan["extent_m"])
        # Unfilled when the scope is meant to be looked THROUGH. A filled
        # disc is a dark plate over the ground; the rings and the contacts
        # are the only things that have to be visible.
        canvas.create_oval(cx - outer, cy - outer, cx + outer, cy + outer,
                           fill=SCOPE if self.settings.get("overlay_scope_fill",
                                                           False) else "",
                           outline=RULE)
        canvas.create_line(cx, cy - outer, cx, cy + outer, fill="#241706")
        canvas.create_line(cx - outer, cy, cx + outer, cy, fill="#241706")
        for ring in plan["rings"] if self._layer("rings") else ():
            radius = ring["radius"]
            if radius > outer + 1:
                continue
            canvas.create_oval(cx - radius, cy - radius, cx + radius, cy + radius,
                               outline="#2b1b0d", dash=(2, 5), tags=("ring",))
            # Last in line for a spot: a ring's distance is the first thing
            # to give way to a find's name.
            self._later(6, cx - 2, cy - radius + 7, format_range(ring["metres"]),
                        FAINT, 8, 2, False)
        north_y = cy - outer - em(8)
        canvas.create_text(cx, north_y, text="N", fill=DIM,
                           font=("Consolas", 9, "bold"))
        # Claimed, so no label is put on top of it at a large text size.
        w, h = self._measure("N", 9)
        self._north_box = (cx - w / 2.0 - 1, north_y - h / 2.0,
                           cx + w / 2.0 + 1, north_y + h / 2.0)
        self._taken().append(self._north_box)

    def _scanner(self, viewport, plan):
        """The Rhino's scanner range, drawn round the VEHICLE.

        Not round the site centre. Contacts drop out of the list by distance
        from where you are, so a ring anywhere else is a ring that tells you
        a deposit is in range when it is not.
        """
        canvas = self.canvas
        me = plan["commander"]
        if me["offscreen"]:
            return
        # 1.204: the ring has a switch in Settings; on unless switched off.
        if self._map_prefs().get("scanner_ring", True) is False:
            return
        radius = viewport.radius_px(PV.SCANNER_RANGE_M)
        if radius < 8 or radius > viewport.radius_px(plan["extent_m"]) * 4:
            return
        x, y = me["x"], me["y"]
        canvas.create_oval(x - radius, y - radius, x + radius, y + radius,
                           outline=SCAN_RING, dash=(3, 4))
        # On the ring, wherever the ring is on the scope: its top first, then
        # round it - a ring bigger than the view still gets its label on the
        # part of it you can see.
        import math as _math
        around = [(x + radius * _math.cos(_math.radians(a)),
                   y + radius * _math.sin(_math.radians(a)))
                  for a in (-60, -120, -30, -150, 0, 180, 30, 150, 60, 120)]
        self._later(4, x, y - radius + 2, "SCAN %s" % format_range(PV.SCANNER_RANGE_M),
                    CYAN, 8, 6, False, points=around)

    def _planning_ring(self, viewport, plan, origin):
        """The planning circle: its edge when the scope reaches it, and
        always how much room is left to it."""
        centre = self.planning_ring
        if not centre:
            return
        try:
            east, north = float(centre[0]) - origin[0], float(centre[1]) - origin[1]
        except (TypeError, ValueError, IndexError):
            return
        if abs(math.hypot(east, north) - PRG.RADIUS_M) <= plan["extent_m"]:
            x, y = viewport.to_canvas(east, north)
            radius = viewport.radius_px(PRG.RADIUS_M)
            self.canvas.create_oval(x - radius, y - radius, x + radius, y + radius,
                                    outline=GREEN_OK, dash=(6, 4), tags=("planring",))
        room = PRG.room_m((float(centre[0]), float(centre[1])))
        words = ("PLAN %s" % PRG.distance_text(room)) if room >= 0 else \
            ("PLAN OUT %s" % PRG.distance_text(-room))
        cx, cy = viewport.centre
        outer = viewport.radius_px(plan["extent_m"])
        self._later(5, cx, cy + outer - 10, words, GREEN_OK if room >= 0 else RED,
                    8, 4, False)

    def _patch(self, patch):
        """Bracket the richest tight knot - the surface triple hotspot."""
        canvas = self.canvas
        x, y = patch["x"], patch["y"]
        reach = patch["radius"] + 9
        for step_x in (-1, 1):
            for step_y in (-1, 1):
                corner_x, corner_y = x + step_x * reach, y + step_y * reach
                canvas.create_line(corner_x, corner_y,
                                   corner_x - step_x * 8, corner_y, fill=AMBER)
                canvas.create_line(corner_x, corner_y,
                                   corner_x, corner_y - step_y * 8, fill=AMBER)
        self._later(2, x, y - reach + 2, "BEST PATCH  %dR" % patch["rigs"],
                    AMBER, 8, 6, True)

    def _rich(self, patch):
        """The most valuable knot, when it is not also the biggest."""
        canvas = self.canvas
        x, y, reach = patch["x"], patch["y"], patch["radius"] + 9
        canvas.create_oval(x - reach, y - reach, x + reach, y + reach,
                           outline=CYAN, dash=(2, 4))
        self._later(3, x, y + reach - 2, "BEST VALUE  %s Cr" % money(patch["credits"]),
                    CYAN, 8, 6, True)

    def _pins(self, plan, route=None):
        """Every deposit: colour by commodity, size by rigs, named.

        A worked-out deposit is drawn hollow rather than hidden. It is still
        a fact about the body, and driving to one you already stripped is
        exactly the mistake the overlay exists to stop.
        """
        canvas = self.canvas
        stops = {id(stop["item"]): stop["stop"]
                 for stop in (route or {}).get("stops", [])}
        for item in plan["items"]:
            colour = self.colour(item["commodity"])
            deposit = item["deposit"] or {}
            spent = str(deposit.get("amount") or "").strip().lower() == "depleted"
            if item["offscreen"]:
                x, y = item["edge"]
                canvas.create_polygon(
                    PV.pointer_points(x, y, item["view_bearing"], 10),
                    fill="" if spent else colour, outline=colour)
                canvas.create_text(x, y + 13, fill=colour, font=("Consolas", 8),
                                   text=format_range(item["range_m"]))
                continue
            radius, x, y = item["radius"], item["x"], item["y"]
            dot(canvas, x, y, radius, colour, colour,
                shared=bool(deposit.get("shared")), spent=spent)
            # The order to drive them in, on the dot. Without it you stop at
            # every one to work out which is nearest; with it the route is
            # just a number to follow.
            stop = (stops or {}).get(id(item))
            # Only when it fits on the dot: at a large text size the number
            # is bigger than the dot and spills onto whatever is next to it.
            sw, sh = text_box(str(stop), 8) if stop else (0, 0)
            spill = (x - sw / 2.0, y - sh / 2.0, x + sw / 2.0, y + sh / 2.0)
            # Taller than the dot at a large size, a number is only drawn
            # where it lands on nothing already there - the N, or the next
            # stop's number - and then claims its box.
            if stop and sw <= 2 * radius + 2 and \
                    (sh <= 2 * radius + 6 or self._free(spill)):
                canvas.create_text(x, y, fill=VOID if not spent else colour,
                                   font=("Consolas", 8, "bold"), text=str(stop))
                if sh > 2 * radius + 6:
                    self._taken().append(spill)
            self._taken().append((x - radius - 1, y - radius - 1,
                                  x + radius + 1, y + radius + 1))

    def _free(self, box):
        """Does `box` touch nothing already placed on the scope?"""
        for other in self._taken():
            if box[0] < other[2] and other[0] < box[2] and \
                    box[1] < other[3] and other[1] < box[3]:
                return False
        return True

    def _taken(self):
        taken = getattr(self, "_scope_taken", None)
        if not isinstance(taken, list):
            taken = self._scope_taken = []
        return taken

    def _put(self, x, y, text, colour, size=9, gap=8, bold=True, tags=(),
             points=None, find=False):
        """One label beside (x, y) - or beside the first of `points` that
        has room - where it touches nothing. False if it had nowhere to go
        and was left off. Only a find's name left off is counted: "2
        unlabelled" under two named finds meant a ring distance and the
        scanner's label, and read as two finds nobody could see."""
        box = None
        measure = lambda t, z: self._measure(t, z, bold)  # noqa: E731
        for px, py in ([(x, y)] + list(points or [])):
            box = free_spot(px, py, text, size, gap, self._taken(),
                            getattr(self, "_scope_bounds", None), measure)
            if box is not None:
                break
        if box is None:
            if find:
                self._scope_hidden = getattr(self, "_scope_hidden", 0) + 1
            return False
        self._taken().append(box)
        self.canvas.create_text(box[0], box[1], anchor="nw", text=text,
                                fill=colour, tags=tags,
                                font=("Consolas", size, "bold" if bold else "normal"))
        return True

    def _real_measure(self, text, size):
        """(width, height) of `text` in the bold font it will be drawn in,
        from Tk itself, or None off a real canvas. What text_box and
        fit_text measure with while a box is drawn."""
        return self._font_box(text, size, True)

    def _measure(self, text, size, bold=True):
        """(width, height) of `text` in the font it will be drawn in.

        From Tk's own font metrics when there is a real canvas - Consolas is
        not on every machine, and whatever stands in for it is wider - and
        from the character-width table when there is not.
        """
        return self._font_box(text, size, bold) or text_box(text, size)

    def _font_box(self, text, size, bold=True):
        """Tk's own (width, height) for `text`, or None without a real
        canvas to build the font on."""
        fonts = getattr(self, "_fonts", None)
        if not isinstance(fonts, dict):
            fonts = self._fonts = {}
        # The real font is built at the size it is drawn at.
        size_drawn = drawn_size(size)
        key = (int(size_drawn), bool(bold))
        font = fonts.get(key)
        if font is None and key not in fonts:
            try:
                import tkinter.font as tkfont
                font = tkfont.Font(root=self.canvas, family="Consolas",
                                   size=int(size_drawn),
                                   weight="bold" if bold else "normal")
                font.measure("M")
            except Exception:
                font = None
            fonts[key] = font
        if font is not None:
            # What a word measures in a font does not change while the font
            # and the screen's scaling stay as they are, and the same few
            # hundred words are measured again on every redraw: 1.202 kept
            # them, and costs a call to Tk each, which was most of a tick.
            text = str(text)
            memo = getattr(self, "_font_memo", None)
            if not isinstance(memo, dict) or len(memo) > FONT_MEMO_MAX:
                memo = self._font_memo = {}
            kept = memo.get((key, text))
            if kept is not None:
                return kept
            try:
                kept = (float(font.measure(text)), float(font.metrics("linespace")))
            except Exception:
                return None
            memo[(key, text)] = kept
            return kept
        return None

    def check_scaling(self, widget):
        """Forget the measured words if Tk's scaling has moved."""
        try:
            scaling = float(widget.tk.call("tk", "scaling"))
        except Exception:
            return
        if scaling != getattr(self, "_fonts_scaling", None):
            self.forget_fonts(scaling)

    def forget_fonts(self, scaling=None):
        """Measure afresh from now on: the screen's scaling changed. Called
        by draw() when Tk's scaling is not what it was."""
        self._font_memo = {}
        self._fonts_scaling = scaling

    def _later(self, rank, x, y, text, colour, size, gap, bold, tags=(),
               points=None):
        """Queue a label to be placed once every mark is on the scope."""
        queue = getattr(self, "_scope_queue", None)
        if not isinstance(queue, list):
            queue = self._scope_queue = []
        queue.append((rank, len(queue), x, y, text, colour, size, gap, bold,
                      tags, tuple(points or ())))

    def _scope_labels(self, plan):
        """Every word on the scope, in order of how much it matters.

        The signal's own name, then the finds nearest first - the one you
        are driving to is the one that must never be left off - then the
        best patch, the best value, the scanner ring and the rigs' types.
        """
        queue = sorted(getattr(self, "_scope_queue", None) or [])
        self._scope_queue = []
        first = [entry for entry in queue if entry[0] == 0]
        rest = [entry for entry in queue if entry[0] != 0]
        for _rank, _order, x, y, text, colour, size, gap, bold, tags, points in first:
            self._put(x, y, text, colour, size=size, gap=gap, bold=bold, tags=tags,
                      points=points)
        items = [i for i in plan["items"] if not i["offscreen"]]
        items.sort(key=lambda i: float(i.get("range_m") or 0))
        self._name_finds(items)
        for _rank, _order, x, y, text, colour, size, gap, bold, tags, points in rest:
            self._put(x, y, text, colour, size=size, gap=gap, bold=bold, tags=tags,
                      points=points)

    def _name_finds(self, items):
        if not MF.labels_on(self._map_prefs()):
            return
        for item in items:
            deposit = item["deposit"] or {}
            spent = str(deposit.get("amount") or "").strip().lower() == "depleted"
            label = item["commodity"][:16] or "deposit"
            rigs = str(deposit.get("rigs") or "").strip()
            if rigs:
                label += " (%sR)" % rigs
            colour = FAINT if spent else self.colour(item["commodity"])
            self._put(item["x"], item["y"], label, colour, size=9,
                      gap=item["radius"] + 4, find=True)

    def _centre_mark(self, viewport, found):
        """The mining location signal the scope is centred on."""
        canvas = self.canvas
        cx, cy = viewport.centre
        canvas.create_oval(cx - 4, cy - 4, cx + 4, cy + 4, fill=RED, outline=VOID)
        self._taken().append((cx - 5, cy - 5, cx + 5, cy + 5))
        self._later(0, cx, cy, found.get("label") or "SITE", RED, 8, 7, True)

    def _commander(self, viewport, plan):
        """You.

        On the scope while you are on it. Off it - drive far enough and you
        will be - a chevron on the rim points back at where you really are,
        with the range, so the picture never silently stops including you.
        """
        canvas = self.canvas
        me = plan["commander"]
        if me["offscreen"]:
            # On the rim, in the direction you are - but pointing the way
            # the Rhino is pointing. It used to point along the bearing from
            # the centre, so it never turned when the Rhino did.
            x, y = me["edge"]
            mine = marker_colour(self.settings)
            canvas.create_oval(x - 3, y - 3, x + 3, y + 3, fill=mine,
                               outline="")
            canvas.create_polygon(PV.arrow_points(x, y, plan["heading"], self._me_size()),
                                  fill=mine, outline=VOID, tags=("me",))
            canvas.create_text(x, y + 14, fill=mine,
                               font=("Consolas", 8, "bold"),
                               text=format_range(me["view_range_m"]))
            return
        # 1.10040 (#304): you in the marker colour, not the theme's amber.
        # In the ship (#126) the arrow is longer and narrower: a ship, not a Rhino.
        size = self._me_size(15 if self._in_ship() else 11)
        canvas.create_polygon(
            PV.arrow_points(me["x"], me["y"], plan["heading"], size),
            fill=marker_colour(self.settings), outline=VOID, tags=("me",))
        self._taken().append((me["x"] - 12, me["y"] - 12, me["x"] + 12, me["y"] + 12))

    def _body_of(self, rows):
        """The body name, taken off the finds when the app did not say."""
        for row in rows:
            name = str((row.get("deposit") or {}).get("body") or "").strip()
            if name:
                return name
        return ""

    def _header(self, width, plan, found, centred, body, rows):
        canvas = self.canvas
        radius = "MAP RADIUS  %s" % format_range(plan["extent_m"])
        if self.scope_zoom() > 1:
            radius += "  %dx" % self.scope_zoom()
        # At a large text size on a small scope even the radius is wider
        # than the box: say it shorter rather than off the edge.
        for shorter in ("R %s" % format_range(plan["extent_m"]),
                        format_range(plan["extent_m"])):
            if self._measure(radius, 10)[0] <= width - 16:
                break
            radius = shorter
        room = width - 16 - self._measure(radius, 10)[0] - 12
        name = "BODY  %s" % (body or self._body_of(rows) or "-")
        # Cut to the room there is, in the font it is drawn in, so a long
        # body name stops short of the radius instead of running under it.
        while len(name) > 6 and self._measure(name, 10)[0] > room:
            name = name[:-2] + "~"
        # Still too long at a large text size: the radius matters more on a
        # scope than the body's name, which STATUS carries anyway.
        if self._measure(name, 10)[0] > room:
            name = ""
        canvas.create_text(8, em(11), anchor="w", fill=TEXT,
                           font=("Consolas", 10, "bold"), text=name)
        canvas.create_text(width - 8, em(11), anchor="e", fill=AMBER,
                           font=("Consolas", 10, "bold"), text=radius)
        count = "%d DEP  %dR" % (len(plan["items"]), PV.total_rigs(plan["items"]))
        centre = "CENTRE  %s" % ((found.get("label") or "SITE")
                                 if centred else "SRV")
        far = getattr(self, "_far", None)
        if far:
            # The box names a signal you are not at: say where it is, so a
            # stale box is seen at a glance rather than trusted.
            centre = "CENTRE  SRV   SIGNAL %s  %s %s" % (
                far["signal"], format_range(far["range_m"]),
                PV.compass_point(far["bearing"]))
        elif self._centre_away():
            # 1.10042: how far, and which way, the survey centre is - kept
            # on the scope while you are not standing on it.
            centre += "  " + self._centre_away()
        room = width - 16 - self._measure(count, 9)[0] - 12
        while len(centre) > 8 and self._measure(centre, 9)[0] > room:
            centre = centre[:-2] + "~"
        if self._measure(centre, 9)[0] > room:
            centre = ""
        canvas.create_text(8, em(26), anchor="w", fill=AMBER if far else DIM,
                           font=("Consolas", 9), text=centre)
        canvas.create_text(width - 8, em(26), anchor="e", fill=DIM,
                           font=("Consolas", 9), text=count)
        canvas.create_line(0, em(34), width, em(34), fill=RULE)

    def _centre_away(self):
        """"4.10km NE": the survey centre from where you are, or "" when
        there is none or you are on it."""
        survey = getattr(self, "_survey", None) or {}
        try:
            east, north = (float(v) for v in survey.get("centre") or ())
        except (TypeError, ValueError):
            return ""
        away = math.hypot(east, north)
        if away < CENTRE_NEAR_M:
            return ""
        return "%s %s" % (format_range(away),
                          PV.compass_point(math.degrees(math.atan2(east, north)) % 360.0))

    def _footer(self, width, height, plan, note):
        """Where to go next, and how to record it without alt-tabbing."""
        canvas = self.canvas
        canvas.create_line(0, height - em(26), width, height - em(26), fill=RULE)
        # Left to right, each only if it fits beside what is already there:
        # where to go next, what the patch is worth, the keys. Squeezed, the
        # keys go first - the GUIDE and STATUS boxes carry them too.
        used = 8.0
        wanted = getattr(self, "_target_id", None)
        chosen = [item for item in plan["items"] if wanted
                  and str((item.get("deposit") or {}).get("id") or "") == wanted]
        target = PV.guided_target(plan["items"], wanted)
        if target is not None:
            offset = relative_bearing(plan["heading"], target["bearing"])
            text = fit_text("%s %s %s %s %03d" % (
                "GO" if chosen else "NEXT",
                turn_arrow(offset), target["commodity"][:13] or "deposit",
                format_range(target["range_m"]),
                int(round(target["bearing"])) % 360), width - 16, 10)
            canvas.create_text(8, height - em(13), anchor="w",
                               fill=self.colour(target["commodity"]),
                               font=("Consolas", 10, "bold"), text=text)
            used += text_box(text, 10)[0]
        elif note:
            text = fit_text(note, width - 16, 9)
            canvas.create_text(8, height - em(13), anchor="w", fill=DIM,
                               font=("Consolas", 9), text=text)
            used += text_box(text, 9)[0]
        worth = PV.value_of(plan["items"], self.prices())
        if worth["credits"]:
            text = "~%s Cr" % money(worth["credits"])
            if used + 14 + text_box(text, 9)[0] <= width - 8:
                canvas.create_text(used + 14, height - em(13), anchor="w", fill=AMBER,
                                   font=("Consolas", 9, "bold"), text=text)
                used += 14 + text_box(text, 9)[0]
        # 1.10042: the keys are behind a switch, and where there is room
        # the zoom key and the rig planner's are named with them.
        hints = [self.key_hint(more=True), self.key_hint()] \
            if self.settings.get("overlay_key_hints", True) else []
        for hint in hints:
            if hint and used + 14 + text_box(hint, 9)[0] <= width - 8:
                canvas.create_text(width - 8, height - em(13), anchor="e", fill=FAINT,
                                   font=("Consolas", 9), text=hint)
                break
        hidden = getattr(self, "_scope_hidden", 0)
        if hidden:
            # Bottom left, clear of the survey readout on the right. Only a
            # scope squashed flat by a huge text size brings its N down this
            # far, and then the N wins: the count is not worth a letter
            # printed over it.
            note = "%d unlabelled" % hidden
            nw, nh = text_box(note, 8)
            spot = (8, height - em(34) - nh / 2.0, 8 + nw, height - em(34) + nh / 2.0)
            north = getattr(self, "_north_box", None)
            if not (north and spot[0] < north[2] and north[0] < spot[2]
                    and spot[1] < north[3] and north[1] < spot[3]):
                canvas.create_text(8, height - em(34), anchor="w", fill=FAINT,
                                   font=("Consolas", 8), text=note)

    def _rig_banner(self, width, height):
        """TOO FAR FROM RIG n, across the foot of the box, naming the rig
        that is farthest. Red whatever the theme: it is the one thing on the
        HUD that is a warning."""
        rigs = getattr(self, "_rigs", None)
        if not (rigs and rigs.get("far")):
            return
        canvas = self.canvas
        tall = em(20 if height >= 60 else 16)
        canvas.create_rectangle(2, height - tall - 2, width - 2, height - 2,
                                fill=RED, outline=RED, tags=("rigs",))
        canvas.create_text(width / 2.0, height - 2 - tall / 2.0, fill="#ffffff",
                           font=("Consolas", 10 if height >= 60 else 8, "bold"),
                           tags=("rigs",),
                           text="TOO FAR FROM RIG %s  %s %s" % (
                               rigs.get("label") or rigs.get("n", ""),
                               turn_arrow(float(rigs.get("offset") or 0)),
                               format_range(rigs.get("range_m"))))

    def _brackets(self, width, height):
        """The panel shell, and the clock.

        A rounded frame rather than four corner brackets: the brackets were
        the only thing marking the edges of a window that is otherwise mostly
        hole, and at a glance four disconnected right angles read as four
        things rather than one panel.

        The clock is the concept's, and it is not decoration. It is how you
        tell at a glance that the overlay is still being fed - a frozen HUD
        and a working one look identical until something on it moves.
        """
        canvas = self.canvas
        self._backdrop(width, height)
        # THE SCOPE GETS NO FRAME. It is a hole you look through at the
        # ground, and a bright rounded box round it is a bright rounded box
        # sitting in the middle of the cockpit whether or not you are
        # looking at it. Everything else is a card and reads better framed.
        if self.framed():
            rounded_frame(canvas, width, height, ORANGE)
