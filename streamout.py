"""The Rhino session on a stream (1.10040, #149 and #307).

A small web server on this PC for an OBS Browser Source. It answers on
127.0.0.1 only - the PC it runs on, never the network - and only while the
commander has it switched on in Settings > Streamer > Streaming.

    /overlay      a page made to sit over a capture of the game
    /viewer       a small card for a corner of the stream or a panel picture
    /cards        the Earnings cards the commander switched on, in one row
                  that wraps - its own Browser Source, placed where he likes
    /strip        everything on one line across the top of the scene (1.204)
    /panel        everything in one panel, for a side of the scene (1.204)
    /bar          everything in a bar along the bottom of the scene (1.204)
    /state.json   what both of them show
    /screen       a second screen for a phone or tablet (1.204), read-only;
                  with /state.json and /map.png the only addresses another
                  device on the home network is given, and only while the
                  commander has switched that on
    /obs          the set-up page for a streaming PC (streampc.py, 1.204);
                  with "Let OBS on my streaming PC open these pages" on, it
                  and the pages above are answered on the home network too
    /card.png     the latest session card (sessioncard.py)
    /do/<action>  a button (deckbuttons.py, 1.204): only with its key, and
                  only while the commander has the buttons switched on

What the pages show is built by stream_state from plain values, so it is
checked without the app: whose session and where, tonnes by commodity,
credits an hour, merits, rigs down, the nearest deposit, the last find and
the clock. The CMDR name is the only thing about the commander in it, and
no position on a body - no latitude, no longitude - is ever put in a page or
the JSON. Streamer mode is the app's own rule, handed in as `hide`: the
names it would hide on screen are hidden here the same way.

Pure logic and the standard library, with the colours from overlay.py: no Tk.
"""
import base64
import http.server
import ipaddress
import json
import math
import os
import re
import socketserver
import socket
import sys
import threading
import time
import urllib.parse

import deckbuttons as DK
import cardlook as CL
import freemarks as FM
import hologram as HG
import mapimage as MI
import mapkey as MK
import markerfilter as MF
import overlay as OV
import planring as PRG
import planview as PV
import streamalerts as SA
import streampc as SP
import survey as SV

HOST = "127.0.0.1"
# The second screen (1.204): off until switched on. Then the one server
# listens on every address of this PC, answers only devices on a home
# network, and gives them LAN_PATHS - nothing else.
LAN_HOST = "0.0.0.0"
LAN_PATHS = ("/screen", "/state.json", "/map.png")
DEFAULT_PORT = 8765
PORT_MIN, PORT_MAX = 1024, 65535
# The pages ask for the state once a second; the app need not build it
# more often than that.
STATE_EVERY_S = 1.0
# A port another program holds is tried again this often, quietly.
RETRY_S = 30.0
MINING_SHOWN = 3

# The theme colours the pages wear, by palette name. The cockpit's own
# where the app gives none, read from the shared themes.
COLOURS = {name: OV.PALETTES["cockpit"][name.upper()].lower()
           for name in ("orange", "amber", "text", "dim", "void", "green", "red", "cyan")}
_HEX = re.compile(r"#[0-9a-fA-F]{6}")


# The shape of /state.json, for the tools that read it (docs/LOCAL-DATA.md).
SCHEMA = 1

# The cards page (1.202). Which cards it shows is the commander's choice,
# one switch each in Settings > Streamer > Streaming; these are on to start
# with. The figures are the app's own, handed in - nothing is worked out here.
CARDS_ON_BY_DEFAULT = ("Time", "Mined", "t/hr", "Est. value", "Cr/hr",
                       "Rhino full", "Ship full")
# A card with no figure.
DASH = "\u2014"


def card_key(name):
    """The setting that switches a card on the cards page: "Est. value" is
    "stream_card_est_value"."""
    return "stream_card_" + re.sub(r"[^a-z0-9]+", "_", str(name).lower()).strip("_")


def card_default(name):
    """Whether a card is on before anyone has chosen."""
    return name in CARDS_ON_BY_DEFAULT


def card_switches(settings, names):
    """{card: on} for `names`, from the settings: a switch never saved takes
    its default, so an install that has not seen these gets the usual set."""
    settings = settings if isinstance(settings, dict) else {}
    out = {}
    for name in names:
        value = settings.get(card_key(name))
        out[name] = value if isinstance(value, bool) else card_default(name)
    return out


def _whole(value, low=0):
    """A whole number not below `low`, or `low` for anything that is not one."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return low
    if number != number:
        return low
    return max(low, int(round(number)))


GOAL_MAX = 100000


def parse_goal(value):
    """The session goal in tonnes from a setting: blank or anything that is
    not a whole number from 1 up is 0, which means no goal."""
    text = str(value if value is not None else "").strip().replace(",", "")
    if not text.isdigit():
        return 0
    return min(GOAL_MAX, int(text))


def goal_view(goal_t, have):
    """The goal bar's figures, or None with no goal: the target and what the
    session has brought up, in tonnes, and the share done from 0 to 1."""
    target = _whole(goal_t)
    if target <= 0:
        return None
    have = _whole(have)
    return {"target": target, "have": have, "share": min(1.0, have / float(target)),
            "done": have >= target}


def parse_port(value):
    """The port from a setting: blank is the default, a whole number from
    1024 to 65535 is itself, anything else is None."""
    text = str(value if value is not None else "").strip()
    if not text:
        return DEFAULT_PORT
    if not text.isdigit():
        return None
    port = int(text)
    return port if PORT_MIN <= port <= PORT_MAX else None


def page_url(port, path="/overlay", host=HOST):
    """The address to paste into OBS; `host` is this PC's number on the
    network for OBS on another PC."""
    return "http://%s:%d%s" % (host or HOST, int(port), path)


def lan_client_ok(address):
    """True for this PC or a device on a home network (10.x, 172.16-31.x,
    192.168.x, link-local); never an address on the open internet."""
    try:
        ip = ipaddress.ip_address(str(address or "").strip().split("%")[0])
    except ValueError:
        return False
    if ip.version == 6 and ip.ipv4_mapped is not None:
        ip = ip.ipv4_mapped
    return bool(ip.is_loopback or ip.is_private or ip.is_link_local)


def lan_host_ok(host):
    """True when a page was asked for by a home network number, as a phone
    does: 192.168.1.5 or 192.168.1.5:8765. A name is never taken - a web
    page elsewhere can point its own name at this PC."""
    host = str(host or "").strip().lower()
    if host.count(":") == 1:
        host, _port = host.split(":")
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return False
    return ip.version == 4 and bool(ip.is_private or ip.is_link_local) and not ip.is_loopback


def lan_path_ok(path):
    """True for the three addresses another device may be given, and the
    type the page is set in."""
    return path in LAN_PATHS or font_file(path) is not None


def font_file(path):
    """The font file a /font/<name> address stands for, or None. Only the
    names in cardlook.FONT_FILES - never a path."""
    path = str(path or "")
    if not path.startswith("/font/"):
        return None
    name = CL.FONT_FILES.get(path[len("/font/"):])
    if not name:
        return None
    here = os.path.dirname(os.path.abspath(__file__))
    for folder in (os.path.join(getattr(sys, "_MEIPASS", "") or here, "fonts"),
                   os.path.join(here, "fonts")):
        found = os.path.join(folder, name)
        if os.path.isfile(found):
            return found
    return None


def lan_address():
    """This PC's number on the home network, or "". Nothing is sent: the
    system is only asked which address it would use."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
            probe.connect(("10.255.255.255", 9))
            found = probe.getsockname()[0]
    except OSError:
        return ""
    return found if lan_client_ok(found) and not found.startswith("127.") else ""


def second_screen_url(address, port):
    """What to type on the phone."""
    return "http://%s:%d/screen" % (address, int(port))


# >>> 1.204 screen hologram -------------------------
# The hologram on the second screen: a phone or tablet shows the voice's face
# while it speaks, for a supporter, from the films this PC already has. The
# addresses are new ones of the second screen's own, so nothing the OBS pages
# use is opened to another device. A phone's browser cannot open a film by
# itself over a home network, so this PC lays the film's frames out as one
# picture - a sheet - and the page cuts the frame it needs from it.
SCREEN_HOLOGRAM = "/screen-hologram"
SHEET = ".png"
SHEET_CELL_H = 240          # a frame is made no taller than this
SHEET_COLS = 12
SHEET_FRAMES_MOST = 900     # a film longer than this is not laid out
SHEETS_KEPT = 24
_NO_HOLOGRAM = b'{"busy": false}'
_SHEET_MAKING = threading.Lock()    # one sheet is made at a time


def screen_hologram_path(path):
    """True for the second screen's hologram addresses: what the voice is
    saying, a voice's sign and a film's sheet."""
    path = str(path or "")
    return path == SCREEN_HOLOGRAM + ".json" or path.startswith(SCREEN_HOLOGRAM + "/")


def second_screen_hologram_url(address, port):
    """What to type on a phone stood up to show the hologram and nothing else."""
    return second_screen_url(address, port) + "?hologram=full"


