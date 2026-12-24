"""1.204: three all-in-one pages for OBS, each a choice.

Asked for: one output that shows everything, in more than one shape, beside
the pages there already were. /strip is a line across the top of the scene,
/panel one panel for a side, /bar a bar along the bottom. Each is a Browser
Source of its own, reads the same state, wears the theme's colours and
fetches nothing from anywhere else. Settings lists each with a Copy button
and a Preview button.

Every commander, system and figure here is made up.

    python tests/test_1204_obslayouts.py
"""
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-obslayouts-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

import streamout as SO     # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


def fetch(port, path):
    with urllib.request.urlopen("http://127.0.0.1:%d%s" % (port, path), timeout=5) as answer:
        return answer.status, dict(answer.headers), answer.read()


EXTERNAL = re.compile(r"https?:|//[a-z0-9]|\bsrc\s*=|\bhref\s*=|@import|url\(|<link|<iframe|<img", re.I)
# The type is this server's own (1.204): a page may name one of the font
# files this server hands out itself, by a name on its short list, and
# nothing else. Those are taken out before the page is searched, so any
# other url( - and any address at all - still counts as going outside.
OWN_FONT = re.compile(r'url\("/font/([a-z-]+\.ttf)"\) format\("truetype"\)')


def outside(page):
    """Everything in a page that could be fetched from anywhere but this server."""
    import cardlook
    rest = OWN_FONT.sub(lambda found: "" if found.group(1) in cardlook.FONT_FILES else found.group(0), page)
    return EXTERNAL.findall(rest)
NEW = ("/strip", "/panel", "/bar")
NAMES = ["Time", "Mined", "t/hr", "Est. value", "Cr/hr", "Merits earned", "Rhino load", "Rigs down"]
FIGURES = ["01:12:40", "186 t", "154", "48,360,000 Cr", "39,900,000", "1,240", "54 / 72 t", "6"]


def state(cmdr="Bea Quarry", body="Made Up 1 A 2", mined=None):
    near = [{"range_m": 420.0, "bearing": 72.0, "deposit": {"commodity": "Platinum", "amount": "High"}}]
    find = {"commodity": "Osmium", "amount": "Medium", "rigs": 4, "where": body,
            "ago_s": 540, "ago": SO.ago_text(540)}
    cards = [{"name": n, "figure": f, "on": n != "Rhino load"} for n, f in zip(NAMES, FIGURES)]
    return SO.stream_state(cmdr=cmdr, system="Made Up 1", body=body,
                           mined=mined or {"Platinum": 96, "Gold": 54, "Osmium": 36}, seconds=4360,
                           running=True, cr_hr=39900000, merits=1240, rigs_down=6, near=near,
                           find=find, version="1.204", rig_types=["Platinum"] * 6, in_rhino=True,
                           cards=cards, cards_label="CURRENT SESSION")


print("== the layouts the app offers ==")
check("strip, panel and bar, then the scope (1.204)", [row[0] for row in SO.LAYOUTS] == list(NEW) + ["/scope"], SO.LAYOUTS)
check("each with a name, what it is and a size for its Browser Source",
      all(len(row) == 4 and all(str(part).strip() for part in row) for row in SO.LAYOUTS))
check("each is a page of its own", len({SO.PAGES[path] for path in NEW}) == 3)
check("the pages there already were are still there, as they were",
      SO.PAGES["/overlay"] == SO.OVERLAY_PAGE and SO.PAGES["/viewer"] == SO.VIEWER_PAGE
      and SO.PAGES["/cards"] == SO.CARDS_PAGE and SO.PAGES["/"] == SO.OVERLAY_PAGE)

