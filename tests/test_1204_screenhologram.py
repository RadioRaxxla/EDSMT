"""1.204: the hologram on the second screen - a phone or tablet on the home
network shows the voice's face while it speaks.

Asked for: the hologram on a phone, from the films there already are, for
supporters. The second screen's page runs the hologram page's own script. A
phone cannot open a film by itself over a home network, so this PC lays the
film's frames out as one picture and the page cuts the frame it needs from
it; and a phone's clock is not this PC's, so this PC's time goes with every
answer. The addresses are the second screen's own: nothing the OBS pages use
is opened to another device, and nothing is told at all unless the app has
handed films over, which it does for a supporter only.

Every voice line and film here is made up.

    python tests/test_1204_screenhologram.py
"""
import io
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-screenhologram-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

import streamout as SO     # noqa: E402

try:
    from PIL import Image
except ImportError:
    Image = None

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


def get(port, path, host="127.0.0.1", method="GET"):
    req = urllib.request.Request("http://127.0.0.1:%d%s" % (port, path), method=method, headers={"Host": host})
    try:
        with urllib.request.urlopen(req, timeout=10) as answer:
            return answer.status, dict(answer.headers), answer.read()
    except urllib.error.HTTPError as exc:
        return exc.code, dict(exc.headers), exc.read()


def free_port():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


COLOURS = [(200, 30, 30), (30, 200, 30), (30, 30, 200), (240, 240, 240), (10, 120, 220)]


def reel(colours=COLOURS, size=(40, 54)):
    """A made-up film: one flat colour a frame, clear down its left edge."""
    frames = []
    for colour in colours:
        frame = Image.new("RGBA", size, tuple(colour) + (255,))
        frame.paste((0, 0, 0, 0), (0, 0, 5, size[1]))
        frames.append(frame)
    out = io.BytesIO()
    frames[0].save(out, "PNG", save_all=True, append_images=frames[1:], duration=40)
    return out.getvalue()


class Stand:
    """A server as the answer sees it, with no listener."""

    def __init__(self, films=None, lan=False, store=None):
        self.films = films if films is not None else {}
        self.lan = lan
        self.read_film = (store or {}).get
        self.running = True
        self.said = json.dumps({"busy": True, "voice": "celestia", "n": 4}).encode("utf-8")

    def hologram_bytes(self):
        return self.said

    sheet_for = SO.StreamServer.sheet_for
    _sheet = SO.StreamServer._sheet
    _warm_sheets = SO.StreamServer._warm_sheets


PHONE, STRANGER = "192.168.1.20", "8.8.8.8"
JSON = SO.SCREEN_HOLOGRAM + ".json"
FILMS = {"celestia": {"arrived.wav": "/p/arrived.avif", "chatty/online-2.wav": "/p/online-2.avif"}}

print("== the addresses are the second screen's own ==")
check("three kinds of address, all under one name", SO.screen_hologram_path(JSON)
      and SO.screen_hologram_path(SO.SCREEN_HOLOGRAM + "/sheet/celestia/arrived.png")
      and SO.screen_hologram_path(SO.SCREEN_HOLOGRAM + "/sign/target/celestia.json"))
check("no OBS address is one of them", not any(SO.screen_hologram_path(p) for p in (
    "/hologram", "/hologram.json", "/hologram/celestia/arrived.avif", "/screen", "/state.json", "/card.png", "", None)))
check("another device is still shown only the three addresses of before", set(SO.LAN_PATHS) == {"/screen", "/state.json", "/map.png"}
      and not SO.lan_path_ok("/hologram.json") and not SO.lan_path_ok("/hologram/celestia/arrived.avif"))
check("any other address is left to the rest of the server", SO.screen_hologram_answer(Stand(), "/state.json", True, "127.0.0.1") is None)
check("the address for a phone stood up as the hologram alone",
      SO.second_screen_hologram_url("192.168.1.5", 8765) == "http://192.168.1.5:8765/screen?hologram=full")

print("== who is answered ==")
on, off = Stand(FILMS, lan=True), Stand(FILMS, lan=False)
check("a phone on the home network, with the second screen on", SO.screen_hologram_answer(on, JSON, False, PHONE)[0] == 200)
check("not with the second screen off", SO.screen_hologram_answer(off, JSON, False, PHONE)[0] == 403)
check("never an address on the open internet", SO.screen_hologram_answer(on, JSON, False, STRANGER)[0] == 403
      and SO.screen_hologram_answer(on, SO.SCREEN_HOLOGRAM + "/sheet/celestia/arrived.png", False, STRANGER)[0] == 403)
check("this PC, either way", SO.screen_hologram_answer(off, JSON, True, "127.0.0.1")[0] == 200)