def film_sheet(data, cell_h=SHEET_CELL_H, cols=SHEET_COLS):
    """A film's frames side by side in one PNG, row after row:
    (png bytes, frames, columns, frame width, frame height) - or None for
    what is not a film, or is too long."""
    import io
    try:
        from PIL import Image
        image = Image.open(io.BytesIO(bytes(data or b"")))
        frames = max(1, int(getattr(image, "n_frames", 1) or 1))
        if frames > SHEET_FRAMES_MOST:
            return None
        height = max(1, min(int(cell_h), image.size[1]))
        width = max(1, int(round(image.size[0] * height / float(image.size[1]))))
        cols = max(1, min(int(cols), frames))
        sheet = Image.new("RGBA", (cols * width, -(-frames // cols) * height), (0, 0, 0, 0))
        for index in range(frames):
            image.seek(index)
            image.load()
            frame = image.convert("RGBA")
            if frame.size != (width, height):
                frame = frame.resize((width, height), Image.LANCZOS)
            sheet.paste(frame, ((index % cols) * width, (index // cols) * height))
        out = io.BytesIO()
        sheet.save(out, "PNG", compress_level=3)
        return out.getvalue(), frames, cols, width, height
    except Exception:
        return None             # the page draws the sign instead


def screen_hologram_answer(stream, path, from_here, client):
    """What to send for one of the second screen's hologram addresses -
    (status, kind, data) or (status, kind, data, headers) - or None for any
    other address. Another device is answered only with the second screen
    on and from a home network; and nobody is told anything unless the app
    has handed films over, which it does for a supporter only."""
    if not screen_hologram_path(path):
        return None
    plain = "text/plain; charset=utf-8"
    if not from_here and not (getattr(stream, "lan", False) and lan_client_ok(client)):
        return 403, plain, b"Not from here."
    films = stream.films if isinstance(getattr(stream, "films", None), dict) else {}
    if path == SCREEN_HOLOGRAM + ".json":
        # This PC's clock goes with it: a phone's own may be seconds out.
        return (200, "application/json; charset=utf-8", stream.hologram_bytes() if films else _NO_HOLOGRAM,
                {"X-EDSMT-Now": str(int(time.time() * 1000))})
    rest = urllib.parse.unquote(path[len(SCREEN_HOLOGRAM) + 1:])
    if films and rest.startswith("sign/"):
        sign = hologram_sign(rest[len("sign/"):])
        if sign:
            return 200, "application/json; charset=utf-8", sign
    if films and rest.startswith("sheet/"):
        made = stream.sheet_for(rest[len("sheet/"):])
        if made:
            return 200, "image/png", made[0], {"X-EDSMT-Film": "%d,%d,%d,%d" % made[1:]}
    return 404, plain, b"Not found."
# <<< 1.204 screen hologram ------------------------------------------------------


def clock_text(seconds):
    """"1:02:03" - hours carry on past a day rather than wrapping."""
    seconds = _whole(seconds)
    return "%d:%02d:%02d" % (seconds // 3600, seconds % 3600 // 60, seconds % 60)


def ago_text(seconds):
    """How long ago, in a few words."""
    seconds = _whole(seconds)
    if seconds < 60:
        return "just now"
    if seconds < 3600:
        return "%d min ago" % (seconds // 60)
    if seconds < 2 * 86400:
        return "%d h ago" % (seconds // 3600)
    return "%d days ago" % (seconds // 86400)


def _same(text):
    return text


def nearest_deposit(rows):
    """The nearest deposit not worked out, as commodity, distance and
    bearing - and nothing else. `rows` are the survey's near rows; their
    positions and whoever found each one stay behind."""
    best = None
    for row in rows or ():
        if not isinstance(row, dict):
            continue
        deposit = row.get("deposit") if isinstance(row.get("deposit"), dict) else {}
        try:
            metres = float(row.get("range_m"))
            bearing = float(row.get("bearing"))
        except (TypeError, ValueError):
            continue
        if metres != metres or bearing != bearing or metres < 0:
            continue
        if SV.is_depleted(deposit.get("amount")):
            continue
        if best is None or metres < best[0]:
            best = (metres, bearing, SV.canonical(deposit.get("commodity") or "") or "Unknown")
    if best is None:
        return None
    metres, bearing, commodity = best
    return {"commodity": commodity, "distance_m": int(round(metres)),
            "distance": MI.metres_text(metres), "bearing": int(round(bearing)) % 360,
            "compass": PV.compass_point(bearing)}


# >>> 1.204 Y row 479: the overlay's scope, for a page ------------------------
SCOPE_RINGS = (250, 500, 1000, 2000, 5000)     # metres, the scope's outer ring
SCOPE_SHOWN = 24
SCOPE_POINTS = 120                             # waypoints at most
SCOPE_BORDER_M = 100000.0                      # a border past this is not one


def _part(fn, otherwise=None):
    try:
        return fn()
    except Exception:
        return otherwise


def scope_over(app, now=None):
    """What else the overlay's scope draws, as the app has it now: metres
    east and north of the commander, for scope_view to turn into distance and
    direction. Layers switched off on the overlay are left out here. Reads
    only, and never raises: a part that goes wrong is left out."""
    try:
        settings = app.settings or {}
        out = {"layers": MK.layers(settings),
               "filter": _part(lambda: MF.from_settings(settings)),
               "names_hidden": _part(lambda: bool(app.streamer_names(now)), True)}
        state = app.game
        system, body = app.here()
        if not (state is not None and state.has_position and system and body):
            return out
        radius = state.radius_m or 1e6
        lat, lon = float(state.lat), float(state.lon)
        centre = (lat, lon)

        def rel(at_lat, at_lon):
            return SV.local_offset(lat, lon, at_lat, at_lon, radius)

        def border():
            cmap = app._survey_map()
            if cmap is None or (cmap.system, cmap.body) != (system, body) \
                    or not cmap.centre or not cmap.border_m:
                return None
            return rel(*cmap.centre) + (cmap.border_m,)

        def waypoints():
            found = (app.guidance_view(state, centre, radius) or {}).get("wp")
            if not found or found.get("complete"):
                return []
            out["arrive_m"] = found.get("arrive_m")
            return [(p["n"], p["east"], p["north"], p["state"], p.get("landed"))
                    for p in found.get("points") or []]

        def rigs():
            limit, rhino = app.rig_limit(), app._rhino_now()
            found = []
            for rig in app._rigs_here():
                east, north = rel(rig["lat"], rig["lon"])
                far = bool(limit) and math.hypot(east, north) > limit \
                    and app._same_rhino(rig, rhino)
                found.append((app.rig_label(rig), east, north, rig.get("commodity"), far))
            return found

        out["border"] = _part(border) if MK.shown(out, "border") else None
        out["planning"] = _part(lambda: app.planning_offset(system, body, centre, radius))
        out["waypoints"] = _part(waypoints, []) if MK.shown(out, "waypoints") else []
        out["rigs"] = _part(rigs, [])
        out["markers"] = _part(lambda: [
            (m["n"], m["name"], m["east"], m["north"])
            for m in FM.offsets(settings.get("free_marks"), system, body, lat, lon, radius)], [])
        return out
    except Exception:
        return {}


def _spot(east, north):
    """(metres, bearing) of a place (east, north) from the commander, or
    None when it is not two finite numbers."""
    try:
        east, north = float(east), float(north)
    except (TypeError, ValueError):
        return None
    if not (math.isfinite(east) and math.isfinite(north)):
        return None
    return PV.to_polar(east, north)


def _placed(spot, **more):
    metres, bearing = spot
    return dict({"distance_m": int(round(metres)), "distance": MI.metres_text(metres),
                 "bearing": int(round(bearing)) % 360}, **more)


def _each(rows, size):
    """The rows of `rows` that are `size` long; anything else is passed over."""
    return [row for row in (rows if isinstance(rows, (list, tuple)) else ())
            if isinstance(row, (list, tuple)) and len(row) == size]


def _short(value, most):
    return "".join(c for c in str(value or "") if c.isprintable()).strip()[:most]


def _over_view(over):
    """scope_over's places as distance and direction, checked: the border,
    the planning circle, waypoints, rigs and markers, nearest rules first."""
    over = over if isinstance(over, dict) else {}
    out = {"rings": MK.shown(over, "rings"), "border": None, "planning": None,
           "waypoints": [], "arrive_m": 0, "rigs": [], "markers": []}
    for row in _each([over.get("border")], 3):
        spot = _spot(row[0], row[1])
        size = _part(lambda: float(row[2]), 0.0)
        if spot and 0 < size <= SCOPE_BORDER_M:
            out["border"] = _placed(spot, radius_m=int(round(size)))
    for row in _each([over.get("planning")], 2):
        spot = _spot(row[0], row[1])
        if spot:
            room = PRG.RADIUS_M - spot[0]
            words = ("PLAN %s" % PRG.distance_text(room)) if room >= 0 else \
                ("PLAN OUT %s" % PRG.distance_text(-room))
            out["planning"] = _placed(spot, radius_m=int(PRG.RADIUS_M),
                                      room_m=int(round(room)), words=words)
    for n, east, north, state, landed in _each(over.get("waypoints"), 5):
        spot = _spot(east, north)
        if spot and state in ("done", "current", "todo"):
            out["waypoints"].append(_placed(spot, n=_whole(n), state=state,
                                            landed=landed is True))
    if out["waypoints"]:
        out["arrive_m"] = _whole(over.get("arrive_m"))
    for label, east, north, commodity, far in _each(over.get("rigs"), 5):
        spot = _spot(east, north)
        if spot:
            out["rigs"].append(_placed(
                spot, label=_short(label, 3), far=far is True,
                commodity=_part(lambda: SV.canonical(str(commodity or "")), "") or ""))
    hidden = over.get("names_hidden") is not False
    for n, name, east, north in _each(over.get("markers"), 4):
        spot = _spot(east, north)
        if spot:
            name = "" if hidden else _short(name, FM.NAME_MOST)
            if "cmdr" in name.lower():             # never another commander's name
                name = ""
            out["markers"].append(_placed(spot, n=_whole(n), name=name or "M%d" % _whole(n)))
    return out


def scope_view(rows, heading=None, over=None):
    """What the scope page draws: the deposits round the commander as the
    overlay's scope has them - a commodity, a distance, a direction and
    whether it is worked out, nearest first - inside the smallest ring that
    puts the nearest one still worth mining halfway out or nearer. With no
    deposit to size it, the ring holds the rigs, or else the next waypoint,
    or else the survey border. `rows` are the survey's near rows and `over` what
    scope_over found; positions and whoever found each deposit stay behind.
    `heading` is the way the commander faces, or None, and then north is up.
    Never raises."""
    try:
        facing = int(round(float(heading))) % 360
    except (TypeError, ValueError, OverflowError):
        facing = None
    found = []
    try:
        rows = list(rows or ())
    except TypeError:
        rows = []
    prefs = over if isinstance(over, dict) else {}
    rows = [row for row in rows if isinstance(row, dict)]
    rows = _part(lambda: MF.apply(rows, prefs), rows)       # the overlay's marker filter
    for row in rows:
        deposit = row.get("deposit") if isinstance(row.get("deposit"), dict) else {}
        try:
            metres = float(row.get("range_m"))
            bearing = float(row.get("bearing"))
        except (TypeError, ValueError):
            continue
        if metres != metres or bearing != bearing or metres < 0 or metres > SCOPE_RINGS[-1]:
            continue
        found.append((metres, bearing, SV.canonical(deposit.get("commodity") or "") or "Unknown",
                      bool(SV.is_depleted(deposit.get("amount")))))
    found.sort(key=lambda mark: mark[0])
    more = _over_view(over)
    live = [mark[0] for mark in found if not mark[3]] or [mark[0] for mark in found]
    ring = SCOPE_RINGS[0]
    if live:
        ring = next((size for size in SCOPE_RINGS if size >= 2 * live[0]), SCOPE_RINGS[-1])
    else:
        # The rigs first, else the next waypoint, else the whole border: a
        # wide border must not shrink the rigs round you to nothing.
        reach = ([rig["distance_m"] for rig in more["rigs"]]
                 or [w["distance_m"] for w in more["waypoints"] if w["state"] == "current"]
                 or [b["distance_m"] + b["radius_m"] for b in [more["border"]] if b])
        if reach:
            ring = next((size for size in SCOPE_RINGS if size >= max(reach)), SCOPE_RINGS[-1])
    marks = [{"commodity": commodity, "distance_m": int(round(metres)),
              "distance": MI.metres_text(metres), "bearing": int(round(bearing)) % 360,
              "spent": spent}
             for metres, bearing, commodity, spent in found if metres <= ring][:SCOPE_SHOWN]
    border = more["border"]
    # Its cross or its edge must fall on the scope, else there is nothing to draw.
    if border and border["distance_m"] > ring and \
            abs(border["distance_m"] - border["radius_m"]) > ring:
        more["border"] = None
    # The next waypoint is kept when it is past the ring: the page says where.
    more["waypoints"] = [w for w in more["waypoints"]
                         if w["distance_m"] <= ring or w["state"] == "current"]
    more["waypoints"].sort(key=lambda w: w["state"] != "current")
    del more["waypoints"][SCOPE_POINTS:]
    more["rigs"] = [r for r in more["rigs"] if r["distance_m"] <= ring][:SCOPE_SHOWN]
    more["markers"] = [m for m in more["markers"] if m["distance_m"] <= ring][:FM.MOST]
    return dict({"heading": facing, "range_m": ring, "range": MI.metres_text(ring),
                 "marks": marks}, **more)
# <<< 1.204 Y row 479 ---------------------------------------------------------


def last_find(deposits, hide=None, now=None):
    """The newest of `deposits` (the commander's own finds) as what it was,
    where and how long ago - its position and anything else left behind.
    `hide` is streamer mode's say on the place. None when there is none."""
    hide = hide or _same
    newest = None
    for deposit in deposits or ():
        if not isinstance(deposit, dict):
            continue
        at = SV._epoch(deposit.get("recorded"))
        if at and (newest is None or at > newest[0]):
            newest = (at, deposit)
    if newest is None:
        return None
    at, deposit = newest
    now = time.time() if now is None else now
    rigs = str(deposit.get("rigs") or "").strip()
    place = str(deposit.get("body") or deposit.get("system") or "").strip()
    return {"commodity": SV.canonical(deposit.get("commodity") or "") or "Unknown",
            "amount": str(deposit.get("amount") or "").strip(),
            "rigs": int(rigs) if rigs.isdigit() else None,
            "where": str(hide(place) or "") if place else "",
            "ago_s": _whole(now - at), "ago": ago_text(now - at)}


def _colours(given):
    out = dict(COLOURS)
    for key, value in dict(given or {}).items():
        name = str(key).strip().lower()
        if name in out and isinstance(value, str) and _HEX.fullmatch(value.strip()):
            out[name] = value.strip().lower()
    return out


def _rig_kinds(rig_types):
    """The commodities rigs stand on, the one with most rigs first."""
    counts = {}
    try:
        names = list(rig_types or [])
    except TypeError:
        return []
    for name in names:
        name = SV.canonical(str(name or "").strip()) if name else ""
        if name and name.lower() != "unknown":
            counts[name] = counts.get(name, 0) + 1
    return [name for name, _n in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))]


def _refined_kinds(mined):
    """What has been refined, most tonnes first."""
    rows = []
    try:
        items = list(dict(mined or {}).items())
    except (TypeError, ValueError):
        return []
    for name, count in items:
        name = SV.canonical(name or "")
        if name and _whole(count) > 0:
            rows.append((-_whole(count), name))
    return [name for _n, name in sorted(rows)]


def mining_now(mined=None, rig_types=None):
    """What is being mined: what the rigs stand on, the one with most rigs
    first; where nobody said what they are on, what has been refined."""
    return (_rig_kinds(rig_types) or _refined_kinds(mined))[:MINING_SHOWN]


def doing_now(mined=None, rig_types=None, rigs_down=0, in_rhino=False):
    """What the commander is doing, as the one line a stream shows, or "".

    Rigs down on a deposit are mining it from the moment they go down, so
    the line does not wait for the first tonne: "Mining Iridium". In the
    Rhino with no rig down: "Surveying". Out of the Rhino with nothing
    down there is nothing to say, and the line is left out. Never raises.
    """
    if _whole(rigs_down) > 0 or _rig_kinds(rig_types):
        kinds = mining_now(mined, rig_types)
        return ("Mining " + ", ".join(kinds)) if kinds else "Mining"
    return "Surveying" if in_rhino is True or in_rhino == 1 else ""


def _card_rows(cards, hide):
    """The cards as /state.json lists them: [{"name", "figure", "on"}], in
    the order given. A figure goes through streamer mode's rule like every
    other line of text, though none of them is a name today."""
    rows = []
    for card in cards or ():
        if not isinstance(card, dict):
            continue
        name = str(card.get("name") or "").strip()
        if not name:
            continue
        figure = card.get("figure")
        figure = DASH if figure is None or not str(figure).strip() else str(figure).strip()
        rows.append({"name": name, "figure": str(hide(figure) or DASH),
                     "on": card.get("on") is True})
    return rows


def stream_state(cmdr="", system="", body="", mined=None, seconds=0, running=False,
                 paused=False, cr_hr=0, merits=None, merits_estimated=False,
                 rigs_down=0, near=None, find=None, colours=None, hide=None, now=None,
                 version="", rig_types=None, in_rhino=False, cards=None, cards_label="", goal_t=0,
                 heading=None, goal_merits=0, over=None):
    """What /state.json says, from plain values. Never raises.

    `rig_types` is what each rig that is down stands on and `in_rhino`
    whether the commander is driving: with `rigs_down` they make `doing`,
    the line that says what is happening now (1.10042).

    `mined` is {commodity: tonnes} this session, `seconds` the session's
    time so far, `near` the survey's near rows (only the nearest deposit's
    commodity, distance and bearing are taken from them), `find` what
    last_find made of the commander's newest find, `colours` the theme's
    palette by name, and `hide` streamer mode's rule for a line of text - the
    system and body pass through it. `merits` of 0 or None is None, so the
    page leaves the line out."""
    hide = hide or _same
    tonnes = []
    for name, count in dict(mined or {}).items():
        name = SV.canonical(name or "")
        count = _whole(count)
        if name and count > 0:
            tonnes.append({"commodity": name, "tonnes": count})
    tonnes.sort(key=lambda row: (-row["tonnes"], row["commodity"]))
    rate = _whole(cr_hr)
    earned = _whole(merits) if merits is not None else 0
    seconds = _whole(seconds)
    found = None
    if isinstance(find, dict):
        found = {key: find.get(key) for key in ("commodity", "amount", "rigs", "where",
                                                "ago_s", "ago")}
        found["where"] = str(hide(str(found["where"] or "")) or "")
    return {
        "app": "EDSMT",
        # Other tools read this too (docs/LOCAL-DATA.md): what changes the
        # meaning of a field changes the schema number; a new field does not.
        "schema": SCHEMA,
        "version": str(version or ""),
        "cmdr": str(cmdr or "").strip(),
        "system": str(hide(str(system or "").strip()) or ""),
        "body": str(hide(str(body or "").strip()) or ""),
        "session": {"running": bool(running), "paused": bool(paused),
                    "seconds": seconds, "clock": clock_text(seconds)},
        "tonnes": tonnes,
        "tonnes_total": sum(row["tonnes"] for row in tonnes),
        "goal": goal_view(goal_t, sum(row["tonnes"] for row in tonnes)),
        "merit_goal": goal_view(goal_merits, earned),     # 1.204 Y row 453
        # 1.10042: what the rigs stand on when the app says; what has been
        # refined, as before, when it does not.
        "mining": mining_now(mined, rig_types),
        "doing": doing_now(mined, rig_types, rigs_down, in_rhino),
        "cr_hr": rate,
        "cr_hr_text": "{:,}".format(rate),
        "merits": earned or None,
        "merits_estimated": bool(merits_estimated) if earned else False,
        "rigs_down": _whole(rigs_down),
        "nearest": nearest_deposit(near),
        "scope": scope_view(near, heading, over),      # 1.204 Y row 479
        "last_find": found,
        "colours": _colours(colours),
        "cards": _card_rows(cards, hide),
        "cards_label": str(cards_label or "").strip(),
        "updated": time.strftime("%Y-%m-%dT%H:%M:%SZ",
                                 time.gmtime(time.time() if now is None else now)),
    }


# -- the pages ---------------------------------------------------------------
#
# Each page is one file, and nothing is fetched but its own state: no web
# font, no script from anywhere, no picture. The words are written as text,
# never as markup - a commodity or a body name is whatever the game said.
# Sized for a 1080p canvas at 1:1; OBS scales the source from there.

# The same colours as the pages' style sheets start with, before the first
# state arrives; the panel behind the words is the ground, seen through.
_ROOT = CL.page_root(COLOURS, 0.62)

_HEAD = """<!doctype html>
<html lang="en-GB">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>%s</title>
<style>
/*LOOK*/
html, body { margin: 0; padding: 0; background: transparent; overflow: hidden; }
body { font-family: var(--words);
       line-height: 1.3; color: var(--text);
       text-shadow: 0 0 3px #000, 0 2px 4px #000; }
.gone { opacity: 0; }
.row { display: flex; justify-content: space-between; align-items: baseline; gap: 28px; }
.label { color: var(--dim); letter-spacing: 1px; }
.value { font-weight: bold; text-align: right; }
.good { color: var(--green); }
%s
</style>
</head>
<body>
<div id="hud" class="gone"></div>
<script>
(function () {
  var hud = document.getElementById("hud");
  var misses = 0;
  function el(tag, cls, words) {
    var node = document.createElement(tag);
    if (cls) { node.className = cls; }
    if (words !== undefined) { node.textContent = String(words); }
    return node;
  }
  function row(label, value, cls) {
    var line = el("div", "row");
    line.appendChild(el("span", "label", label));
    line.appendChild(el("span", "value" + (cls ? " " + cls : ""), value));
    return line;
  }
  function wash(hex, alpha) {
    var n = parseInt(hex.slice(1), 16);
    return "rgba(" + (n >> 16 & 255) + ", " + (n >> 8 & 255) + ", " + (n & 255) + ", " + alpha + ")";
  }
  function number(n) { return Number(n || 0).toLocaleString("en-GB"); }
  function cmdr(s) {
    var name = String(s.cmdr || "");
    return !name || /^cmdr /i.test(name) ? name : "CMDR " + name;
  }
  function theme(s, alpha) {
    var colours = s.colours || {}, sheet = document.documentElement.style, key;
    for (key in colours) {
      if (/^#[0-9a-f]{6}$/.test(colours[key])) { sheet.setProperty("--" + key, colours[key]); }
    }
    if (/^#[0-9a-f]{6}$/.test(colours.void || "")) { sheet.setProperty("--panel", wash(colours.void, alpha)); }
    if (/^#[0-9a-f]{6}$/.test(colours.dim || "")) {
      sheet.setProperty("--edge", wash(colours.dim, 0.5));
      sheet.setProperty("--grid", wash(colours.dim, 0.1));
    }
    while (hud.firstChild) { hud.removeChild(hud.firstChild); }
  }
%s
  function ask() {
    fetch("state.json", { cache: "no-store" })
      .then(function (answer) { if (!answer.ok) { throw new Error(answer.status); } return answer.json(); })
      .then(function (s) { misses = 0; paint(s); hud.className = ""; })
      .catch(function () { misses += 1; if (misses >= 5) { hud.className = "gone"; } })
      .then(function () { setTimeout(ask, 1000); });
  }
  ask();
}());
</script>
</body>
</html>
"""

_OVERLAY_STYLE = """body { font-size: 28px; }
#hud { display: inline-block; box-sizing: border-box; min-width: 540px; margin: 12px;
       padding: 14px 22px 16px; /*GLASS*/
       border-left: 6px solid var(--orange); border-radius: 4px; transition: opacity 0.6s; }
.cmdr { font-size: 34px; font-weight: bold; color: var(--orange); letter-spacing: 1px; }
.where { font-size: 28px; color: var(--amber); }
.system { font-size: 24px; color: var(--dim); margin-bottom: 8px; }
.label { font-size: 24px; }
.item { display: flex; justify-content: space-between; align-items: baseline; gap: 28px; font-size: 26px; padding-left: 22px; }
.note { font-size: 24px; color: var(--dim); }"""

_OVERLAY_PAINT = """  function paint(s) {
    theme(s, 0.62);
    if (s.cmdr) { hud.appendChild(el("div", "cmdr", cmdr(s))); }
    hud.appendChild(el("div", "where", s.body || s.system || "Not on a body"));
    if (s.system && s.body) { hud.appendChild(el("div", "system", s.system)); }
    var session = s.session || {};
    var title = session.running ? (session.paused ? "SESSION - PAUSED" : "SESSION") : "LAST SESSION";
    if (!session.running && !session.seconds) { title = "NO SESSION RUNNING"; }
    hud.appendChild(row(title, session.seconds ? session.clock : ""));
    if (s.tonnes_total) {
      hud.appendChild(row("MINED", number(s.tonnes_total) + " t"));
      (s.tonnes || []).slice(0, 6).forEach(function (t) {
        var line = el("div", "item");
        line.appendChild(el("span", "", t.commodity));
        line.appendChild(el("span", "", number(t.tonnes) + " t"));
        hud.appendChild(line);
      });
    }
    if (s.cr_hr) { hud.appendChild(row("CR/HR", s.cr_hr_text, "good")); }
    if (s.merits) { hud.appendChild(row("MERITS", (s.merits_estimated ? "est. " : "") + number(s.merits))); }
    if (s.rigs_down) { hud.appendChild(row("RIGS DOWN", s.rigs_down)); }
    if (s.nearest) {
      var n = s.nearest;
      hud.appendChild(row("NEAREST", n.commodity));
      hud.appendChild(el("div", "item note", n.distance + "   " + ("00" + n.bearing).slice(-3) + "\\u00b0 " + n.compass));
    }
  }"""

_VIEWER_STYLE = """body { font-size: 22px; }
#hud { box-sizing: border-box; width: 420px; margin: 8px; padding: 14px 18px 16px;
       /*GLASS*/ border-top: 5px solid var(--orange); border-radius: 4px;
       transition: opacity 0.6s; }
.cmdr { font-size: 28px; font-weight: bold; color: var(--orange); letter-spacing: 1px; }
.what { font-size: 24px; color: var(--amber); margin-top: 4px; }
.where { font-size: 22px; color: var(--dim); margin-bottom: 8px; }
.label { font-size: 20px; }
.ago { font-size: 20px; color: var(--dim); }"""

_VIEWER_PAINT = """  function paint(s) {
    theme(s, 0.85);
    hud.appendChild(el("div", "cmdr", cmdr(s) || "EDSMT"));
    var doing = String(s.doing || "");
    if (doing && s.rigs_down && doing.indexOf("Mining") === 0) {
      doing += " - " + s.rigs_down + (s.rigs_down === 1 ? " rig" : " rigs");
    }
    if (doing) { hud.appendChild(el("div", "what", doing)); }
    var body = String(s.body || ""), system = String(s.system || "");
    var where = body || system;
    if (body && system && body.toLowerCase().indexOf(system.toLowerCase()) !== 0) { where = body + " / " + system; }
    if (where) { hud.appendChild(el("div", "where", where)); }
    hud.appendChild(row("THIS SESSION", number(s.tonnes_total) + " t"));
    if (s.cr_hr) { hud.appendChild(row("CR/HR", s.cr_hr_text, "good")); }
    var f = s.last_find;
    if (f) {
      var bits = [f.commodity];
      if (f.amount) { bits.push(f.amount); }
      if (f.rigs) { bits.push(f.rigs + "R"); }
      hud.appendChild(row("LAST FIND", bits.join("  ")));
      hud.appendChild(el("div", "ago", [f.where, f.ago].filter(function (w) { return w; }).join(" - ")));
    }
  }"""

# The Earnings cards (1.202): the same look and clearness as the overlay, no
# panel behind the page, a small panel for each card.
_CARDS_STYLE = """body { font-size: 24px; }
#hud { display: flex; flex-wrap: wrap; align-items: stretch; gap: 10px; margin: 12px;
       transition: opacity 0.6s; }
.which { flex: 0 0 100%; font-size: 20px; color: var(--dim); letter-spacing: 1px; }
.card { box-sizing: border-box; max-width: 100%; padding: 8px 16px 10px;
        /*GLASS*/ border-top: 4px solid var(--orange); border-radius: 4px; }
.title { font-size: 20px; color: var(--dim); letter-spacing: 1px; }
.figure { font-size: 30px; font-weight: bold; overflow-wrap: anywhere; }"""

_CARDS_PAINT = """  function paint(s) {
    theme(s, 0.62);
    hud.appendChild(el("div", "which", String(s.cards_label || "") || "NO SESSION"));
    (s.cards || []).forEach(function (c) {
      if (c.on !== true) { return; }
      var box = el("div", "card");
      var worth = (c.name === "Est. value" || c.name === "Cr/hr") && c.figure !== "\\u2014";
      box.appendChild(el("div", "title", c.name));
      box.appendChild(el("div", "figure" + (worth ? " good" : ""), c.figure));
      hud.appendChild(box);
    });
  }"""

# 1.202: the hologram, for a browser source of its own - a streamer puts it
# where they like in the scene. The page asks, ten times a second, what the
# voice is saying, and then keeps time by its own clock: the same PC, so the
# same clock as the app. It plays a voice's film for what is being said when
# the app has one - the frame found from how far through the recording the
# player is, the light following the loudness - and draws
# what stands for a voice with no film otherwise - a loop of line drawings
# the app hands over; nothing at all while no voice speaks. A browser that
# cannot play the films shows that sign.
HOLOGRAM_PAGE = """<!doctype html>
<html lang="en-GB">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>EDSMT - hologram</title>
<style>
html, body { margin: 0; padding: 0; height: 100%; background: transparent; overflow: hidden; }
#face, #ring { position: absolute; left: 0; top: 0; width: 100%; height: 100%; opacity: 0; }
</style>
</head>
<body>
<canvas id="face"></canvas><canvas id="ring"></canvas>
<script>
(function () {
  var FADE_IN = 300, HOLD = 450, FADE_OUT = 500, LOW = 0.72;
  var SCAN_GAIN = 0.62, SCAN_EVERY = 2, SCAN_ROWS = 90;
  var SWEEP_EVERY = 4000, SWEEP = 1100, FLICKER_LOW = 0.8, TINT_PALE = 0.7;
  var face = document.getElementById("face"), ring = document.getElementById("ring");
  var state = { busy: false }, levels = [], parts = [], films = {}, signs = {}, rest = null;
  var alpha = 0, last = 0, upSince = 0, quietSince = 0, rising = false, colour = "/*orange*/";
  var shown = "", painted = "", decoding = false;
  // How far the other PC's clock is from this one's. The PC the page is
  // served on shares its clock, so there it stays 0.
  var here = /^(127\\.0\\.0\\.1|localhost)$/.test(window.location.hostname);
  var skew = 0, bestTrip = Infinity, bestAt = 0, polls = 0;
  function setClock(sent, answer) {
    var back = Date.now(), there = Number(answer.headers.get("X-EDSMT-Now")), trip = back - sent;
    polls += 1;
    // The answer that came back quickest tells it best; asked afresh now and then.
    if (!here && there > 0 && (trip <= bestTrip || polls - bestAt > 300)) {
      skew = there - (sent + back) / 2; bestTrip = trip; bestAt = polls;
    }
  }
  function bytes(text) {
    var raw = "", out = [], i;
    try { raw = atob(text || ""); } catch (e) { raw = ""; }
    for (i = 0; i < raw.length; i += 1) { out.push(raw.charCodeAt(i)); }
    return out;
  }
  function address(voice, name) {
    return "hologram/" + encodeURIComponent(voice) + "/" +
      String(name).replace(/\\.wav$/, ".avif").split("/").map(encodeURIComponent).join("/");
  }
  function film(url) {
    var held = films[url];
    if (held) { return held; }
    held = films[url] = { decoder: null, frames: 0, failed: false };
    if (typeof ImageDecoder === "undefined") { held.failed = true; return held; }
    fetch(url)
      .then(function (answer) { if (!answer.ok) { throw new Error(answer.status); } return answer.arrayBuffer(); })
      .then(function (data) {
        var decoder = new ImageDecoder({ data: data, type: "image/avif" });
        return decoder.tracks.ready.then(function () {
          held.frames = decoder.tracks.selectedTrack.frameCount;
          held.decoder = decoder;
        });
      })
      .catch(function () { held.failed = true; });
    return held;
  }
  function forget() {
    Object.keys(films).forEach(function (url) {
      var wanted = (rest && rest.url === url) || parts.some(function (part) { return part.url === url; });
      if (wanted) { return; }
      try { if (films[url].decoder) { films[url].decoder.close(); } } catch (e) { /* gone already */ }
      delete films[url];
    });
  }
  function take(s) {
    var i, list;
    if (s.busy && s.n !== state.n) {
      levels = bytes(s.levels); parts = []; list = s.film || [];
      for (i = 0; i < list.length; i += 1) {
        parts.push({ start: list[i][0], end: list[i][1], url: address(s.voice, list[i][2]),
                     offset: list[i][3], length: list[i][4] });
        film(parts[i].url);
      }
      forget();
    }
    if (/^#[0-9a-f]{6}$/.test(s.colour || "")) { colour = s.colour; }
    if (!s.busy && state.busy) {
      quietSince = Date.now();
      s = { busy: false, voice: state.voice, sign: state.sign, tint: state.tint };
    } else if (!s.busy) {
      s = { busy: false, voice: state.voice, sign: state.sign, tint: state.tint };
    }
    state = s;
  }
  function ask() {
    var sent = Date.now();
    fetch("hologram.json", { cache: "no-store" })
      .then(function (answer) {
        if (!answer.ok) { throw new Error(answer.status); }
        setClock(sent, answer);
        return answer.json();
      })
      .then(take)
      .catch(function () { take({ busy: false }); })
      .then(function () { setTimeout(ask, 100); });
  }
  function where(ms) {
    var chosen = parts[0], i, into;
    if (!chosen) { return null; }
    for (i = 0; i < parts.length && ms >= parts[i].start; i += 1) { chosen = parts[i]; }
    into = Math.min(Math.max(0, ms - chosen.start), chosen.end - chosen.start);
    return { url: chosen.url, part: Math.min(1, (chosen.offset + into) / chosen.length) };
  }
  function levelAt(ms) {
    var at = ms / (state.step || 40), i = Math.floor(at), here, there;
    if (!levels.length || ms < 0 || i >= levels.length) { return 0; }
    here = levels[i]; there = i + 1 < levels.length ? levels[i + 1] : 0;
    return (here + (there - here) * (at - i)) / 255;
  }
  function flicker(s) {
    var shimmer = 0.985 + 0.015 * Math.sin(2 * Math.PI * 13 * s) * Math.sin(2 * Math.PI * 1.7 * s);
    var dipped = (s % 3.1) > 3.04 || ((s % 5.3) > 1.30 && (s % 5.3) < 1.36);
    return Math.max(FLICKER_LOW, Math.min(1, shimmer * (dipped ? FLICKER_LOW : 1)));
  }
  function sweep(s) { var at = (s * 1000) % SWEEP_EVERY; return at < SWEEP ? at / SWEEP : null; }
  function reveal(solid, up) { return solid >= 1 ? [0, 1] : (up ? [0, solid] : [1 - solid, 1]); }
  function signFor(kind, voice) {
    var url = "hologram/sign/" + encodeURIComponent(kind) + "/" + encodeURIComponent(voice) + ".json";
    var held = signs[url];
    if (held) { return held; }
    held = signs[url] = { fps: 12, frames: [] };
    fetch(url)
      .then(function (answer) { if (!answer.ok) { throw new Error(answer.status); } return answer.json(); })
      .then(function (data) { held.fps = data.fps || 12; held.frames = data.frames || []; })
      .catch(function () { held.frames = []; });
    return held;
  }
  function drawSign(age) {
    // What stands for a voice with no film: the loop of line drawings the app hands over.
    var w = ring.clientWidth, h = ring.clientHeight, ctx, held, lines, side, left, top, i, j, pts, period, y;
    if (ring.width !== w || ring.height !== h) { ring.width = w; ring.height = h; }
    ctx = ring.getContext("2d");
    ctx.globalCompositeOperation = "source-over"; ctx.globalAlpha = 1;
    ctx.clearRect(0, 0, w, h);
    if (!state.sign || state.sign === "none") { return false; }
    held = signFor(state.sign, state.voice || "");
    if (!held.frames.length) { return true; }
    lines = held.frames[Math.floor(age * held.fps) % held.frames.length];
    side = Math.min(w, h); left = (w - side) / 2; top = (h - side) / 2;
    ctx.strokeStyle = colour; ctx.lineWidth = Math.max(2, side / 80); ctx.lineJoin = "round";
    for (i = 0; i < lines.length; i += 1) {
      pts = lines[i][1];
      ctx.globalAlpha = lines[i][0] ? 1 : 0.4;
      ctx.beginPath(); ctx.moveTo(left + pts[0] * side, top + pts[1] * side);
      for (j = 2; j < pts.length; j += 2) { ctx.lineTo(left + pts[j] * side, top + pts[j + 1] * side); }
      ctx.stroke();
    }
    // The see-through rows a hologram is drawn in.
    period = Math.max(3, Math.round(side / SCAN_ROWS));
    ctx.globalAlpha = 1; ctx.globalCompositeOperation = "destination-out"; ctx.fillStyle = "#000";
    for (y = 0; y < side; y += period) { ctx.fillRect(left - 2, top + y, side + 4, 1); }
    ctx.globalCompositeOperation = "source-over";
    return true;
  }
  function oneColour(ctx, x, y, pw, ph) {
    // The film in the one colour, as the game shows a hologram: dark to that colour to nearly white.
    var data = ctx.getImageData(x, y, pw, ph), px = data.data, i, lum, k;
    var r = parseInt(colour.slice(1, 3), 16), g = parseInt(colour.slice(3, 5), 16), b = parseInt(colour.slice(5, 7), 16);
    for (i = 0; i < px.length; i += 4) {
      lum = (0.299 * px[i] + 0.587 * px[i + 1] + 0.114 * px[i + 2]) / 255;
      if (lum < 0.5) {
        k = lum * 2; px[i] = r * k; px[i + 1] = g * k; px[i + 2] = b * k;
      } else {
        k = (lum - 0.5) * 2 * TINT_PALE;
        px[i] = r + (255 - r) * k; px[i + 1] = g + (255 - g) * k; px[i + 2] = b + (255 - b) * k;
      }
    }
    ctx.putImageData(data, x, y);
  }
  function paint(image, index, age) {
    var w = face.clientWidth, h = face.clientHeight, ctx, scale, pw, ph, x, y, period, thick, row, line;
    if (face.width !== w || face.height !== h) { face.width = w; face.height = h; }
    ctx = face.getContext("2d");
    ctx.globalCompositeOperation = "source-over"; ctx.globalAlpha = 1;
    ctx.clearRect(0, 0, w, h);
    scale = Math.min(w / image.displayWidth, h / image.displayHeight);
    pw = Math.max(1, Math.floor(image.displayWidth * scale));
    ph = Math.max(1, Math.floor(image.displayHeight * scale));
    x = Math.floor((w - pw) / 2); y = h - ph;
    ctx.drawImage(image, x, y, pw, ph);
    if (state.tint) { oneColour(ctx, x, y, pw, ph); }
    // The dimmed rows, moving down a row every few frames.
    period = Math.max(3, Math.round(ph / SCAN_ROWS)); thick = Math.max(1, Math.floor(period / 3));
    ctx.globalCompositeOperation = "destination-out";
    ctx.fillStyle = "rgba(0,0,0," + (1 - SCAN_GAIN) + ")";
    for (row = Math.floor(index / SCAN_EVERY) % period; row < ph; row += period) {
      ctx.fillRect(x, y + row, pw, thick);
    }
    // The bright line that crosses it now and then: only where the face is.
    line = sweep(age);
    if (line !== null) {
      ctx.globalCompositeOperation = "source-atop"; ctx.globalAlpha = 0.55; ctx.fillStyle = colour;
      ctx.fillRect(x, y + Math.floor(line * ph), pw, Math.max(2, thick));
    }
    ctx.globalCompositeOperation = "source-over"; ctx.globalAlpha = 1;
  }
  function showFilm(at, age) {
    // true: this film is on show; null: it is not ready yet; false: it cannot be played.
    var held = films[at.url] || film(at.url), index, mark;
    if (held.failed) { return false; }
    if (!held.decoder) { return null; }
    index = Math.min(held.frames - 1, Math.floor(at.part * held.frames));
    mark = at.url + "#" + index;
    if (shown !== mark && !decoding) {
      decoding = true;
      held.decoder.decode({ frameIndex: index }).then(function (result) {
        paint(result.image, index, age); result.image.close();
        shown = mark; painted = at.url; decoding = false;
      }).catch(function () { held.failed = true; decoding = false; });
    }
    return painted === at.url ? true : null;
  }
  function frame() {
    var now = Date.now(), step = last ? Math.max(0, Math.min(1000, now - last)) : 16;
    var level = 0, t, light, at = null, age, cut, clip, drawn;
    last = now;
    if (state.busy) {
      if (alpha <= 0) { upSince = now; }
      alpha = Math.min(1, alpha + step / FADE_IN); rising = true;
    } else if (alpha > 0 && now - quietSince > HOLD) {
      alpha = Math.max(0, alpha - step / FADE_OUT); rising = false;
    }
    if (alpha > 0) {
      age = (now - upSince) / 1000;
      if (state.busy) {
        if (state.start !== null && state.start !== undefined && now + skew >= state.start) {
          t = now + skew - state.start;
          level = levels.length ? levelAt(t)
            : (state.ms ? 0 : 0.25 + 0.45 * (0.5 - 0.5 * Math.cos(2 * Math.PI * 2.4 * t / 1000)));
          at = where(t - (state.lead || 0));
        } else {
          at = where(-1);
        }
        rest = where(Infinity);
      } else {
        at = rest;
      }
      light = Math.min(1, 2 * alpha) * (LOW + (1 - LOW) * level) * flicker(age);
      cut = reveal(alpha, rising);
      clip = "inset(" + (cut[0] * 100) + "% 0 " + ((1 - cut[1]) * 100) + "% 0)";
      drawn = at ? showFilm(at, age) : false;
      if (drawn === false) {
        ring.style.clipPath = clip; ring.style.opacity = drawSign(age) ? light : 0; face.style.opacity = 0;
      } else {
        face.style.clipPath = clip; face.style.opacity = drawn ? light : 0; ring.style.opacity = 0;
      }
    } else if (face.style.opacity !== "0" || ring.style.opacity !== "0") {
      face.style.opacity = 0; ring.style.opacity = 0;
    }
    window.requestAnimationFrame(frame);
  }
  ask();
  window.requestAnimationFrame(frame);
}());
</script>
</body>
</html>
""".replace("/*orange*/", COLOURS["orange"])
HOLOGRAM_FILM = ".avif"


def hologram_state(playing, faces, now, colour="", sign="", tint=True):
    """What the hologram page is told: {"busy": False} while no voice
    speaks; else which voice, when its sound was first heard (ms on this
    PC's clock; None, not yet), how long it is, how far in the words begin,
    its loudness, and its films - [start, end, recording name, offset,
    length] in ms for each recording of the line, [] for the sign. The films
    are named only for a voice in `faces`: the voices whose films the server
    has been handed. `sign` is what stands for a voice with no film and
    `tint` whether a film is shown in the one colour, both as Settings has
    them. `playing` is hologram.Timeline.playing(); `now` the clock's time
    for the same moment."""
    if not playing:
        return {"busy": False}
    since = playing.get("since")
    film = [list(part) for part in playing.get("film") or ()] if playing.get("theme") in (faces or ()) else []
    out = {"busy": True, "n": int(playing.get("n") or 0), "voice": str(playing.get("theme") or ""),
           "film": film, "sign": HG.clean_sign(sign), "tint": bool(tint),
           "start": None if since is None else int(round((now - since) * 1000.0)),
           "ms": int(playing.get("ms") or 0), "lead": int(playing.get("lead_ms") or 0),
           "levels": base64.b64encode(bytes(playing.get("levels") or b"")).decode("ascii"),
           "step": int(playing.get("step_ms") or 40)}
    if isinstance(colour, str) and _HEX.fullmatch(colour.strip()):
        out["colour"] = colour.strip().lower()
    return out


def hologram_sign(name):
    """The loop of line drawings for "<sign>/<voice>.json", as the page
    draws it - {"fps", "frames": [[[weight, [x, y, x, y, ...]], ...], ...]} -
    or b"" for a sign or a voice there is none of."""
    kind, _slash, rest = str(name or "").partition("/")
    voice = rest[:-5] if rest.endswith(".json") else ""
    if kind not in (HG.SIGN_TARGET, HG.SIGN_SCANNER, HG.SIGN_PORTRAIT) or not re.fullmatch(r"[a-z0-9_]{1,40}", voice):
        return b""
    frames = [[[weight, [value for point in points for value in point]] for weight, points in frame]
              for frame in HG.sign_frames(kind, voice)]
    return json.dumps({"fps": HG.SIGN_FPS, "frames": frames}, separators=(",", ":")).encode("utf-8")


# 1.204: three more pages, each a Browser Source of its own - a strip for the
# top of the scene, one panel with everything, and a bar for the bottom. They
# read the same state as the others; the figures the state has no key for
# (t/hr, Est. value, Rhino load) are the cards' own, whichever are switched on.
_MORE_JS = """  function fig(s, name) {
    var found = "";
    (s.cards || []).forEach(function (c) {
      if (c.name === name && c.figure !== "\\u2014") { found = String(c.figure); }
    });
    return found;
  }
  function short(n) {
    n = Number(n || 0);
    if (n >= 1e9) { return (n / 1e9).toFixed(2) + " B"; }
    if (n >= 1e6) { return (n / 1e6).toFixed(1) + " M"; }
    return number(n);
  }
  function digits(words) { return Number(String(words || "").replace(/[^0-9]/g, "")) || 0; }
  function pair(label, value, cls) {
    var box = el("div", "pair");
    box.appendChild(el("span", "label", label));
    box.appendChild(el("span", "value" + (cls ? " " + cls : ""), value));
    return box;
  }
  function cell(label, value, cls) {
    var box = el("div", "cell");
    box.appendChild(el("div", "label", label));
    box.appendChild(el("div", "figure" + (cls ? " " + cls : ""), value));
    return box;
  }
  function load(s) {
    var m = /([0-9][0-9,]*)\\s*\\/\\s*([0-9][0-9,]*)/.exec(fig(s, "Rhino load"));
    if (!m) { return null; }
    var have = digits(m[1]), room = digits(m[2]);
    return room > 0 ? { have: have, room: room, share: Math.max(0, Math.min(1, have / room)) } : null;
  }
  function meter(share) {
    var rail = el("span", "meter"), fill = el("i", "");
    fill.style.width = Math.round(share * 100) + "%";
    rail.appendChild(fill);
    return rail;
  }
  function goalBar(s) {
    var g = s.goal;
    if (!g) { return null; }
    var box = el("div", "pair");
    box.appendChild(el("span", "label", "GOAL"));
    box.appendChild(meter(g.share));
    box.appendChild(el("span", "value", number(g.have) + " / " + number(g.target) + " t"));
    return box;
  }
  function meritBar(s) {
    var g = s.merit_goal;
    if (!g) { return null; }
    var box = el("div", "pair");
    box.appendChild(el("span", "label", "MERIT GOAL"));
    box.appendChild(meter(g.share));
    box.appendChild(el("span", "value", number(g.have) + " / " + number(g.target)));
    return box;
  }
  function clockLabel(session) {
    if (!session.running) { return "LAST SESSION"; }
    return session.paused ? "PAUSED" : "TIME";
  }
  function bearing(n) { return n.distance + "  " + ("00" + n.bearing).slice(-3) + "\\u00b0 " + n.compass; }
"""

_STRIP_STYLE = """body { font-size: 20px; }
#hud { display: flex; flex-wrap: wrap; align-items: baseline; gap: 2px 22px; box-sizing: border-box;
       width: 100%; max-height: 100vh; overflow: hidden; padding: 10px 24px 11px; /*GLASS*/
       border-bottom: 3px solid var(--orange); transition: opacity 0.6s; }
.pair { display: flex; align-items: baseline; gap: 10px; white-space: nowrap; max-width: 100%; min-width: 0; }
.cmdr { font-size: 22px; font-weight: bold; color: var(--orange); letter-spacing: 1px;
        overflow: hidden; text-overflow: ellipsis; }
.where { color: var(--amber); overflow: hidden; text-overflow: ellipsis; }
.label { font-size: 20px; }
.note { color: var(--dim); }
.meter { display: inline-block; align-self: center; width: 100px; height: 10px;
         border: 1px solid var(--dim); background: rgba(0, 0, 0, 0.45); }
.meter i { display: block; height: 100%; background: var(--amber); }
.last { margin-left: auto; }"""

_STRIP_PAINT = _MORE_JS + """  function paint(s) {
    theme(s, 0.85);
    var who = el("div", "pair");
    if (s.cmdr) { who.appendChild(el("span", "cmdr", cmdr(s))); }
    who.appendChild(el("span", "where", s.body || s.system || "Not on a body"));
    hud.appendChild(who);
    var session = s.session || {};
    if (session.seconds) { hud.appendChild(pair(clockLabel(session), session.clock)); }
    if (s.tonnes_total) {
      hud.appendChild(pair("MINED", number(s.tonnes_total) + " t"));
    }
    if (s.cr_hr) { hud.appendChild(pair("CR/HR", short(s.cr_hr), "good")); }
    if (s.merits) { hud.appendChild(pair("MERITS", (s.merits_estimated ? "est. " : "") + number(s.merits))); }
    if (s.rigs_down) { hud.appendChild(pair("RIGS", s.rigs_down)); }
    var goal = goalBar(s);
    if (goal) { hud.appendChild(goal); }
    var meritGoal = meritBar(s);
    if (meritGoal) { hud.appendChild(meritGoal); }
    var hold = load(s);
    if (hold) {
      var box = el("div", "pair");
      box.appendChild(el("span", "label", "RHINO"));
      box.appendChild(meter(hold.share));
      box.appendChild(el("span", "value", number(hold.have) + "/" + number(hold.room)));
      hud.appendChild(box);
    }
    if (s.nearest) {
      var near = pair("NEAREST", s.nearest.commodity);
      near.className = "pair last";
      near.appendChild(el("span", "note", bearing(s.nearest)));
      hud.appendChild(near);
    }
  }"""

_PANEL_STYLE = """body { font-size: 24px; }
#hud { box-sizing: border-box; width: 500px; max-width: calc(100% - 24px); margin: 12px;
       max-height: calc(100vh - 24px); overflow: hidden;
       padding: 14px 22px 16px; /*GLASS*/ border-left: 6px solid var(--orange);
       border-radius: 4px; transition: opacity 0.6s; }
.cmdr { font-size: 30px; font-weight: bold; color: var(--orange); letter-spacing: 1px; }
.where { font-size: 24px; color: var(--amber); }
.what { font-size: 20px; color: var(--dim); margin-bottom: 8px; }
.label { font-size: 20px; }
.meter { display: block; height: 10px; margin: 3px 0 6px; border: 1px solid var(--dim);
         background: rgba(0, 0, 0, 0.45); }
.meter i { display: block; height: 100%; background: var(--amber); }
.split { display: flex; flex-wrap: wrap; gap: 0 18px; font-size: 20px; }
.split b { font-weight: bold; }
.rule { border-top: 1px solid var(--dim); margin: 10px 0 8px; opacity: 0.6; }
.note { font-size: 20px; color: var(--dim); }"""

_PANEL_PAINT = _MORE_JS + """  function paint(s) {
    theme(s, 0.85);
    if (s.cmdr) { hud.appendChild(el("div", "cmdr", cmdr(s))); }
    hud.appendChild(el("div", "where", s.body || s.system || "Not on a body"));
    var doing = String(s.doing || "");
    if (doing && s.rigs_down) { doing += " - " + s.rigs_down + (s.rigs_down === 1 ? " rig down" : " rigs down"); }
    if (doing) { hud.appendChild(el("div", "what", doing)); }
    var session = s.session || {};
    if (session.seconds) { hud.appendChild(row(clockLabel(session), session.clock)); }
    if (s.tonnes_total) { hud.appendChild(row("MINED", number(s.tonnes_total) + " t")); }
    if (s.cr_hr) { hud.appendChild(row("CR/HR", s.cr_hr_text, "good")); }
    if (fig(s, "Est. value")) { hud.appendChild(row("EST. VALUE", fig(s, "Est. value"), "good")); }
    if (s.merits) { hud.appendChild(row("MERITS", (s.merits_estimated ? "est. " : "") + number(s.merits))); }
    var goal = goalBar(s);
    if (goal) { hud.appendChild(goal); }
    var meritGoal = meritBar(s);
    if (meritGoal) { hud.appendChild(meritGoal); }
    var hold = load(s);
    if (hold) {
      hud.appendChild(row("RHINO LOAD", number(hold.have) + " / " + number(hold.room) + " t"));
      hud.appendChild(meter(hold.share));
    }
    if ((s.tonnes || []).length) {
      var split = el("div", "split");
      (s.tonnes || []).slice(0, 6).forEach(function (t) {
        var one = el("span", "", t.commodity + " ");
        one.appendChild(el("b", "", number(t.tonnes)));
        split.appendChild(one);
      });
      hud.appendChild(split);
    }
    if (s.nearest || s.last_find) { hud.appendChild(el("div", "rule")); }
    if (s.nearest) {
      hud.appendChild(row("NEAREST", s.nearest.commodity));
      hud.appendChild(el("div", "note", bearing(s.nearest)));
    }
    var f = s.last_find;
    if (f) {
      var bits = [f.commodity];
      if (f.amount) { bits.push(f.amount); }
      if (f.rigs) { bits.push(f.rigs + "R"); }
      hud.appendChild(row("LAST FIND", bits.join("  ")));
      if (f.ago) { hud.appendChild(el("div", "note", f.ago)); }
    }
  }"""

_BAR_STYLE = """body { font-size: 22px; }
#hud { position: fixed; left: 0; right: 0; bottom: 0; display: flex; flex-wrap: wrap;
       align-items: center; gap: 4px 44px; box-sizing: border-box; padding: 12px 24px 14px;
       max-height: 100vh; overflow: hidden;
       /*GLASS*/ border-top: 3px solid var(--orange); transition: opacity 0.6s; }
.cell { white-space: nowrap; max-width: 100%; min-width: 0; }
.cmdr { font-size: 28px; font-weight: bold; color: var(--orange); letter-spacing: 1px;
        overflow: hidden; text-overflow: ellipsis; }
.where { font-size: 20px; color: var(--dim); overflow: hidden; text-overflow: ellipsis; }
.label { font-size: 20px; }
.figure { font-size: 30px; font-weight: bold; }
.small { font-size: 20px; font-weight: normal; }
.note { color: var(--dim); }
.meter { display: block; width: 300px; max-width: 100%; height: 10px; margin: 6px 0;
         border: 1px solid var(--dim); background: rgba(0, 0, 0, 0.45); }
.meter i { display: block; height: 100%; background: var(--amber); }
.last { margin-left: auto; }"""

_BAR_PAINT = _MORE_JS + """  function paint(s) {
    theme(s, 0.85);
    var who = el("div", "cell");
    who.appendChild(el("div", "cmdr", cmdr(s) || "EDSMT"));
    var place = String(s.body || s.system || "Not on a body");
    if (s.rigs_down) { place += " - " + s.rigs_down + (s.rigs_down === 1 ? " rig down" : " rigs down"); }
    who.appendChild(el("div", "where", place));
    hud.appendChild(who);
    var session = s.session || {};
    if (session.seconds) { hud.appendChild(cell(clockLabel(session), session.clock)); }
    if (s.tonnes_total) { hud.appendChild(cell("MINED", number(s.tonnes_total) + " t")); }
    if (fig(s, "t/hr")) { hud.appendChild(cell("T/HR", fig(s, "t/hr"))); }
    if (s.cr_hr) { hud.appendChild(cell("CR/HR", short(s.cr_hr), "good")); }
    if (fig(s, "Est. value")) { hud.appendChild(cell("EST. VALUE", short(digits(fig(s, "Est. value"))), "good")); }
    if (s.merits) { hud.appendChild(cell("MERITS", (s.merits_estimated ? "est. " : "") + number(s.merits))); }
    var goal = goalBar(s);
    if (goal) { hud.appendChild(goal); }
    var meritGoal = meritBar(s);
    if (meritGoal) { hud.appendChild(meritGoal); }
    var end = el("div", "cell last"), hold = load(s);
    if (hold) {
      end.appendChild(el("div", "label", "RHINO LOAD " + number(hold.have) + " / " + number(hold.room) + " t"));
      end.appendChild(meter(hold.share));
    }
    if (s.nearest) {
      var near = el("div", "small");
      near.appendChild(el("span", "label", "NEAREST "));
      near.appendChild(el("span", "", s.nearest.commodity + " "));
      near.appendChild(el("span", "note", bearing(s.nearest)));
      end.appendChild(near);
    }
    if (end.firstChild) { hud.appendChild(end); }
  }"""

# >>> 1.204 Y row 479: the overlay itself as one source. The scope the overlay
# draws - you in the middle, the deposits round you, your heading up - with
# the session's figures under it. Drawn from plain boxes: no picture is used.
_SCOPE_STYLE = """body { font-size: 22px; }
#hud { display: inline-block; box-sizing: border-box; width: 500px; max-width: calc(100% - 24px); margin: 12px;
       padding: 14px 20px 16px; /*GLASS*/ border-top: 5px solid var(--orange);
       border-radius: 4px; transition: opacity 0.6s; }
.cmdr { font-size: 28px; font-weight: bold; color: var(--orange); letter-spacing: 1px; }
.where { font-size: 22px; color: var(--amber); }
.label { font-size: 20px; }
.scope { position: relative; width: 100%; max-width: 420px; aspect-ratio: 1; margin: 26px auto 40px; }
.clip { position: absolute; left: 0; top: 0; right: 0; bottom: 0; border-radius: 50%; overflow: hidden; }
.area { position: absolute; box-sizing: border-box; border-radius: 50%; transform: translate(-50%, -50%); }
.area.border { border: 3px solid var(--amber); }
.area.plan { border: 3px dashed var(--green); }
.area.arrive { border: 2px solid var(--cyan); min-width: 20px; min-height: 20px; }
.cross { position: absolute; width: 16px; height: 16px; transform: translate(-50%, -50%);
         background: linear-gradient(var(--amber), var(--amber)) center / 100% 2px no-repeat,
                     linear-gradient(var(--amber), var(--amber)) center / 2px 100% no-repeat; }
.wp { position: absolute; box-sizing: border-box; width: 9px; height: 9px; margin: -4.5px 0 0 -4.5px;
      border: 2px solid var(--cyan); border-radius: 50%; }
.wp.current { width: 11px; height: 11px; margin: -5.5px 0 0 -5.5px; background: var(--cyan); }
.wp.done { width: 5px; height: 5px; margin: -2.5px 0 0 -2.5px; border-color: var(--dim); }
.rig { position: absolute; box-sizing: border-box; width: 22px; height: 22px; margin: -11px 0 0 -11px;
       border: 2px solid var(--amber); background: rgba(0, 0, 0, 0.45); }
.rig.far { border-color: var(--red); }
.rig.bare { width: 10px; height: 10px; margin: -5px 0 0 -5px; }
.num { position: absolute; font-size: 20px; line-height: 1; transform: translate(-50%, -50%); }
.num.far { color: var(--red); }
.flag { position: absolute; width: 2px; height: 18px; margin: -18px 0 0 -1px; background: var(--cyan); }
.flag i { position: absolute; left: 2px; top: 0; width: 0; height: 0; border-top: 5px solid transparent;
          border-bottom: 5px solid transparent; border-left: 11px solid var(--cyan); }
.ring { position: absolute; box-sizing: border-box; border: 1px solid var(--dim); border-radius: 50%;
        left: 50%; top: 50%; transform: translate(-50%, -50%); }
.ring.outer { border: 2px solid var(--orange); background: rgba(0, 0, 0, 0.35); }
.hair { position: absolute; background: var(--dim); opacity: 0.45; }
.hair.across { left: 0; right: 0; top: 50%; height: 1px; }
.hair.down { top: 0; bottom: 0; left: 50%; width: 1px; }
.you { position: absolute; left: 50%; top: 50%; width: 0; height: 0; margin: -13px 0 0 -9px;
       border-left: 9px solid transparent; border-right: 9px solid transparent;
       border-bottom: 22px solid var(--text); }
.mark { position: absolute; width: 14px; height: 14px; margin: -7px 0 0 -7px; box-sizing: border-box;
        border-radius: 50%; background: var(--amber); box-shadow: 0 0 6px #000; }
.mark.spent { background: transparent; border: 2px solid var(--dim); }
.mark.first { width: 20px; height: 20px; margin: -10px 0 0 -10px; background: var(--green); }
.tag { position: absolute; font-size: 20px; line-height: 1; white-space: nowrap; }
.north { position: absolute; font-size: 20px; font-weight: bold; color: var(--orange);
         transform: translate(-50%, -50%); }
.reach { position: absolute; right: 0; bottom: -24px; font-size: 20px; color: var(--dim); }
.facing { position: absolute; left: 0; bottom: -24px; font-size: 20px; color: var(--dim); }
.meter { display: block; height: 10px; margin: 3px 0 6px; border: 1px solid var(--dim);
         background: rgba(0, 0, 0, 0.45); }
.meter i { display: block; height: 100%; background: var(--amber); }
.pair .value { display: block; text-align: left; }
.note { font-size: 20px; color: var(--dim); }"""

_SCOPE_PAINT = _MORE_JS + """  function place(node, bearingDeg, share, facing) {
    var turn = (bearingDeg - (facing === null ? 0 : facing)) * Math.PI / 180;
    node.style.left = (50 + 50 * share * Math.sin(turn)).toFixed(2) + "%";
    node.style.top = (50 - 50 * share * Math.cos(turn)).toFixed(2) + "%";
    return Math.sin(turn);
  }
  function meets(a, b) {
    return a.left < b.right - 1 && b.left < a.right - 1 && a.top < b.bottom - 1 && b.top < a.bottom - 1;
  }
  // The words on the scope, the most wanted first: each goes beside its mark
  // where it touches nothing and stays on the panel, else it is left off.
  function settle(dish, nums, tags) {
    var taken = [], edge = hud.getBoundingClientRect();
    function box(node) { return node.getBoundingClientRect(); }
    function free(b) { return !taken.some(function (t) { return meets(b, t); }); }
    Array.prototype.forEach.call(dish.querySelectorAll(".you, .north, .reach, .facing"), function (n) {
      taken.push(box(n));
    });
    // A rig keeps its number while its square is clear of the others (corners
    // may touch); where they crowd, the later ones are small squares with none.
    nums.forEach(function (n) {
      var r = box(n.owner), b = { left: r.left + 3, right: r.right - 3, top: r.top + 1, bottom: r.bottom - 1 };
      if (free(b)) { taken.push(b); } else { n.owner.className += " bare"; n.remove(); }
    });
    Array.prototype.forEach.call(dish.querySelectorAll(".mark, .rig, .wp.current, .flag, .flag i"), function (n) {
      taken.push(box(n));
    });
    tags.forEach(function (tag) {
      // The current waypoint's words start outside its circle.
      var gap = Math.max(16, (tag.gap || 0) + 4), up = gap + 8, down = gap - 2, near = gap - 4;
      var fits = ["translate(" + gap + "px, -50%)", "translate(-100%, -50%) translate(-" + gap + "px, 0)",
              "translate(-50%, -100%) translate(0, -" + up + "px)", "translate(-50%, 0) translate(0, " + down + "px)",
              "translate(" + near + "px, -100%) translate(0, -10px)", "translate(" + near + "px, 10px)",
              "translate(-100%, -100%) translate(-" + near + "px, -10px)",
              "translate(-100%, 0) translate(-" + near + "px, 10px)"
             ].some(function (shift) {
        tag.style.transform = shift;
        var b = box(tag);
        if (b.left < edge.left + 4 || b.right > edge.right - 4 || !free(b)) { return false; }
        taken.push(b);
        return true;
      });
      if (!fits) { tag.remove(); }
    });
  }
  function paint(s) {
    theme(s, 0.85);
    if (s.cmdr) { hud.appendChild(el("div", "cmdr", cmdr(s))); }
    hud.appendChild(el("div", "where", s.body || s.system || "Not on a body"));
    var scope = s.scope || {}, marks = scope.marks || [];
    var facing = typeof scope.heading === "number" ? scope.heading : null;
    var reach = Number(scope.range_m) || 250;
    var dish = el("div", "scope");
    (scope.rings === false ? [1] : [1, 0.6667, 0.3333]).forEach(function (share, index) {
      var ring = el("div", "ring" + (index === 0 ? " outer" : ""));
      ring.style.width = ring.style.height = (share * 100).toFixed(2) + "%";
      dish.appendChild(ring);
    });
    dish.appendChild(el("div", "hair across"));
    dish.appendChild(el("div", "hair down"));
    var north = el("div", "north", "N");
    place(north, 0, 1.08, facing);
    dish.appendChild(north);
    var clip = el("div", "clip"), nums = [], tags = [], next = null;
    dish.appendChild(clip);
    function share(p) { return (Number(p.distance_m) || 0) / reach; }
    function at(cls, p, parent) {
      var node = el("div", cls);
      place(node, Number(p.bearing) || 0, share(p), facing);
      (parent || clip).appendChild(node);
      return node;
    }
    function circle(cls, p, metres) {
      var node = at("area " + cls, p);
      node.style.width = node.style.height = (100 * (Number(metres) || 0) / reach).toFixed(2) + "%";
    }
    function words(cls, text, spot, list) {
      var node = el("div", cls, text);
      node.style.left = spot.style.left;
      node.style.top = spot.style.top;
      dish.appendChild(node);
      list.push(node);
    }
    if (scope.planning) { circle("plan", scope.planning, scope.planning.radius_m); }
    if (scope.border) {
      circle("border", scope.border, scope.border.radius_m);
      if (share(scope.border) <= 1) { at("cross", scope.border); }
    }
    (scope.waypoints || []).forEach(function (w) {
      if (w.state === "current") { next = w; }
      if (share(w) > 1) { return; }
      if (w.state === "current") { circle("arrive", w, scope.arrive_m); }
      var dot = at("wp " + w.state, w);
      if (w.state === "current") {
        words("tag", "WP " + w.n, dot, tags);
        tags[tags.length - 1].arrive = scope.arrive_m;
      }
    });
    var first = true;
    marks.forEach(function (m) {
      var best = first && !m.spent;
      if (best) { first = false; }
      var dot = at("mark" + (m.spent ? " spent" : "") + (best ? " first" : ""),
                   { bearing: m.bearing, distance_m: Math.min(reach, m.distance_m) }, dish);
      if (best) { words("tag", m.commodity + " " + m.distance, dot, tags); }
    });
    if (tags.length > 1) { tags.reverse(); }       // the deposit's name before the waypoint's
    (scope.rigs || []).forEach(function (r) {
      var box = at("rig" + (r.far ? " far" : ""), r, dish);
      words("num" + (r.far ? " far" : ""), r.label, box, nums);
      nums[nums.length - 1].owner = box;
    });
    (scope.markers || []).forEach(function (m) {
      var flag = at("flag", m, dish);
      flag.appendChild(el("i", ""));
      words("tag", m.name, flag, tags);
    });
    dish.appendChild(el("div", "you"));
    dish.appendChild(el("div", "reach", "ring " + String(scope.range || "")));
    dish.appendChild(el("div", "facing", facing === null ? "north up" : "heading " + ("00" + facing).slice(-3) + "\\u00b0"));
    hud.appendChild(dish);
    if (next) {
      hud.appendChild(row("WP " + next.n, next.distance + "  " + ("00" + next.bearing).slice(-3) + "\\u00b0"));
    }
    if (scope.planning) { hud.appendChild(el("div", "note", scope.planning.words)); }
    if (s.nearest) {
      hud.appendChild(row("NEAREST", s.nearest.commodity));
      hud.appendChild(el("div", "note", bearing(s.nearest)));
    } else {
      hud.appendChild(el("div", "note", marks.length ? "Nothing left to mine on the scope" : "No deposit on the scope"));
    }
    var session = s.session || {};
    if (session.seconds) { hud.appendChild(row(clockLabel(session), session.clock)); }
    if (s.tonnes_total) { hud.appendChild(row("MINED", number(s.tonnes_total) + " t")); }
    if (s.cr_hr) { hud.appendChild(row("CR/HR", s.cr_hr_text, "good")); }
    if (s.merits) { hud.appendChild(row("MERITS", (s.merits_estimated ? "est. " : "") + number(s.merits))); }
    if (s.rigs_down) { hud.appendChild(row("RIGS DOWN", s.rigs_down)); }
    var goal = goalBar(s);
    if (goal) { hud.appendChild(goal); }
    var meritGoal = meritBar(s);
    if (meritGoal) { hud.appendChild(meritGoal); }
    // A short source: the dish gives up the height the figures need, and
    // only then are the words on it placed.
    var over = hud.getBoundingClientRect().bottom - (window.innerHeight - 8);
    if (over > 0) { dish.style.maxWidth = Math.max(180, dish.offsetWidth - over) + "px"; }
    tags.forEach(function (tag) {
      if (tag.arrive) { tag.gap = Math.min(60, dish.offsetWidth / 2 * tag.arrive / reach); }
    });
    settle(dish, nums, tags);
  }
"""
# <<< 1.204 Y row 479


# 1.204: the second screen. A page of its own for a phone or tablet: a solid
# background, one column that fits a narrow screen, the figures as they stand
# and the latest map picture. Nothing on it can be pressed or sent.
SCREEN_PAGE = """<!doctype html>
<html lang="en-GB">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>EDSMT - second screen</title>
<style>
/*LOOK*/
:root { --panel: rgb(11, 19, 34); }
html, body { margin: 0; padding: 0; background: var(--void); color: var(--text); }
body { font-family: var(--words); font-size: 20px; line-height: 1.35; }
#hud { box-sizing: border-box; max-width: 640px; margin: 0 auto; padding: 12px; }
.card { /*GLASS*/ border-top: 4px solid var(--orange); border-radius: 4px;
        padding: 10px 14px 12px; margin-bottom: 10px; }
.cmdr { font-size: 26px; font-weight: bold; color: var(--orange); letter-spacing: 1px; overflow-wrap: anywhere; }
.where { color: var(--amber); overflow-wrap: anywhere; }
.row { display: flex; justify-content: space-between; align-items: baseline; gap: 16px; }
.label { color: var(--dim); letter-spacing: 1px; }
.value { font-weight: bold; text-align: right; overflow-wrap: anywhere; }
.good { color: var(--green); }
.item { padding-left: 14px; }
.big { font-size: 32px; font-weight: bold; }
.bar { height: 14px; background: #000; border-radius: 3px; margin-top: 6px; }
.fill { height: 14px; background: var(--green); border-radius: 3px; }
.note, .foot { color: var(--dim); font-size: 17px; }
img { display: block; width: 100%; height: auto; border-radius: 4px; }
.stale { opacity: 0.45; }
</style>
</head>
<body>
<div id="hud"></div>
<script>
(function () {
  var hud = document.getElementById("hud");
  var misses = 0, tick = 0;
  var picture = document.createElement("img");
  picture.alt = "The map picture";
  picture.style.display = "none";
  picture.addEventListener("load", function () { picture.style.display = "block"; });
  picture.addEventListener("error", function () { picture.style.display = "none"; });
  function el(tag, cls, words) {
    var node = document.createElement(tag);
    if (cls) { node.className = cls; }
    if (words !== undefined) { node.textContent = String(words); }
    return node;
  }
  function row(label, value, cls) {
    var line = el("div", "row");
    line.appendChild(el("span", "label", label));
    line.appendChild(el("span", "value" + (cls ? " " + cls : ""), value));
    return line;
  }
  function number(n) { return Number(n || 0).toLocaleString("en-GB"); }
  function wash(hex, alpha) {
    var n = parseInt(hex.slice(1), 16);
    return "rgba(" + (n >> 16 & 255) + ", " + (n >> 8 & 255) + ", " + (n & 255) + ", " + alpha + ")";
  }
  function cmdr(s) {
    var name = String(s.cmdr || "");
    return !name || /^cmdr /i.test(name) ? name : "CMDR " + name;
  }
  function paint(s) {
    var key, colours = s.colours || {}, sheet = document.documentElement.style;
    for (key in colours) {
      if (/^#[0-9a-f]{6}$/.test(colours[key])) { sheet.setProperty("--" + key, colours[key]); }
    }
    if (/^#[0-9a-f]{6}$/.test(colours.dim || "")) {
      sheet.setProperty("--panel", wash(colours.dim, 0.12));
      sheet.setProperty("--edge", wash(colours.dim, 0.5));
      sheet.setProperty("--grid", wash(colours.dim, 0.1));
    }
    if (picture.parentNode) { picture.parentNode.removeChild(picture); }
    while (hud.firstChild) { hud.removeChild(hud.firstChild); }
    var top = el("div", "card");
    top.appendChild(el("div", "cmdr", cmdr(s) || "EDSMT"));
    top.appendChild(el("div", "where", s.body || s.system || "Not on a body"));
    if (s.system && s.body) { top.appendChild(el("div", "note", s.system)); }
    if (s.doing) { top.appendChild(el("div", "", s.doing)); }
    hud.appendChild(top);
    var session = s.session || {};
    var mid = el("div", "card");
    var title = session.running ? (session.paused ? "SESSION - PAUSED" : "SESSION") : "LAST SESSION";
    if (!session.running && !session.seconds) { title = "NO SESSION RUNNING"; }
    mid.appendChild(row(title, session.seconds ? session.clock : ""));
    mid.appendChild(el("div", "big", number(s.tonnes_total) + " t"));
    var goal = s.goal;
    if (goal) {
      mid.appendChild(row("GOAL", number(goal.have) + " / " + number(goal.target) + " t", goal.done ? "good" : ""));
      var bar = el("div", "bar"), fill = el("div", "fill");
      fill.style.width = Math.max(0, Math.min(100, Math.round(Number(goal.share || 0) * 100))) + "%";
      bar.appendChild(fill);
      mid.appendChild(bar);
    }
    (s.tonnes || []).slice(0, 8).forEach(function (t) {
      mid.appendChild(row(t.commodity, number(t.tonnes) + " t", "item"));
    });
    var meritGoal = s.merit_goal;
    if (meritGoal) {
      mid.appendChild(row("MERIT GOAL", number(meritGoal.have) + " / " + number(meritGoal.target), meritGoal.done ? "good" : ""));
      var rail = el("div", "bar"), done = el("div", "fill");
      done.style.width = Math.max(0, Math.min(100, Math.round(Number(meritGoal.share || 0) * 100))) + "%";
      rail.appendChild(done);
      mid.appendChild(rail);
    }
    if (s.cr_hr) { mid.appendChild(row("CR/HR", s.cr_hr_text, "good")); }
    if (s.merits) { mid.appendChild(row("MERITS", (s.merits_estimated ? "est. " : "") + number(s.merits))); }
    if (s.rigs_down) { mid.appendChild(row("RIGS DOWN", s.rigs_down)); }
    hud.appendChild(mid);
    var near = s.nearest, find = s.last_find;
    if (near || find) {
      var low = el("div", "card");
      if (near) {
        low.appendChild(row("NEAREST", near.commodity));
        low.appendChild(el("div", "note", near.distance + "   " + ("00" + near.bearing).slice(-3) + "\u00b0 " + near.compass));
      }
      if (find) {
        var bits = [find.commodity];
        if (find.amount) { bits.push(find.amount); }
        if (find.rigs) { bits.push(find.rigs + "R"); }
        low.appendChild(row("LAST FIND", bits.join("  ")));
        low.appendChild(el("div", "note", [find.where, find.ago].filter(function (w) { return w; }).join(" - ")));
      }
      hud.appendChild(low);
    }
    var map = el("div", "card");
    map.appendChild(el("div", "label", "MAP"));
    map.appendChild(picture);
    hud.appendChild(map);
    hud.appendChild(el("div", "foot", "Read only. EDSMT " + String(s.version || "") + " - updated " + String(s.updated || "")));
  }
  function ask() {
    tick += 1;
    fetch("state.json", { cache: "no-store" })
      .then(function (answer) { if (!answer.ok) { throw new Error(answer.status); } return answer.json(); })
      .then(function (s) {
        misses = 0; paint(s); hud.className = "";
        if (tick % 5 === 1) { picture.src = "map.png?n=" + tick; }
      })
      .catch(function () { misses += 1; if (misses >= 3) { hud.className = "stale"; } })
      .then(function () { setTimeout(ask, 2000); });
  }
  ask();
}());
</script>
</body>
</html>
"""

def _wear(page):
    """The page in the one look every card has (cardlook.py)."""
    return page.replace("/*LOOK*/", CL.CSS + "\n" + _ROOT).replace("/*GLASS*/", CL.GLASS)


SCREEN_PAGE = _wear(SCREEN_PAGE)


# >>> 1.204 screen hologram -------------------------
# The second screen runs the hologram page's own script, unchanged. Around it
# stand three things of the same names the script asks for: a clock that
# keeps this PC's time on a phone, a fetch that asks the second screen's
# addresses, and a film reader that cuts frames from a sheet.
_SCREEN_HOLOGRAM_STYLE = """#holo { position: fixed; right: 8px; bottom: 8px; width: 38vw; max-width: 260px;
        aspect-ratio: 3 / 4; pointer-events: none; z-index: 5; }
#holo canvas { position: absolute; left: 0; top: 0; width: 100%; height: 100%; opacity: 0; }
body.holo-full { background: #000; }
body.holo-full #hud { display: none; }
body.holo-full #holo { left: 0; top: 0; right: 0; bottom: 0; width: auto; max-width: none;
        height: 100%; aspect-ratio: auto; }
#holoback, #holohint { display: none; }
body.holo-full { touch-action: none; user-select: none; -webkit-user-select: none; overscroll-behavior: none; }
body.holo-full #holoback { display: block; position: fixed; left: 0; top: 0; width: 100%; height: 100%; z-index: 4; }
body.holo-full #holohint { display: block; position: fixed; left: 0; right: 0; bottom: 14px; z-index: 6; opacity: 0;
        text-align: center; color: var(--text); font-size: 14px; line-height: 1.5; transition: opacity 0.6s;
        text-shadow: 0 0 4px #000, 0 0 4px #000; }
"""
# 1.204 E8: the hologram-only page's own touches. Two fingers (or the wheel)
# zoom, one finger moves, a tap picks the next background and two taps put it
# back. All of it is kept on the phone; nothing is sent to this PC. The
# backgrounds are drawn here in the theme's colours: no picture is fetched.
_SCREEN_HOLOGRAM_TOUCH = r"""(function () {
  var NAMES = ["Projector and stars", "Projector", "Stars", "Grid", "Plain"], LEAST = 0.35, MOST = 3, KEY = "edsmt-hologram";
  var HOW = "Pinch to zoom, drag to move, tap for the next background, tap twice to put it back";
  var holo = document.getElementById("holo"), back = document.getElementById("holoback");
  var hint = document.getElementById("holohint");
  var view = { zoom: 1, x: 0, y: 0, back: 0 }, fingers = {}, moved = false, tapAt = -1000, tapTimer = 0;
  var hintTimer = 0, drawn = "", many = false;
  if (document.body.className.indexOf("holo-full") < 0) { return; }
  function between(value, low, high) { return Math.max(low, Math.min(high, value)); }
  function real(value, other) { return typeof value === "number" && isFinite(value) ? value : other; }
  function tidy() {
    // x and y are parts of the screen, so turning the phone keeps the place.
    // However it is moved, a good part of the face stays on the screen.
    var room;
    view.zoom = between(real(view.zoom, 1), LEAST, MOST);
    room = 0.5 * Math.max(1, view.zoom);
    view.x = between(real(view.x, 0), -room, room);
    view.y = between(real(view.y, 0), -room, room);
    view.back = NAMES[view.back] ? view.back : 0;
  }
  function load() {
    var held;
    try { held = JSON.parse(window.localStorage.getItem(KEY) || "null"); } catch (e) { held = null; }
    if (held && typeof held === "object") {
      view.zoom = held.zoom; view.x = held.x; view.y = held.y; view.back = NAMES.indexOf(held.back);
    }
    tidy();
  }
  function save() {
    try {
      window.localStorage.setItem(KEY, JSON.stringify({ zoom: view.zoom, x: view.x, y: view.y, back: NAMES[view.back] }));
    } catch (e) { return; }
  }
  function place() {
    var at = "translate(" + (view.x * window.innerWidth).toFixed(1) + "px, "
      + (view.y * window.innerHeight).toFixed(1) + "px) scale(" + view.zoom.toFixed(3) + ")";
    holo.style.transform = at;
    shade();
    draw();
  }
  function shade() {
    // The film is see-through: behind it, stars and lines are dimmed so they
    // do not show as specks on the face. It comes and goes with the face. With
    // the projector it stops at the chin, so the light below stays bright.
    var w = window.innerWidth, h = window.innerHeight, tall = Math.min(h, w * 1.347), name = NAMES[view.back], beam = name === "Projector and stars";
    document.getElementById("face").style.background = name === "Plain" || name === "Projector" ? "none"
      : "radial-gradient(ellipse " + (tall * 0.36).toFixed(0) + "px " + (tall * (beam ? 0.4 : 0.52)).toFixed(0) + "px at 50% "
        + (h - tall * (beam ? 0.6 : 0.52)).toFixed(0) + "px, rgba(0,0,0,0.92) 72%, rgba(0,0,0,0) 100%)";
  }
  function say(words, long) {
    hint.textContent = words; hint.style.opacity = 0.85;
    window.clearTimeout(hintTimer);
    hintTimer = window.setTimeout(function () { hint.style.opacity = 0; }, long ? 7000 : 1600);
  }
  function rgb(name, other) {
    var text = window.getComputedStyle(document.documentElement).getPropertyValue(name).trim();
    if (!/^#[0-9a-f]{6}$/i.test(text)) { text = other; }
    return [1, 3, 5].map(function (i) { return parseInt(text.slice(i, i + 2), 16); }).join(",");
  }
  function projector(ctx, w, h, main) {
    // The pad it stands on and the light out of it, under the face wherever
    // the face has been put.
    var face = Math.min(w, h * 0.74) * view.zoom, cx = w * (0.5 + view.x);
    var foot = h * (0.5 + view.y) + h * 0.5 * view.zoom - face * 0.13, i, light, wide = face * 0.3, flat = wide * 0.2;
    var top = foot - face * 1.15;
    light = ctx.createLinearGradient(0, foot, 0, top);
    light.addColorStop(0, "rgba(" + main + ",0.42)"); light.addColorStop(0.5, "rgba(" + main + ",0.12)");
    light.addColorStop(1, "rgba(" + main + ",0)");
    ctx.fillStyle = light;
    ctx.beginPath(); ctx.moveTo(cx - wide * 0.75, foot); ctx.lineTo(cx - face * 0.56, top);
    ctx.lineTo(cx + face * 0.56, top); ctx.lineTo(cx + wide * 0.75, foot);
    ctx.ellipse(cx, foot, wide * 0.75, flat * 0.75, 0, 0, Math.PI); ctx.closePath(); ctx.fill();
    ctx.save(); ctx.translate(cx, foot); ctx.scale(1, 0.2);
    light = ctx.createRadialGradient(0, 0, 0, 0, 0, wide * 1.7);
    light.addColorStop(0, "rgba(" + main + ",0.6)"); light.addColorStop(0.45, "rgba(" + main + ",0.2)");
    light.addColorStop(1, "rgba(" + main + ",0)");
    ctx.fillStyle = light; ctx.beginPath(); ctx.arc(0, 0, wide * 1.7, 0, 2 * Math.PI); ctx.fill();
    ctx.restore();
    for (i = 0; i < 3; i += 1) {
      ctx.strokeStyle = "rgba(" + main + "," + [0.9, 0.5, 0.25][i] + ")"; ctx.lineWidth = Math.max(1, face / 220);
      ctx.beginPath(); ctx.ellipse(cx, foot, wide * (0.75 + 0.3 * i), flat * (0.75 + 0.3 * i), 0, 0, 2 * Math.PI); ctx.stroke();
    }
  }
  function stars(ctx, w, h, main, second) {
    // The same sky every time: the places come from a sum, not from chance.
    var seed = 7, i, x, y, bright, size, many = Math.round(Math.min(420, w * h / 1500));
    function next() { seed = (seed * 16807) % 2147483647; return seed / 2147483647; }
    [[0.2, 0.25, 0.75, main, 0.17], [0.85, 0.6, 0.7, second, 0.13], [0.4, 0.95, 0.6, main, 0.1]].forEach(function (cloud) {
      var r = cloud[2] * Math.max(w, h), glow = ctx.createRadialGradient(cloud[0] * w, cloud[1] * h, 0, cloud[0] * w, cloud[1] * h, r);
      glow.addColorStop(0, "rgba(" + cloud[3] + "," + cloud[4] + ")"); glow.addColorStop(1, "rgba(" + cloud[3] + ",0)");
      ctx.fillStyle = glow; ctx.fillRect(0, 0, w, h);
    });
    for (i = 0; i < many; i += 1) {
      x = next() * w; y = next() * h; bright = next(); size = 0.5 + 1.3 * bright * bright * bright;
      ctx.fillStyle = "rgba(" + (next() < 0.15 ? main : "235,240,255") + "," + (0.25 + 0.65 * bright).toFixed(2) + ")";
      ctx.beginPath(); ctx.arc(x, y, size, 0, 2 * Math.PI); ctx.fill();
    }
  }
  function grid(ctx, w, h, main) {
    // A floor running off to a lit horizon.
    var sky = h * 0.62, i, y, glow = ctx.createLinearGradient(0, sky - h * 0.3, 0, sky);
    glow.addColorStop(0, "rgba(" + main + ",0)"); glow.addColorStop(1, "rgba(" + main + ",0.2)");
    ctx.fillStyle = glow; ctx.fillRect(0, sky - h * 0.3, w, h * 0.3);
    ctx.lineWidth = 1;
    for (i = 0; i < 14; i += 1) {
      y = sky + (h - sky) * Math.pow(i / 13, 2.2);
      ctx.strokeStyle = "rgba(" + main + "," + (0.55 - 0.02 * i).toFixed(2) + ")";
      ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(w, y); ctx.stroke();
    }
    for (i = -16; i <= 16; i += 1) {
      ctx.strokeStyle = "rgba(" + main + ",0.3)";
      ctx.beginPath(); ctx.moveTo(w / 2 + i * w * 0.045, sky); ctx.lineTo(w / 2 + i * w * 0.3, h); ctx.stroke();
    }
  }
  function draw() {
    var w = window.innerWidth, h = window.innerHeight, sharp = Math.min(2, window.devicePixelRatio || 1);
    var main = rgb("--orange", "#ff9d00"), second = rgb("--cyan", "#37c6d4"), name = NAMES[view.back], ctx;
    var mark = [name, w, h, sharp, main, second, name.indexOf("Projector") === 0 ? [view.zoom, view.x, view.y] : ""].join("|");
    if (mark === drawn) { return; }
    drawn = mark;
    back.width = Math.round(w * sharp); back.height = Math.round(h * sharp);
    ctx = back.getContext("2d");
    ctx.setTransform(sharp, 0, 0, sharp, 0, 0);
    ctx.clearRect(0, 0, w, h);
    if (name === "Stars" || name === "Projector and stars") { stars(ctx, w, h, main, second); }
    if (name.indexOf("Projector") === 0) { projector(ctx, w, h, main); }
    if (name === "Grid") { grid(ctx, w, h, main); }
  }
  function zoomAt(by, x, y) {
    // What is under the fingers stays under them.
    var was = view.zoom, w = window.innerWidth, h = window.innerHeight, px, py;
    view.zoom = between(was * by, LEAST, MOST);
    px = x / w - 0.5; py = y / h - 0.5;
    view.x = px - (px - view.x) * view.zoom / was;
    view.y = py - (py - view.y) * view.zoom / was;
    tidy();
  }
  function down() { return Object.keys(fingers).map(function (id) { return fingers[id]; }); }
  function middle(two) { return [(two[0].x + two[1].x) / 2, (two[0].y + two[1].y) / 2, Math.hypot(two[0].x - two[1].x, two[0].y - two[1].y)]; }
  function tap() {
    var now = window.performance.now();
    window.clearTimeout(tapTimer);
    if (now - tapAt < 320) {
      tapAt = -1000; view.zoom = 1; view.x = 0; view.y = 0;
      place(); save(); say("Put back", false);
      return;
    }
    tapAt = now;
    tapTimer = window.setTimeout(function () {
      view.back = (view.back + 1) % NAMES.length;
      place(); save(); say("Background: " + NAMES[view.back], false);
    }, 330);
  }
  document.addEventListener("pointerdown", function (e) {
    if (!down().length) { moved = false; many = false; }
    fingers[e.pointerId] = { x: e.clientX, y: e.clientY, x0: e.clientX, y0: e.clientY };
    if (down().length > 1) { many = true; }
  });
  document.addEventListener("pointermove", function (e) {
    var one = fingers[e.pointerId], was, now;
    if (!one) { return; }
    was = down();
    if (was.length === 2) {
      was = middle(was); one.x = e.clientX; one.y = e.clientY; now = middle(down());
      view.x += (now[0] - was[0]) / window.innerWidth; view.y += (now[1] - was[1]) / window.innerHeight;
      zoomAt(was[2] > 4 ? now[2] / was[2] : 1, now[0], now[1]);
      place();
      return;
    }
    // A finger never lands quite still: under 8 pixels it is a tap.
    if (!moved && Math.hypot(e.clientX - one.x0, e.clientY - one.y0) < 8) { return; }
    moved = true;
    if (was.length === 1) {
      view.x += (e.clientX - one.x) / window.innerWidth; view.y += (e.clientY - one.y) / window.innerHeight;
      tidy(); place();
    }
    one.x = e.clientX; one.y = e.clientY;
  });
  function up(e) {
    if (!fingers[e.pointerId]) { return; }
    delete fingers[e.pointerId];
    if (down().length) { return; }
    if (moved || many) { save(); } else if (e.type === "pointerup") { tap(); }
  }
  document.addEventListener("pointerup", up);
  document.addEventListener("pointercancel", up);
  document.addEventListener("wheel", function (e) {
    e.preventDefault(); zoomAt(Math.exp(-between(e.deltaY, -200, 200) / 600), e.clientX, e.clientY); place(); save();
  }, { passive: false });
  document.addEventListener("gesturestart", function (e) { e.preventDefault(); });
  window.addEventListener("resize", place);
  load(); place(); say(HOW, true);
  window.setInterval(draw, 2000);       // the theme's colours may change
}());"""
_SCREEN_HOLOGRAM_SHIM = r"""(function () {
  var askPc = window.fetch.bind(window), Clock = window.Date;
  var skew = 0, bestTrip = Infinity, bestAt = 0, polls = 0, sheets = {}, order = [], KEEP = 4;
  var Date = { now: function () { return Clock.now() + skew; } };
  if (/[?&]hologram=full\b/.test(window.location.search)) { document.body.className = "holo-full"; }
  function sheet(at) {
    var old;
    if (sheets[at]) { return sheets[at]; }
    sheets[at] = askPc(at).then(function (answer) {
      var lay;
      if (!answer.ok) { throw new Error(answer.status); }
      lay = String(answer.headers.get("X-EDSMT-Film") || "").split(",").map(Number);
      if (!(lay[0] > 0 && lay[1] > 0 && lay[2] > 0 && lay[3] > 0)) { throw new Error("no layout"); }
      return answer.blob().then(function (blob) { return createImageBitmap(blob); }).then(function (picture) {
        return { picture: picture, frames: lay[0], cols: lay[1], w: lay[2], h: lay[3] };
      });
    });
    sheets[at].catch(function () { delete sheets[at]; });
    order.push(at);
    while (order.length > KEEP) { old = order.shift(); if (old !== at) { delete sheets[old]; } }
    return sheets[at];
  }
  function fetch(at, options) {
    var film = /^hologram\/(?!sign\/)(.+)\.avif$/.exec(String(at)), sent;
    if (at === "hologram.json") {
      sent = Clock.now(); polls += 1;
      return askPc("screen-hologram.json", options).then(function (answer) {
        var back = Clock.now(), there = Number(answer.headers.get("X-EDSMT-Now")), trip = back - sent;
        // The answer that came back quickest tells this PC's time best; asked afresh now and then.
        if (answer.ok && there > 0 && (trip <= bestTrip || polls - bestAt > 300)) {
          skew = there - (sent + back) / 2; bestTrip = trip; bestAt = polls;
        }
        return answer;
      });
    }
    if (film) {
      return sheet("screen-hologram/sheet/" + film[1] + ".png").then(function (held) {
        return { ok: true, arrayBuffer: function () { return held; } };
      });
    }
    return askPc("screen-" + at, options);
  }
  function ImageDecoder(init) {
    var held = init.data, cell = document.createElement("canvas");
    cell.width = held.w; cell.height = held.h;
    cell.displayWidth = held.w; cell.displayHeight = held.h;
    cell.close = function () { return undefined; };
    this.tracks = { ready: Promise.resolve(), selectedTrack: { frameCount: held.frames } };
    this.decode = function (ask) {
      var index = Math.max(0, Math.min(held.frames - 1, ask.frameIndex || 0)), ctx;
      try {
        ctx = cell.getContext("2d");
        ctx.clearRect(0, 0, held.w, held.h);
        ctx.drawImage(held.picture, (index % held.cols) * held.w, Math.floor(index / held.cols) * held.h,
                      held.w, held.h, 0, 0, held.w, held.h);
      } catch (e) { return Promise.reject(e); }
      return Promise.resolve({ image: cell });
    };
    this.close = function () { return undefined; };
  }
  /*HOLOGRAM*/
}());"""


def hologram_script():
    """The hologram page's own script, as it stands in HOLOGRAM_PAGE."""
    _head, _tag, rest = HOLOGRAM_PAGE.partition("<script>")
    script, _end, _tail = rest.partition("</script>")
    return script.strip()


def screen_hologram_script():
    """That script for the second screen, or "" should it ever stop asking
    for the three things by the names they are stood in for by."""
    script = hologram_script()
    asked = ('typeof ImageDecoder === "undefined"', "new ImageDecoder(", "Date.now()",
             'fetch("hologram.json"', 'getElementById("face")', 'getElementById("ring")')
    if not script.startswith("(function () {") or not all(word in script for word in asked):
        return ""
    return _SCREEN_HOLOGRAM_SHIM.replace("/*HOLOGRAM*/", script.rstrip(";") + ";")


def screen_with_hologram(page):
    """The second screen's page with the hologram on it: one box in the
    corner, clear until a voice speaks. The page as it was if it has no
    place for it."""
    script = screen_hologram_script()
    if not script or page.count("</style>") != 1 or page.count("</body>") != 1 or 'id="holo"' in page:
        return page
    box = '<div id="holo"><canvas id="face"></canvas><canvas id="ring"></canvas></div>\n'
    box = '<canvas id="holoback"></canvas>' + box + '<div id="holohint"></div>\n'
    page = page.replace("</style>", _SCREEN_HOLOGRAM_STYLE + "</style>")
    return page.replace("</body>", box + "<script>\n" + script + "\n</script>\n<script>\n"
                        + _SCREEN_HOLOGRAM_TOUCH + "\n</script>\n</body>")


SCREEN_PAGE = screen_with_hologram(SCREEN_PAGE)
# <<< 1.204 screen hologram ------------------------------------------------------
OVERLAY_PAGE = _wear(_HEAD % ("EDSMT - Rhino session", _OVERLAY_STYLE, _OVERLAY_PAINT))
VIEWER_PAGE = _wear(_HEAD % ("EDSMT - viewer card", _VIEWER_STYLE, _VIEWER_PAINT))
CARDS_PAGE = _wear(_HEAD % ("EDSMT - cards", _CARDS_STYLE, _CARDS_PAINT))
STRIP_PAGE = _wear(_HEAD % ("EDSMT - strip", _STRIP_STYLE, _STRIP_PAINT))
PANEL_PAGE = _wear(_HEAD % ("EDSMT - panel", _PANEL_STYLE, _PANEL_PAINT))
BAR_PAGE = _wear(_HEAD % ("EDSMT - bar", _BAR_STYLE, _BAR_PAINT))
SCOPE_PAGE = _wear(_HEAD % ("EDSMT - scope", _SCOPE_STYLE, _SCOPE_PAINT))    # 1.204 Y row 479
# Every page a Browser Source can be given, by its address.
PAGES = {"/": OVERLAY_PAGE, "/overlay": OVERLAY_PAGE, "/viewer": VIEWER_PAGE,
         "/cards": CARDS_PAGE, "/strip": STRIP_PAGE, "/panel": PANEL_PAGE,
         "/bar": BAR_PAGE, "/screen": SCREEN_PAGE, "/scope": SCOPE_PAGE}
# 1.204: the all-in-one layouts the app offers, each a choice: its address,
# its name, what it is, and the size to give its Browser Source.
LAYOUTS = (
    ("/strip", "Strip", "One line across the top of the scene: CMDR, body, time, "
     "tonnes, Cr/hr, merits, rigs, the Rhino's load and the nearest deposit.", "1920 x 100"),
    ("/panel", "Panel", "Everything in one panel for a side of the scene, with the "
     "tonnes by commodity and your last find.", "530 x 720"),
    ("/bar", "Bar", "A bar along the bottom of the scene, with bigger figures.",
     "1920 x 1080"),
    # 1.204 Y row 479
    ("/scope", "Scope", "The overlay itself: its scope, with the deposits round you and "
     "your heading up, and the session's figures under it.", "530 x 920"),
)

# The browser is told the same thing the pages promise: their own address
# and nothing else.
PAGE_POLICY = ("default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; "
               "connect-src 'self'; img-src 'self'; font-src 'self'; base-uri 'none'; form-action 'none'")


# -- the server ----------------------------------------------------------------

class _Handler(http.server.BaseHTTPRequestHandler):
    """A handful of addresses, GET and HEAD only, nothing written to a console."""

    server_version = "EDSMT"
    sys_version = ""
    timeout = 5

    def log_message(self, *_args):
        # A windowed exe has no console to write to; nothing is logged.
        return

    def _send(self, status, kind, data, extra=None):
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        for name, value in (extra or {}).items():
            self.send_header(name, value)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def _host_ok(self):
        """Only this PC's own names for itself. A web page elsewhere that
        points its own name at 127.0.0.1 is still another site."""
        host = str(self.headers.get("Host") or "").strip().lower()
        port = self.server.server_address[1]
        if host in ("127.0.0.1", "localhost", "127.0.0.1:%d" % port, "localhost:%d" % port):
            return True
        # The second screen and the streaming PC: both are given this PC's
        # number on the home network; never a name.
        stream = self.server.stream
        return bool(stream.lan or stream.two_pc) and lan_host_ok(host)

    def _from_here(self):
        return str(self.client_address[0]) in ("127.0.0.1", "::1", "::ffff:127.0.0.1")

    def do_GET(self):
        stream = self.server.stream
        if not self._host_ok():
            return self._send(403, "text/plain; charset=utf-8", b"Not from here.")
        parts = urllib.parse.urlsplit(self.path)
        path = parts.path
        # >>> 1.204 screen hologram: the second screen's own hologram addresses,
        # answered before the three-address rule below is asked.
        holo = screen_hologram_answer(stream, path, self._from_here(), self.client_address[0])
        if holo is not None:
            return self._send(*holo)
        # <<< 1.204 screen hologram
        if not self._from_here():
            # Another device: only with the second screen on, only from a
            # home network, and only the three addresses made for it. With
            # the streaming PC switched on: the OBS pages. The Stream Deck
            # buttons press things in the app, so they stay this PC's own.
            client = self.client_address[0]
            open_to_it = ((stream.lan and lan_path_ok(path))
                          or (stream.two_pc and (SP.path_ok(path) or font_file(path) is not None)))
            if not (open_to_it and lan_client_ok(client)):
                return self._send(403, "text/plain; charset=utf-8", b"Not from here.")
            if client != self.connection.getsockname()[0]:      # not this PC by its own number
                stream.visits.note(client, path, time.time())
        # 1.204: a button. The press is left for the app to take; nothing
        # here reaches into it.
        if path.startswith(DK.PREFIX):
            action = DK.parse(path, parts.query, stream.deck_key)
            if action is None or self.command != "GET":
                return self._send(404, "text/plain; charset=utf-8", b"Not found.")
            stream.press(action)
            return self._send(200, "text/plain; charset=utf-8",
                              ("OK: %s" % DK.NAMES[action]).encode("utf-8"))
        if path.startswith("/font/"):
            found = font_file(path)
            try:
                with open(found, "rb") as handle:
                    return self._send(200, "font/ttf", handle.read())
            except (OSError, TypeError):
                return self._send(404, "text/plain; charset=utf-8", b"Not found.")
        if path == SP.SETUP_PATH:
            return self._send(200, "text/html; charset=utf-8", SP.SETUP_PAGE.encode("utf-8"),
                              {"Content-Security-Policy": PAGE_POLICY})
        if path == "/map.png":
            picture = stream.map_bytes()
            if picture:
                return self._send(200, "image/png", picture)
            return self._send(404, "text/plain; charset=utf-8", b"Not found.")
        if path in PAGES:
            return self._send(200, "text/html; charset=utf-8", PAGES[path].encode("utf-8"),
                              {"Content-Security-Policy": PAGE_POLICY})
        # -- 1.204: Twitch alerts (streamalerts.py) --
        if path in ("/alerts", "/alerts.json"):
            kind, data = SA.respond(path, getattr(stream, "alerts", None), _wear)
            return self._send(200, kind, data, {"Content-Security-Policy": PAGE_POLICY})
        # -- end of Twitch alerts --
        if path == "/state.json":
            return self._send(200, "application/json; charset=utf-8", stream.state_bytes())
        if path == "/card.png":
            card = stream.card_bytes()
            if card:
                return self._send(200, "image/png", card)
        # 1.202: the hologram - its page, what the voice is saying, and the
        # films of a voice's face.
        if path == "/hologram":
            return self._send(200, "text/html; charset=utf-8", HOLOGRAM_PAGE.encode("utf-8"),
                              {"Content-Security-Policy": PAGE_POLICY})
        if path == "/hologram.json":
            # This PC's clock goes to a streaming PC: its own may be seconds out.
            clock = {"X-EDSMT-Now": str(int(time.time() * 1000))} if stream.two_pc else None
            return self._send(200, "application/json; charset=utf-8", stream.hologram_bytes(), clock)
        if path.startswith("/hologram/sign/"):
            sign = hologram_sign(urllib.parse.unquote(path[len("/hologram/sign/"):]))
            if sign:
                return self._send(200, "application/json; charset=utf-8", sign)
            return self._send(404, "text/plain; charset=utf-8", b"Not found.")
        if path.startswith("/hologram/"):
            film = stream.film_bytes(urllib.parse.unquote(path[len("/hologram/"):]))
            if film:
                return self._send(200, "image/avif", film)
        return self._send(404, "text/plain; charset=utf-8", b"Not found.")

    # HEAD is GET without the body; _send leaves it out.
    do_HEAD = do_GET

    def _refuse(self):
        return self._send(405, "text/plain; charset=utf-8", b"GET only.", {"Allow": "GET, HEAD"})

    do_POST = do_PUT = do_DELETE = do_PATCH = do_OPTIONS = _refuse


class _Listener(http.server.ThreadingHTTPServer):
    daemon_threads = True
    # On Windows the reuse flag lets a second program bind a port that is
    # already in use, silently; elsewhere it only lets a port be used again
    # straight after it was let go.
    allow_reuse_address = os.name != "nt"

    def server_bind(self):
        # The standard one looks this PC's name up, which can wait on the
        # network; the name is known.
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = HOST, self.server_address[1]

    def handle_error(self, request, client_address):
        # A browser that goes away mid-answer is not news, and a windowed
        # exe has nowhere to print it.
        return


class StreamServer:
    """The web server for OBS: on 127.0.0.1 and nowhere else, in a daemon
    thread, holding the latest state and card the app has handed it. The
    app publishes from its own thread; the server never reaches into it."""

    def __init__(self, host=HOST, port=DEFAULT_PORT):
        if host != HOST:
            raise ValueError("The OBS page is served on %s only, never on %r." % (HOST, host))
        self.host = host
        self.port = int(port or 0)
        self.lan = False
        # 1.204: OBS on a second PC (streampc.py).
        self.two_pc = False
        self.visits = SP.Visits()
        self._lock = threading.Lock()
        self._state = json.dumps(stream_state()).encode("utf-8")
        self._card = b""
        self._map = b""
        # 1.202: what the hologram page is told, and the films it may ask
        # for - {voice: {recording name: film's path}} and what reads one,
        # both handed over by the app.
        self._hologram = json.dumps(hologram_state(None, (), 0.0)).encode("utf-8")
        self.films = {}
        self.read_film = None
        # 1.204: the buttons' key ("" while they are switched off) and the
        # presses waiting for the app.
        self.deck_key = ""
        self._presses = []
        self._listener = None
        self._thread = None
        self._wanted = None
        self._failed_at = 0.0
        self.published_at = 0.0

    @property
    def running(self):
        return self._listener is not None

    def address(self):
        """(host, port) the server is listening on, or None."""
        listener = self._listener
        return tuple(listener.server_address[:2]) if listener is not None else None

    def url(self, path="/overlay"):
        return page_url(self.port, path)

    def start(self):
        """Listen. (True, "") when it is up, (False, why) when not. Never raises."""
        if self.running:
            return True, ""
        try:
            listener = _Listener((LAN_HOST if self.lan or self.two_pc else self.host, self.port), _Handler)
        except OSError as exc:
            if getattr(exc, "errno", None) in (98, 48, 10048) or getattr(exc, "winerror", None) == 10048:
                return False, ("port %d is in use by another program - pick another "
                               "in Settings > Streamer." % self.port)
            return False, "port %d could not be opened: %s" % (self.port, exc)
        listener.stream = self
        self._listener = listener
        self.port = int(listener.server_address[1])
        self._thread = threading.Thread(target=listener.serve_forever,
                                        kwargs={"poll_interval": 0.2},
                                        name="edsmt-stream", daemon=True)
        self._thread.start()
        return True, ""

    def stop(self):
        """Stop listening and let the port go. Safe to call at any time."""
        listener, self._listener = self._listener, None
        if listener is None:
            return
        try:
            listener.shutdown()
        finally:
            listener.server_close()
            self._thread = None

    def follow(self, on, port, now=None, lan=False, two_pc=False):
        """Make the server match the settings: started, stopped or moved to
        another port. Returns a sentence when something changed (or could
        not), "" when nothing did. A port that will not open is said once,
        then tried again quietly every RETRY_S - never on every tick.
        `lan` is the second screen (1.204): on, the server listens on the
        home network too; off, on this PC only. `two_pc` opens the OBS pages
        to it as well, for OBS on a streaming PC."""
        now = time.time() if now is None else now
        lan, two_pc = bool(lan), bool(two_pc)
        wanted = (bool(on), port, lan, two_pc)
        if wanted == self._wanted:
            if not (on and port is not None and not self.running and self._failed_at
                    and now - self._failed_at >= RETRY_S):
                return ""
            self.port = int(port)
            self.lan, self.two_pc = lan, two_pc
            ok, _why = self.start()
            if not ok:
                self._failed_at = now
                return ""
            self._failed_at = 0.0
            return self._on_words()
        was_open = (self.lan, self.two_pc)
        self._wanted = wanted
        self._failed_at = 0.0
        if not on:
            self.lan = self.two_pc = False
            if not self.running:
                return ""
            self.stop()
            return "OBS browser source off."
        if port is None:
            self.stop()
            return "The OBS browser source needs a port from %d to %d." % (PORT_MIN, PORT_MAX)
        if self.running and self.port == port and was_open == (lan, two_pc):
            return ""
        self.stop()
        self.port = int(port)
        self.lan, self.two_pc = lan, two_pc
        ok, why = self.start()
        if not ok:
            self._failed_at = now
            return "OBS browser source could not start: %s" % why
        return self._on_words()

    def _on_words(self):
        if self.two_pc:
            found = SP.addresses()
            return ("OBS pages on for your streaming PC: open %s there."
                    % page_url(self.port, SP.SETUP_PATH, found[0]) if found else
                    "OBS pages on, but this PC's home network address is not known.")
        if self.lan:
            where = lan_address()
            return ("OBS browser source on: %s. The second screen is on for the home "
                    "network: %s" % (self.url(), second_screen_url(where, self.port) if where
                                     else "this PC's home network address is not known"))
        return "OBS browser source on: %s (this PC only)" % self.url()

    def press(self, action):
        """A button was pressed: kept for the app, up to DK.QUEUE_MAX."""
        with self._lock:
            if len(self._presses) < DK.QUEUE_MAX:
                self._presses.append(str(action))

    def take_presses(self):
        """The presses since last asked, oldest first, and none left behind."""
        with self._lock:
            out, self._presses = self._presses, []
        return out

    def publish(self, state, now=None):
        """Hand the server the state to show."""
        data = json.dumps(state).encode("utf-8")
        with self._lock:
            self._state = data
        self.published_at = time.time() if now is None else now

    def publish_card(self, data):
        """Hand the server the latest session card, as PNG bytes."""
        with self._lock:
            self._card = bytes(data or b"")

    def publish_hologram(self, state):
        """Hand the server what the hologram page shows. True when it is
        not what the page was already being told."""
        data = json.dumps(state, sort_keys=True).encode("utf-8")
        with self._lock:
            if data == self._hologram:
                return False
            self._hologram = data
        return True

    def hologram_bytes(self):
        with self._lock:
            return self._hologram

    def film_bytes(self, name):
        """The film for "<voice>/<recording's path>.avif", or b"" - only a
        film the app has handed over, found by the recording's name: no path
        is ever made from the address."""
        voice, _slash, rest = str(name or "").partition("/")
        if not rest.lower().endswith(HOLOGRAM_FILM):
            return b""
        films = self.films if isinstance(self.films, dict) else {}
        path = (films.get(voice) or {}).get(rest[:-len(HOLOGRAM_FILM)].lower() + ".wav")
        reader = self.read_film
        if not path or not callable(reader):
            return b""
        try:
            return bytes(reader(path) or b"")
        except Exception:
            return b""          # a film that cannot be read is the sign on the page

    # >>> 1.204 screen hologram
    def sheet_for(self, name):
        """(png, frames, columns, width, height) for "<voice>/<recording's
        path>.png" - the film's frames laid out for a phone - or None. Only a
        film the app has handed over; made once and kept."""
        voice, _slash, rest = str(name or "").partition("/")
        if not rest.lower().endswith(SHEET):
            return None
        films = self.films if isinstance(self.films, dict) else {}
        path = (films.get(voice) or {}).get(rest[:-len(SHEET)].lower() + ".wav")
        made = self._sheet(path)
        if made:
            self._warm_sheets(voice)
        return made

    def _sheet(self, path):
        reader = self.read_film
        if not path or not callable(reader):
            return None
        kept = self.__dict__.setdefault("_sheets", {})
        with _SHEET_MAKING:
            if path in kept:
                return kept[path]
            try:
                made = film_sheet(reader(path))
            except Exception:
                made = None
            if made:
                kept[path] = made
                while len(kept) > SHEETS_KEPT:
                    del kept[next(iter(kept))]
            return made

    def _warm_sheets(self, voice):
        """Once a phone has asked for one of a voice's films, the rest are
        laid out too, one at a time on a thread of their own, so a line is
        not half said before its face is ready."""
        if self.__dict__.get("_warming"):
            return
        self._warming = True

        def work():
            try:
                films = self.films if isinstance(self.films, dict) else {}
                for path in list((films.get(voice) or {}).values())[:SHEETS_KEPT]:
                    if not self.running:
                        return
                    self._sheet(path)
                    time.sleep(0.2)
            finally:
                self._warming = False

        threading.Thread(target=work, name="hologram-sheets", daemon=True).start()
    # <<< 1.204 screen hologram

    def state_bytes(self):
        with self._lock:
            return self._state

    def publish_map(self, data):
        """Hand the server the latest map picture, as PNG bytes - none to
        take it away. Only the second screen asks for it."""
        with self._lock:
            self._map = bytes(data or b"")

    def map_bytes(self):
        with self._lock:
            return self._map

    def card_bytes(self):
        with self._lock:
            return self._card

    def due(self, now=None):
        """True when the state is worth building again."""
        now = time.time() if now is None else now
        return now - self.published_at >= STATE_EVERY_S