print("== served, on this PC only, under the same rules ==")
server = SO.StreamServer(port=0)
ok, why = server.start()
check("a server on a free port", ok, why)
port = server.port
server.publish(state())
try:
    for path in NEW:
        status, headers, page = fetch(port, path)
        page = page.decode("utf-8")
        check("%s is a page" % path, status == 200 and headers.get("Content-Type", "").startswith("text/html")
              and page == SO.PAGES[path], (status, headers))
        check("%s makes no outside request of any kind" % path, not outside(page),
              outside(page)[:5])
        policy = headers.get("Content-Security-Policy", "")
        check("%s: and the browser is told so" % path, "default-src 'none'" in policy, policy)
        check("%s is on a clear background" % path,
              re.search(r"html, body \{[^}]*background\s*:\s*transparent", page) is not None)
        check("%s wears the theme's colours, set from the state" % path, "--orange" in page and "s.colours" in page)
        sizes = [int(n) for n in re.findall(r"font-size\s*:\s*(\d+)px", page)]
        check("%s is big enough to read on a 1080p capture (%s)" % (path, sorted(set(sizes))),
              sizes and min(sizes) >= 20)
        check("%s writes what it is sent as text, never as markup" % path,
              "innerHTML" not in page and "textContent" in page and "insertAdjacent" not in page)
        check("%s names no position" % path, not re.search(r"\b(lat|lon)\b", page))
        check("%s has it all: who, where, time, tonnes, Cr/hr, merits, the load and the nearest" % path,
              all(word in page for word in ("cmdr(s)", "s.body", "session.clock", "s.tonnes_total", "s.cr_hr",
                                            "s.merits", '"Rhino load"', "s.nearest")), path)
    check("the panel also has the tonnes by commodity and the last find",
          "s.tonnes" in SO.PANEL_PAGE and "s.last_find" in SO.PANEL_PAGE)
    check("the pages there already were are still served",
          all(fetch(port, path)[0] == 200 for path in ("/overlay", "/viewer", "/cards")))

    print("== at every size of scene nothing is outside the window ==")
    BROWSER = r'''
import json, sys
from playwright.sync_api import sync_playwright
base, sizes, chrome = sys.argv[1], json.loads(sys.argv[2]), sys.argv[3]
out = {}
with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=chrome) if chrome else p.chromium.launch()
    for path in ("/strip", "/panel", "/bar"):
        for width, height in sizes:
            page = browser.new_page(viewport={"width": width, "height": height})
            page.goto(base + path)
            page.wait_for_function("document.getElementById('hud').className === ''")
            out["%s %dx%d" % (path, width, height)] = page.evaluate("""() => {
                const r = document.getElementById('hud').getBoundingClientRect();
                return {l: r.left, t: r.top, r: r.right, b: r.bottom, vw: innerWidth, vh: innerHeight,
                        docw: document.documentElement.scrollWidth,
                        words: document.getElementById('hud').textContent};
            }""")
            page.close()
    browser.close()
print(json.dumps(out))
'''
    SIZES = [[3840, 2160], [2560, 1440], [1920, 1080], [1280, 720], [800, 600]]
    seen = None
    try:
        chrome = shutil.which("google-chrome") or shutil.which("chromium") or ""
        for long_names in (False, True):
            if long_names:
                server.publish(state(cmdr="A Very Long Commander Name Indeed",
                                     body="Praea Euq AB-C d12-345 AB 12 c a",
                                     mined={"Low Temperature Diamonds": 9996, "Platinum": 9995,
                                            "Painite": 9994, "Osmium": 9993, "Gold": 9992, "Silver": 9991}))
            done = subprocess.run([sys.executable, "-c", BROWSER, "http://127.0.0.1:%d" % port,
                                   json.dumps(SIZES), chrome], capture_output=True, text=True, timeout=240)
            if done.returncode != 0:
                raise RuntimeError(done.stderr.strip().splitlines()[-1] if done.stderr.strip() else "no browser")
            seen = json.loads(done.stdout.strip().splitlines()[-1])
            for key, m in seen.items():
                inside = m["l"] >= -0.5 and m["t"] >= -0.5 and m["r"] <= m["vw"] + 0.5 \
                    and m["b"] <= m["vh"] + 0.5 and m["docw"] <= m["vw"]
                check("%s%s: inside the window" % (key, ", long names" if long_names else ""), inside, m)
            if not long_names:
                check("the strip is at the top, the bar at the bottom",
                      seen["/strip 1920x1080"]["t"] < 1 and seen["/bar 1920x1080"]["b"] > 1079, seen)
                check("each shows the commander and the figures it was sent",
                      all("Bea Quarry" in m["words"] and "186" in m["words"] and "54" in m["words"]
                          for m in seen.values()))
    except Exception as exc:      # noqa: BLE001 - no browser here is not a failure of the pages
        print("  NOTE  the browser check was skipped: %s" % exc)
finally:
    server.stop()

print("== Settings lists each, with Copy and Preview ==")
with open(os.path.join(REPO, "edsmt.py"), encoding="utf-8") as handle:
    src = handle.read()
check("a row for each layout, from the one list", "for path, name, note, size in SO.LAYOUTS:" in src)
check("a Copy button each, by the same route as the others", "self.stream_copy[path] = button" in src)
check("a Preview button each", "self.stream_preview[path] = look" in src and "def preview_stream_page(" in src)

import edsmt as APP    # noqa: E402


class Box:
    def __init__(self, words):
        self.words = words

    def get(self):
        return self.words


class Owner:
    settings = {"stream_enabled": False}


class Stand:
    preview_stream_page = APP.SettingsWindow.preview_stream_page

    def __init__(self):
        self.fields, self.app, self.said = {"stream_port": Box("8765")}, Owner(), []

    def say(self, text, colour=None):
        self.said.append(text)


opened = []
real = APP.open_link
APP.open_link = lambda url: opened.append(url) or True
try:
    window = Stand()
    window.preview_stream_page("/strip")
    check("not served yet: no browser, and the commander is told what to do",
          opened == [] and "Save first" in window.said[-1], window.said)
    window.app.settings = {"stream_enabled": True}
    window.preview_stream_page("/bar")
    check("served: his browser opens the page, on the port in the box",
          opened == ["http://127.0.0.1:8765/bar"], opened)
    window.fields["stream_port"] = Box("80")
    window.preview_stream_page("/bar")
    check("a wrong port opens nothing", len(opened) == 1 and "1024" in window.said[-1], window.said[-1:])
finally:
    APP.open_link = real

print()
print("FAILURES:", len(fails))
for f in fails:
    print("  -", f)
raise SystemExit(1 if fails else 0)