print("== a supporter's, and nobody else's ==")
bare = Stand({}, lan=True, store={"/p/arrived.avif": b"x"})
status, kind, data, extra = SO.screen_hologram_answer(bare, JSON, False, PHONE)
check("with no films handed over, the phone is told no voice speaks - whatever the PC is saying",
      status == 200 and json.loads(data) == {"busy": False}, data)
check("and has no film to ask for", SO.screen_hologram_answer(bare, SO.SCREEN_HOLOGRAM + "/sheet/celestia/arrived.png", False, PHONE)[0] == 404)
check("nor a sign", SO.screen_hologram_answer(bare, SO.SCREEN_HOLOGRAM + "/sign/target/celestia.json", False, PHONE)[0] == 404)
check("nor may this PC's own second screen", SO.screen_hologram_answer(bare, SO.SCREEN_HOLOGRAM + "/sheet/celestia/arrived.png", True, "127.0.0.1")[0] == 404)
status, kind, data, extra = SO.screen_hologram_answer(on, JSON, False, PHONE)
check("with films, the phone is told what the hologram page is told", data == on.said and kind.startswith("application/json"))
before = int(time.time() * 1000)
there = int(SO.screen_hologram_answer(on, JSON, False, PHONE)[3]["X-EDSMT-Now"])
check("and this PC's time goes with it, for a phone whose clock is out", before - 5 <= there <= int(time.time() * 1000) + 5, there)
status, kind, data = SO.screen_hologram_answer(on, SO.SCREEN_HOLOGRAM + "/sign/target/celestia.json", False, PHONE)[:3]
check("a supporter's phone is given a voice's sign", status == 200 and json.loads(data)["frames"], status)
check("a made-up sign is not found", SO.screen_hologram_answer(on, SO.SCREEN_HOLOGRAM + "/sign/../x.json", False, PHONE)[0] == 404)

