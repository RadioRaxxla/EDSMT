"""The Rhino session on a stream (1.10040, #149 and #307).

A small web server on this PC for an OBS Browser Source. It answers on
127.0.0.1 only - the PC it runs on, never the network - and only while the
commander has it switched on in Settings > Overlay > Streaming.

    /overlay      a page made to sit over a capture of the game
    /viewer       a small card for a corner of the stream or a panel picture
    /cards        the Earnings cards the commander switched on, in one row
                  that wraps - its own Browser Source, placed where he likes
    /state.json   what both of them show
    /card.png     the latest session card (sessioncard.py)

What the pages show is built by stream_state from plain values, so it is
checked without the app: whose session and where, tonnes by commodity,
credits an hour, merits, rigs down, the nearest deposit, the last find and
the clock. The CMDR name is the only thing about the commander in it, and
no position on a body - no latitude, no longitude - is ever put in a page or
the JSON. Streamer mode is the app's own rule, handed in as `hide`: the
names it would hide on screen are hidden here the same way.

Pure logic and the standard library: no Tk.
"""
import base64
import http.server
import json
import os
import re
import socketserver
import threading
import time
import urllib.parse

import hologram as HG
import mapimage as MI
import planview as PV
import survey as SV

HOST = "127.0.0.1"
DEFAULT_PORT = 8765
PORT_MIN, PORT_MAX = 1024, 65535
# The pages ask for the state once a second; the app need not build it
# more often than that.
STATE_EVERY_S = 1.0
# A port another program holds is tried again this often, quietly.
RETRY_S = 30.0
MINING_SHOWN = 3

# The theme colours the pages wear, by palette name. The cockpit's own
# where the app gives none.
COLOURS = {"orange": "#ff7a18", "amber": "#ffb545", "text": "#e9dccd",
           "dim": "#9c6a3c", "void": "#0b0705", "green": "#35d07f",
           "red": "#d1483a", "cyan": "#37c6d4"}
_HEX = re.compile(r"#[0-9a-fA-F]{6}")


# The shape of /state.json, for the tools that read it (docs/LOCAL-DATA.md).
SCHEMA = 1

# The cards page (1.202). Which cards it shows is the commander's choice,
# one switch each in Settings > Overlay > Streaming; these are on to start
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


def page_url(port, path="/overlay"):
    """The address to paste into OBS."""
    return "http://%s:%d%s" % (HOST, int(port), path)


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
                 version="", rig_types=None, in_rhino=False, cards=None, cards_label=""):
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

_HEAD = """<!doctype html>
<html lang="en-GB">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>%s</title>
<style>
:root { --orange: #ff7a18; --amber: #ffb545; --text: #e9dccd; --dim: #9c6a3c;
        --void: #0b0705; --green: #35d07f; --red: #d1483a; --cyan: #37c6d4;
        --panel: rgba(11, 7, 5, 0.62); }
html, body { margin: 0; padding: 0; background: transparent; overflow: hidden; }
body { font-family: Consolas, "Cascadia Mono", "DejaVu Sans Mono", monospace;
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
       padding: 14px 22px 16px; background: var(--panel);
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
       background: var(--panel); border-top: 5px solid var(--orange); border-radius: 4px;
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
        background: var(--panel); border-top: 4px solid var(--orange); border-radius: 4px; }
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
  var alpha = 0, last = 0, upSince = 0, quietSince = 0, rising = false, colour = "#ff7a18";
  var shown = "", painted = "", decoding = false;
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
    fetch("hologram.json", { cache: "no-store" })
      .then(function (answer) { if (!answer.ok) { throw new Error(answer.status); } return answer.json(); })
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
    var now = Date.now(), step = last ? Math.min(1000, now - last) : 16;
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
        if (state.start !== null && state.start !== undefined && now >= state.start) {
          t = now - state.start;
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
"""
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


OVERLAY_PAGE = _HEAD % ("EDSMT - Rhino session", _OVERLAY_STYLE, _OVERLAY_PAINT)
VIEWER_PAGE = _HEAD % ("EDSMT - viewer card", _VIEWER_STYLE, _VIEWER_PAINT)
CARDS_PAGE = _HEAD % ("EDSMT - cards", _CARDS_STYLE, _CARDS_PAINT)

# The browser is told the same thing the pages promise: their own address
# and nothing else.
PAGE_POLICY = ("default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; "
               "connect-src 'self'; img-src 'self'; base-uri 'none'; form-action 'none'")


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
        return host in ("127.0.0.1", "localhost", "127.0.0.1:%d" % port,
                        "localhost:%d" % port)

    def do_GET(self):
        stream = self.server.stream
        if not self._host_ok():
            return self._send(403, "text/plain; charset=utf-8", b"Not from here.")
        path = urllib.parse.urlsplit(self.path).path
        if path in ("/", "/overlay", "/viewer", "/cards"):
            page = {"/viewer": VIEWER_PAGE, "/cards": CARDS_PAGE}.get(path, OVERLAY_PAGE)
            return self._send(200, "text/html; charset=utf-8", page.encode("utf-8"),
                              {"Content-Security-Policy": PAGE_POLICY})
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
            return self._send(200, "application/json; charset=utf-8", stream.hologram_bytes())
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
        self._lock = threading.Lock()
        self._state = json.dumps(stream_state()).encode("utf-8")
        self._card = b""
        # 1.202: what the hologram page is told, and the films it may ask
        # for - {voice: {recording name: film's path}} and what reads one,
        # both handed over by the app.
        self._hologram = json.dumps(hologram_state(None, (), 0.0)).encode("utf-8")
        self.films = {}
        self.read_film = None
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
            listener = _Listener((self.host, self.port), _Handler)
        except OSError as exc:
            if getattr(exc, "errno", None) in (98, 48, 10048) or getattr(exc, "winerror", None) == 10048:
                return False, ("port %d is in use by another program - pick another "
                               "in Settings > Overlay." % self.port)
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

    def follow(self, on, port, now=None):
        """Make the server match the settings: started, stopped or moved to
        another port. Returns a sentence when something changed (or could
        not), "" when nothing did. A port that will not open is said once,
        then tried again quietly every RETRY_S - never on every tick."""
        now = time.time() if now is None else now
        wanted = (bool(on), port)
        if wanted == self._wanted:
            if not (on and port is not None and not self.running and self._failed_at
                    and now - self._failed_at >= RETRY_S):
                return ""
            self.port = int(port)
            ok, _why = self.start()
            if not ok:
                self._failed_at = now
                return ""
            self._failed_at = 0.0
            return "OBS browser source on: %s" % self.url()
        self._wanted = wanted
        self._failed_at = 0.0
        if not on:
            if not self.running:
                return ""
            self.stop()
            return "OBS browser source off."
        if port is None:
            self.stop()
            return "The OBS browser source needs a port from %d to %d." % (PORT_MIN, PORT_MAX)
        if self.running and self.port == port:
            return ""
        self.stop()
        self.port = int(port)
        ok, why = self.start()
        if not ok:
            self._failed_at = now
            return "OBS browser source could not start: %s" % why
        return "OBS browser source on: %s" % self.url()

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

    def state_bytes(self):
        with self._lock:
            return self._state

    def card_bytes(self):
        with self._lock:
            return self._card

    def due(self, now=None):
        """True when the state is worth building again."""
        now = time.time() if now is None else now
        return now - self.published_at >= STATE_EVERY_S