print("== a film laid out for a phone ==")
check("Pillow is here to make pictures for the checks", Image is not None)
if Image:
    made = SO.film_sheet(reel(), cell_h=54, cols=3)
    check("a film's frames go side by side in one PNG", made is not None and made[0].startswith(b"\x89PNG") and made[1:] == (5, 3, 40, 54), made and made[1:])
    sheet = Image.open(io.BytesIO(made[0])).convert("RGBA")
    check("row after row", sheet.size == (120, 108), sheet.size)
    seen = [sheet.getpixel(((i % 3) * 40 + 20, (i // 3) * 54 + 20))[:3] for i in range(5)]
    check("each frame where the page will look for it, in its own colours", seen == COLOURS, seen)
    check("what was clear in the film is clear in the sheet", sheet.getpixel((2, 20))[3] == 0 and sheet.getpixel((42, 60))[3] == 0)
    check("the place of a frame the film does not have is clear", sheet.getpixel((100, 80))[3] == 0)
    small = SO.film_sheet(reel(size=(80, 120)), cell_h=60)
    check("a tall film is made smaller, its shape kept", small[3:] == (40, 60) and small[2] == 5, small[1:])
    check("a short film is not made bigger", SO.film_sheet(reel())[3:] == (40, 54))
    check("what is not a film gives nothing, and nothing is raised",
          SO.film_sheet(b"not a film at all") is None and SO.film_sheet(b"") is None and SO.film_sheet(None) is None)
    old, SO.SHEET_FRAMES_MOST = SO.SHEET_FRAMES_MOST, 4
    check("nor a film too long to lay out", SO.film_sheet(reel()) is None)
    SO.SHEET_FRAMES_MOST = old

    print("== the server hands a sheet over ==")
    asked = []
    store = {"/p/arrived.avif": reel(), "/p/online-2.avif": reel(COLOURS[:2])}

    def read(path):
        asked.append(path)
        return store.get(path)

    server = SO.StreamServer(port=0)
    port = free_port()
    server.follow(True, port)
    try:
        status, headers, data = get(port, SO.SCREEN_HOLOGRAM + "/sheet/celestia/arrived.png")
        check("no film handed over: not found", status == 404, status)
        check("and the phone's page is told no voice speaks", json.loads(get(port, JSON)[2]) == {"busy": False})
        server.films, server.read_film = FILMS, read
        status, headers, data = get(port, SO.SCREEN_HOLOGRAM + "/sheet/celestia/arrived.png")
        check("a film the app has handed over comes as a sheet", status == 200 and headers.get("Content-Type") == "image/png"
              and data.startswith(b"\x89PNG"), (status, headers.get("Content-Type")))
        check("with how it is laid out: frames, columns, width, height", headers.get("X-EDSMT-Film") == "5,5,40,54", headers.get("X-EDSMT-Film"))
        check("a film in a folder of the pack too", get(port, SO.SCREEN_HOLOGRAM + "/sheet/celestia/chatty/Online-2.png")[1].get("X-EDSMT-Film") == "2,2,40,54")
        until = time.time() + 5
        while time.time() < until and server.__dict__.get("_warming"):
            time.sleep(0.02)
        count = len(asked)
        get(port, SO.SCREEN_HOLOGRAM + "/sheet/celestia/arrived.png")
        check("a sheet is made once and kept", len(asked) == count and asked.count("/p/arrived.avif") == 1, asked)
        check("a film that is not the app's is not found: no path is made from the address", all(
            get(port, SO.SCREEN_HOLOGRAM + "/sheet/" + name)[0] == 404 for name in (
                "celestia/nothing.png", "celestia/..%2F..%2Fedsmt.png", "nobody/arrived.png", "celestia/arrived.avif", "celestia/arrived")))
        status, headers, data = get(port, JSON)
        check("what the voice is saying, with this PC's time", status == 200 and int(headers.get("X-EDSMT-Now", 0)) > 0)
        check("nothing can be sent to these addresses", get(port, JSON, method="POST")[0] == 405)
        check("a made-up name for this PC is refused", get(port, JSON, host="evil.example")[0] == 403)
        check("the OBS hologram page and its films are as they were", get(port, "/hologram")[0] == 200
              and get(port, "/hologram.json")[0] == 200 and "X-EDSMT-Now" not in get(port, "/hologram.json")[1])
    finally:
        server.stop()

print("== the page ==")
page = SO.PAGES["/screen"]
script = SO.hologram_script()
check("the hologram page's script is found", script.startswith("(function () {") and script.rstrip().endswith("}());"), script[:30])
check("the second screen runs that very script, whole", script.rstrip(";") in page)
check("in a box of its own, with the two pictures the script draws on",
      page.count('id="holo"') == 1 and page.count('id="face"') == 1 and page.count('id="ring"') == 1)
check("around it stand the three things it asks for by name", all(word in page for word in (
    "function ImageDecoder(", "function fetch(", "var Date = {")))
check("it asks the second screen's addresses only", '"screen-hologram.json"' in page and '"screen-hologram/sheet/"' in page
      and '"screen-" + at' in page)
check("it keeps this PC's time", "X-EDSMT-Now" in page and "skew" in page)
check("the box takes no touch and sits over the figures", re.search(r"#holo \{[^}]*pointer-events: none", page) is not None)
check("the hologram alone, for a phone stood up", "hologram=full" in page and "holo-full" in page)
check("the page is still read-only", not re.search(
    r"<form|<button|<input|<textarea|<select|method\s*:\s*[\"']?(POST|PUT|DELETE)|XMLHttpRequest|WebSocket", page, re.I))
check("it still writes nothing as markup", "innerHTML" not in page)
check("its background is still solid", not re.search(r"background\s*:\s*transparent", page))
added = page.split('<div id="holo">', 1)[1] + SO._SCREEN_HOLOGRAM_STYLE
check("what was added asks for nothing outside this server",
      not re.search(r"https?:|//[a-z0-9]|@import|url\(|<link|<iframe|@font-face", added, re.I))
check("a page with no place for it is left as it was", SO.screen_with_hologram("<p>plain</p>") == "<p>plain</p>")
check("and it is never put on twice", SO.screen_with_hologram(page) == page)
held, SO.HOLOGRAM_PAGE = SO.HOLOGRAM_PAGE, SO.HOLOGRAM_PAGE.replace("Date.now()", "performance.now()")
check("should the script stop asking by those names, the second screen goes without rather than wrong",
      SO.screen_hologram_script() == "" and SO.screen_with_hologram("<style></style><body></body>") == "<style></style><body></body>")
SO.HOLOGRAM_PAGE = held
check("the OBS pages are untouched", 'id="holo"' not in SO.HOLOGRAM_PAGE and 'id="holo"' not in SO.PAGES["/overlay"])

print("== zoom, place and background, on the hologram-only page ==")
touch = SO._SCREEN_HOLOGRAM_TOUCH
check("the page has a background and a line of help", page.count('id="holoback"') == 1 and page.count('id="holohint"') == 1
      and touch in page)
check("both are away on the ordinary second screen", "#holoback, #holohint { display: none; }" in page
      and 'className.indexOf("holo-full") < 0) { return; }' in touch)
check("five backgrounds, the projector with stars first",
      'NAMES = ["Projector and stars", "Projector", "Stars", "Grid", "Plain"]' in touch)
check("it asks this PC for nothing and tells it nothing", not re.search(r"fetch|https?:|url\(|new Image|\.src", touch))
node = shutil.which("node")
if node:
    # The script on a stand-in phone 400 by 800: fingers in, place and memory out.
    stand = """
var held = %s, on = {}, time = 0, timers = [], made = {};
function thing() { return { style: {}, textContent: "", getContext: function () { return new Proxy({}, {
  get: function (t, k) { return k in t ? t[k] : function () { return { addColorStop: function () {} }; }; },
  set: function (t, k, v) { t[k] = v; return true; } }); } }; }
var document = { body: { className: "holo-full" }, documentElement: {},
  getElementById: function (n) { return made[n] = made[n] || thing(); },
  addEventListener: function (n, f) { on[n] = f; } };
var window = { innerWidth: 400, innerHeight: 800, devicePixelRatio: 2, performance: { now: function () { return time; } },
  localStorage: { getItem: function () { return held; }, setItem: function (k, v) { held = v; } },
  setTimeout: function (f, ms) { timers.push([time + ms, f]); return timers.length; },
  clearTimeout: function (n) { if (timers[n - 1]) { timers[n - 1][1] = null; } },
  setInterval: function () {}, addEventListener: function () {},
  getComputedStyle: function () { return { getPropertyValue: function () { return "#ff9d00"; } }; } };
function wait(ms) { time += ms; timers.forEach(function (t) { if (t[1] && t[0] <= time) { var f = t[1]; t[1] = null; f(); } }); }
function put(kind, id, x, y) { on["pointer" + kind]({ type: "pointer" + kind, pointerId: id, clientX: x, clientY: y }); }
function tap() { put("down", 1, 200, 400); put("move", 1, 203, 402); put("up", 1, 203, 402); }
function now() { return JSON.parse(held); }
""" + touch + """
var out = {};
%s
console.log(JSON.stringify(out));
"""

    def phone(kept, steps):
        done = subprocess.run([node, "-e", stand.replace("%s", json.dumps(kept), 1).replace("%s", steps, 1)],
                              capture_output=True, text=True, encoding="utf-8", timeout=60)
        if done.returncode:
            return {"error": done.stderr[-400:]}
        return json.loads(done.stdout)

    got = phone(None, "tap(); wait(400); out.a = now().back; tap(); wait(400); tap(); wait(400); out.b = now().back;"
                      "tap(); wait(400); tap(); wait(400); out.c = now().back; out.zoom = now().zoom; out.x = now().x;")
    check("a tap picks the next background and comes round to the first; a shaky finger is still a tap",
          (got.get("a"), got.get("b"), got.get("c"), got.get("zoom"), got.get("x")) == ("Projector", "Grid", "Projector and stars", 1, 0), got)
    got = phone(None, "put('down',1,200,400); put('move',1,240,320); put('up',1,240,320); wait(400); out = now();")
    check("a drag moves it and changes no background", abs(got.get("x", 0) - 0.1) < 1e-6
          and abs(got.get("y", 0) + 0.1) < 1e-6 and got.get("back") == "Projector and stars", got)
    got = phone(None, "put('down',1,150,400); put('down',2,250,400); put('move',1,100,400); put('move',2,300,400);"
                      "put('up',1,100,400); put('up',2,300,400); wait(400); out = now();")
    check("two fingers apart make it bigger where it stands", abs(got.get("zoom", 0) - 2) < 1e-6
          and abs(got.get("x", 9)) < 1e-6 and got.get("back") == "Projector and stars", got)
    got = phone(json.dumps({"zoom": 2.5, "x": 0.2, "y": 0.1, "back": "Stars"}),
                "out.at = made.holo.style.transform; tap(); wait(100); tap(); wait(400); out.after = now();")
    check("the phone keeps it from last time", got.get("at") == "translate(80.0px, 80.0px) scale(2.500)", got)
    check("two taps put it back and leave the background", got.get("after") == {"zoom": 1, "x": 0, "y": 0, "back": "Stars"}, got)
    got = phone(None, "put('down',1,200,400); for (var i = 0; i < 9; i += 1) { put('move',1,200 + 390 * (i + 1),400); }"
                      "put('up',1,0,0); out = now();")
    check("it cannot be dragged right off the screen", got.get("x") == 0.5, got)
    for bad in ("nonsense", "[]", '{"zoom": "x", "x": null, "back": "Beach"}', '{"zoom": 99, "x": -44}'):
        got = phone(bad, "out.at = made.holo.style.transform;")
        check("something odd kept is put right: %s" % bad, "at" in got and "NaN" not in got["at"]
              and float(re.search(r"scale\(([\d.]+)", got["at"]).group(1)) <= 3, got)
else:
    print("  SKIP  no node here: the touches were not run")

print("== a phone whose clock is wrong ==")
# The PC's time is known only once the first answer is back. Opened while the
# voice speaks, a phone running ahead then sees its clock step back; without
# the floor the face stayed away for as long as the phone was ahead.
check("a clock stepping back holds the fade, never undoes it",
      "Math.max(0, Math.min(1000, now - last))" in SO.SCREEN_PAGE)

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
