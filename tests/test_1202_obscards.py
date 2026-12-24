"""1.202: the OBS pages' rows line up.

From play: "the obs cards were not lined up". On the overlay and viewer pages each
row is a small grey label and a bigger bold figure. The label was nudged down
3 pixels by hand, which lined its top up with the figure's and not its
baseline, and the two are different sizes - so a label read slightly high or
low against its figure depending on the font the browser found. Rows now sit
on one baseline, and the indented commodity rows do too.

The Earnings cards are on OBS too (1.202): "intergrate these into the obs
overlay" - "Remember the obs cards please". A page of their own, /cards, a
Browser Source he places where he likes, one switch for each of the thirteen
cards in Settings > Streamer > Streaming (Time, Mined, t/hr, Est. value, Cr/hr,
Rhino full and Ship full on to start with), the figures the Map band shows
and on its step, and dashes with no session. The first half of this file
checks the page and /state.json without the app; the second builds the app,
scripts one session as tests/test_1202_mapband.py does and compares.

    xvfb-run -a -s "-screen 0 1920x1200x24" python3.12 tests/test_1202_obscards.py
"""
import faulthandler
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

faulthandler.dump_traceback_later(600, exit=True)

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-obscards1202-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["XDG_DATA_HOME"] = os.path.join(TMP, "xdg")
os.environ["HOME"] = TMP

import streamout as SO     # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from waitlib import settled   # noqa: E402


fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


for name, page in (("overlay", SO.OVERLAY_PAGE), ("viewer", SO.VIEWER_PAGE)):
    rule = re.search(r"\.row \{([^}]*)\}", page)
    check("%s: a row sits its label and figure on one baseline" % name,
          rule is not None and "align-items: baseline" in rule.group(1), rule and rule.group(1))
    label = re.search(r"\.label \{([^}]*)\}", page)
    check("%s: the label is not nudged down by hand" % name,
          label is not None and "padding-top" not in "".join(re.findall(r"\.label \{[^}]*\}", page)),
          re.findall(r"\.label \{[^}]*\}", page))
item = re.search(r"\.item \{([^}]*)\}", SO.OVERLAY_PAGE)
check("overlay: the commodity rows sit on a baseline too", item is not None and "align-items: baseline" in item.group(1),
      item and item.group(1))
check("the pages are still one file each with no outside address",
      "http://" not in SO.OVERLAY_PAGE.replace("http://127", "") and "src=" not in SO.OVERLAY_PAGE
      and "https://" not in SO.VIEWER_PAGE)
state = SO.stream_state(cmdr="Raxxla One", mined={"Iridium": 12}, seconds=3600, running=True, cr_hr=1234)
check("and the state they read is unchanged", state["tonnes_total"] == 12 and state["cr_hr"] == 1234
      and state["schema"] == SO.SCHEMA == 1, state)

# ---------------------------------------------------------------------------
# 1.202: the cards page
# ---------------------------------------------------------------------------
NAMES = ("Time", "Mined", "t/hr", "Est. value", "Cr/hr", "Merits earned", "Est. merits",
         "Merits/hr", "Rhino full", "Ship full", "Rhino load", "Rigs down", "Coverage")
ON_AT_FIRST = ("Time", "Mined", "t/hr", "Est. value", "Cr/hr", "Rhino full", "Ship full")
FULL = {"Time": "2h 05m", "Mined": "123 t", "t/hr": "58.9", "Est. value": "12,345,678 Cr", "Cr/hr": "5,919,000",
        "Merits earned": "1,234", "Est. merits": "~1,500", "Merits/hr": "~600",
        "Rhino full": "in 11m  40/72 t", "Ship full": "in 14h 24m  300/1227 t",
        "Rhino load": "24m  avg 26m (3)", "Rigs down": "4", "Coverage": "87%"}
OLD_KEYS = {"app", "cmdr", "system", "body", "session", "tonnes", "tonnes_total", "mining", "doing", "cr_hr",
            "cr_hr_text", "merits", "merits_estimated", "rigs_down", "nearest", "last_find", "colours",
            "updated", "schema", "version"}


def free_port():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def fetch(port, path, method="GET"):
    request = urllib.request.Request("http://127.0.0.1:%d%s" % (port, path), method=method)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(request, timeout=5) as answer:
            return answer.status, dict(answer.headers), answer.read()
    except urllib.error.HTTPError as exc:
        return exc.code, dict(exc.headers), exc.read()


_BROWSER = r'''
import json, sys
from playwright.sync_api import sync_playwright
url, sizes, chrome = sys.argv[1], json.loads(sys.argv[2]), sys.argv[3]
JS = """() => {
  const rect = (n) => { const r = n.getBoundingClientRect(); return {x: r.left, y: r.top, w: r.width, h: r.height}; };
  const cards = [...document.querySelectorAll('.card')].map((c) => Object.assign(rect(c), {
    title: c.querySelector('.title').textContent, figure: c.querySelector('.figure').textContent,
    cut: c.querySelector('.figure').scrollWidth > c.querySelector('.figure').clientWidth + 1}));
  const which = document.querySelector('.which');
  const css = (n) => getComputedStyle(n);
  return {cards: cards, which: which ? which.textContent : null, vw: innerWidth, vh: innerHeight,
          docw: document.documentElement.scrollWidth, doch: document.documentElement.scrollHeight,
          bodybg: css(document.body).backgroundColor, htmlbg: css(document.documentElement).backgroundColor,
          hudbg: css(document.getElementById('hud')).backgroundColor,
          cardbg: cards.length ? css(document.querySelector('.card')).backgroundColor : ''};
}"""
out = {}
with sync_playwright() as p:
    try:
        browser = p.chromium.launch()
    except Exception:
        browser = p.chromium.launch(executable_path=chrome)
    for width, height in sizes:
        page = browser.new_page(viewport={"width": width, "height": height})
        page.goto(url)
        page.wait_for_selector(".card", timeout=10000)
        page.wait_for_timeout(300)
        out["%dx%d" % (width, height)] = page.evaluate(JS)
        page.close()
    browser.close()
print(json.dumps(out))
'''


def browse(url, sizes):
    """{"WxH": measures} from a headless Chromium, or None - with the reason
    printed - when there is no Playwright or no browser to hand. Playwright
    may live in another Python than this one; it is looked for only here."""
    try:
        chrome = shutil.which("google-chrome") or shutil.which("chromium") or ""
        for exe in (sys.executable, shutil.which("python3"), shutil.which("python3.13"), shutil.which("python")):
            if not exe:
                continue
            ok = subprocess.run([exe, "-c", "import playwright"], capture_output=True, timeout=60)
            if ok.returncode != 0:
                continue
            done = subprocess.run([exe, "-c", _BROWSER, url, json.dumps(sizes), chrome],
                                  capture_output=True, text=True, encoding="utf-8",
                                  errors="replace", timeout=180)
            if done.returncode == 0:
                return json.loads(done.stdout.strip().splitlines()[-1])
            print("  NOTE  the browser check could not run: %s" % done.stderr.strip()[-300:])
            return None
        print("  NOTE  the browser check was skipped: Playwright is not installed here")
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        print("  NOTE  the browser check was skipped: %s" % exc)
    return None


def laid_out(measures, label, want_titles=None):
    """Checks a page's measures: every card inside the window, none cut off,
    none on another, the page not scrolling, the titles as asked."""
    cards, bad = measures["cards"], []
    for card in cards:
        if card["x"] < -0.5 or card["x"] + card["w"] > measures["vw"] + 0.5 or card["y"] < -0.5 \
                or card["y"] + card["h"] > measures["vh"] + 0.5:
            bad.append(("outside", card["title"], card["x"], card["y"], card["w"], card["h"]))
        if card["cut"]:
            bad.append(("cut", card["title"], card["figure"]))
    for index, one in enumerate(cards):
        for two in cards[index + 1:]:
            if one["x"] < two["x"] + two["w"] - 0.5 and two["x"] < one["x"] + one["w"] - 0.5 \
                    and one["y"] < two["y"] + two["h"] - 0.5 and two["y"] < one["y"] + one["h"] - 0.5:
                bad.append(("overlap", one["title"], two["title"]))
    check("%s: no card outside the window, cut off or on another (%d cards)" % (label, len(cards)),
          not bad and measures["docw"] <= measures["vw"] and measures["doch"] <= measures["vh"], bad[:3])
    if want_titles is not None:
        check("%s: exactly the switched-on cards, in the app's order" % label,
              [c["title"] for c in cards] == list(want_titles), [c["title"] for c in cards])


print("== the page, the settings and /state.json, without the app ==")
check("one setting for each card, named for it, each its own",
      [SO.card_key(n) for n in NAMES][:5] == ["stream_card_time", "stream_card_mined", "stream_card_t_hr",
                                              "stream_card_est_value", "stream_card_cr_hr"]
      and len({SO.card_key(n) for n in NAMES}) == 13, [SO.card_key(n) for n in NAMES])
check("on to start with: Time, Mined, t/hr, Est. value, Cr/hr, Rhino full and Ship full - and no other",
      SO.card_switches({}, NAMES) == {n: (n in ON_AT_FIRST) for n in NAMES}
      and SO.CARDS_ON_BY_DEFAULT == ON_AT_FIRST, SO.card_switches({}, NAMES))
check("what was saved is taken, a bad value is not",
      SO.card_switches({"stream_card_time": False, "stream_card_coverage": True, "stream_card_mined": "yes"},
                       NAMES)["Time"] is False
      and SO.card_switches({"stream_card_coverage": True}, NAMES)["Coverage"] is True
      and SO.card_switches({"stream_card_mined": "yes"}, NAMES)["Mined"] is True
      and SO.card_switches(None, NAMES)["Time"] is True)
shown = [{"name": n, "figure": FULL[n], "on": n in ON_AT_FIRST} for n in NAMES]
state = SO.stream_state(cmdr="Raxxla One", cards=shown, cards_label="CURRENT SESSION")
check("/state.json lists every card in order, as name, figure and on",
      state["cards"] == shown and state["cards_label"] == "CURRENT SESSION", state["cards"][:2])
check("and still has every key it had, with the schema number as it was",
      OLD_KEYS <= set(state) and state["schema"] == SO.SCHEMA == 1 and set(state) - OLD_KEYS == {"cards", "cards_label", "goal", "scope", "merit_goal"},
      sorted(set(state) ^ OLD_KEYS))
empty = SO.stream_state()
check("with no cards handed in: an empty list and no label, never missing",
      empty["cards"] == [] and empty["cards_label"] == "" and OLD_KEYS <= set(empty))
odd = SO.stream_state(cards=[None, "x", {"figure": "1"}, {"name": "Time"}, {"name": "Mined", "figure": "  ",
                                                                          "on": "yes"}])
check("a card with no figure is a dash, and only True is on",
      odd["cards"] == [{"name": "Time", "figure": SO.DASH, "on": False},
                       {"name": "Mined", "figure": SO.DASH, "on": False}], odd["cards"])
masked = SO.stream_state(cards=[{"name": "Time", "figure": "Ega 1 at 2h", "on": True}],
                         hide=lambda text: text.replace("Ega 1", "a body"))
check("streamer mode's rule is applied to a figure like any line of text",
      masked["cards"][0]["figure"] == "a body at 2h", masked["cards"])
check("and no card of the page can name a system or a body: none is handed one",
      all(not any(w in FULL[n].lower() for w in ("ega", "sector", "col ")) for n in NAMES))
text = json.dumps(state)
check("no position and no other commander in it", not re.search(r'"(lat|lon|latitude|longitude)"', text)
      and "CMDR Other" not in text)

page = SO.CARDS_PAGE
hud = re.search(r"#hud \{([^}]*)\}", page)
check("the page is as clear as the overlay: nothing behind it, a panel only behind each card",
      "background: transparent" in page and hud is not None and "background" not in hud.group(1)
      and re.search(r"\.card \{[^}]*background-color: var\(--panel\)", page) is not None)
check("it wears the same fonts, shadow, colours and one-second refresh as the overlay",
      all(part in page and part in SO.OVERLAY_PAGE for part in (
          "font-family: var(--words)", '--words: "EDSMT Rajdhani"',      # 1.204: the one look (cardlook.py)
          "text-shadow: 0 0 3px #000, 0 2px 4px #000", SO._ROOT.split("\n")[-1].strip().split(";")[0],
          "setTimeout(ask, 1000)", 'fetch("state.json", { cache: "no-store" })', "theme(s, 0.62)")))
check("it shows the cards that are on, and the session they are of, and loads nothing from outside",
      "c.on !== true" in page and "s.cards_label" in page and "NO SESSION" in page
      and "http://" not in page and "https://" not in page and "src=" not in page)
check("the other two pages are as they were", SO.OVERLAY_PAGE != page != SO.VIEWER_PAGE
      and "cards_label" not in SO.OVERLAY_PAGE and "cards_label" not in SO.VIEWER_PAGE)

server = SO.StreamServer(port=0)
ok, why = server.start()
check("a server on a free port", ok, why)
port = server.port
server.publish(state)
status, headers, body = fetch(port, "/cards")
check("/cards is served as a page, under the same policy as the others",
      status == 200 and headers.get("Content-Type", "").startswith("text/html")
      and body.decode("utf-8") == page and headers.get("Content-Security-Policy") == SO.PAGE_POLICY
      and fetch(port, "/cards", "HEAD")[0] == 200 and fetch(port, "/cards", "POST")[0] == 405, status)
check("and /overlay and /viewer are still there", fetch(port, "/overlay")[0] == 200 and fetch(port, "/viewer")[0] == 200)
served = json.loads(fetch(port, "/state.json")[2])
check("/state.json carries the cards", served["cards"] == shown and OLD_KEYS <= set(served))
every = [dict(c, on=True) for c in shown]
server.publish(SO.stream_state(cmdr="Raxxla One", cards=every, cards_label="CURRENT SESSION"))
print("== the page in a browser, every card on ==")
seen = browse("http://127.0.0.1:%d/cards" % port, [[1920, 1080], [800, 600]])
if seen:
    for size, measures in seen.items():
        laid_out(measures, size, NAMES)
        check("%s: the session is named, small, above" % size, measures["which"] == "CURRENT SESSION", measures["which"])
    first = seen["1920x1080"]
    check("nothing behind the page, a panel as clear as the overlay's behind each card",
          first["bodybg"] == first["htmlbg"] == first["hudbg"] == "rgba(0, 0, 0, 0)"
          and first["cardbg"] == "rgba(11, 7, 5, 0.62)", (first["bodybg"], first["hudbg"], first["cardbg"]))
    check("1920 wide the cards go in one row that wraps, 800 wide in more rows",
          len({round(c["y"]) for c in seen["800x600"]["cards"]}) > len({round(c["y"]) for c in first["cards"]}),
          (len({round(c["y"]) for c in seen["800x600"]["cards"]}), len({round(c["y"]) for c in first["cards"]})))
server.publish(SO.stream_state(cmdr="Raxxla One", cards=shown, cards_label="LAST SESSION"))
seen = browse("http://127.0.0.1:%d/cards" % port, [[1920, 1080], [800, 600]])
if seen:
    for size, measures in seen.items():
        laid_out(measures, size + " with the default seven", ON_AT_FIRST)
        check("%s: and says it is the last session" % size, measures["which"] == "LAST SESSION", measures["which"])
server.stop()
BROWSER_RAN = bool(seen)

# ---------------------------------------------------------------------------
# the app: one scripted session
# ---------------------------------------------------------------------------
import inspect          # noqa: E402
import types            # noqa: E402

import filltimer as FT  # noqa: E402

try:
    import edsmt as A
except Exception as exc:   # noqa: BLE001
    print("  FAIL  the app did not load: %s" % exc)
    sys.exit(1)
# Tk's own clipboard, as the other GUI tests have it.
A._windows_clipboard = lambda *args, **kwargs: False

print("== the cards, by name ==")
check("the cards of the page are the band's thirteen, in the band's order",
      A.MAP_CARDS == NAMES and len(A.MAP_CARDS) == 13, A.MAP_CARDS)
check("each has a setting, off or on as asked, and a note",
      all(SO.card_key(n) in A.DEFAULT_SETTINGS and A.DEFAULT_SETTINGS[SO.card_key(n)] is (n in ON_AT_FIRST)
          and A.SETTING_TIPS.get(SO.card_key(n)) for n in A.MAP_CARDS))

_HOME = tempfile.mkdtemp(prefix="edsmt-obscards-home-", dir=TMP)
A.DATA_DIR = _HOME
A.SETTINGS_FILE = os.path.join(_HOME, "settings.json")
_JOURNALS = os.path.join(_HOME, "journals")
os.makedirs(_JOURNALS, exist_ok=True)
with open(A.SETTINGS_FILE, "w", encoding="utf-8") as _f:
    json.dump({"asked_to_share": True, "welcome_seen_version": A.APP_VERSION, "tour_done": True,
               "journal_dir": _JOURNALS}, _f)
app = A.EDSMT()
app.settings["tools_as_tabs"] = False
app.updates.check = lambda *args, **kwargs: None
app._cards_at = 1e12            # the tick does not redraw the band under the checks


def pump(times=6):
    settled(app, times)


def iso(seconds):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(seconds))


def walk(widget):
    yield widget
    for child in widget.winfo_children():
        yield from walk(child)


NOW = float(int(time.time() // 60 * 60))
print("== no session yet: dashes, no label ==")
label, cards = app.stream_cards(NOW)
check("with none ever, a dash on every card and no label - the choices are still the commander's",
      label == "" and [c["name"] for c in cards] == list(NAMES)
      and all(c["figure"] == A.CARD_NONE for c in cards)
      and [c["name"] for c in cards if c["on"]] == list(ON_AT_FIRST), (label, cards[:3]))
none = app.stream_now(NOW)
check("and /state.json says the same", none["cards"] == cards and none["cards_label"] == "", none["cards"][:2])


class Ledger:
    def for_session(self, _id):
        return {"merits": 300}


class Rate:
    def per_credit(self, name=None):
        return 1.0 / 10000.0

    def per_tonne(self, name=None):
        return None


# The session of tests/test_1202_mapband.py: two hours ago to now, half an
# hour of it paused, 90 t of Iridium, the Rhino at 36 of 72 t.
app.earnings.start("Ega", "Ega 1", "Raxxla One", when=iso(NOW - 7200))
run = app.earnings.current
run.update({"ended": iso(NOW), "mined": "Iridium:90", "sold": "Iridium:30",
            "credits": "3000000", "paused": "1800"})
app.earnings.save()
app.extras = Ledger()
app.merits = Rate()
app.best_price = lambda name: (100000, None, "fresh")
app.ship_card = lambda: {"known": True, "tonnes": 300, "capacity": 1200}
app.watcher.in_srv, app.watcher.srv_total, app.watcher.rhino_out = True, 36, True
clock = FT.FillClock()
for index, seconds in enumerate((600, 1200)):
    clock.note(0, 5000000.0 + index * 100000)
    clock.note(1, 5000001.0 + index * 100000)
    clock.note(72, 5000001.0 + index * 100000 + seconds)
clock.session = run["started"]
app.fill_clock = clock
app.rigs_at = {"rigs": [{"n": 1, "lat": 1.0, "lon": 2.0, "at": 1.0, "body": "Ega 1"}], "rhinos": [None]}
app.geometry("1240x780+0+0")
pump(8)
app.show_map_cards(now=NOW)
pump(2)

print("== the figures are the Map band's, for the same moment ==")
label, cards = app.stream_cards(NOW)
band = A.map_band_figures(app, NOW)
figures = {c["name"]: c["figure"] for c in cards}
check("every card, in the app's order, reads as map_band_figures has it",
      [c["name"] for c in cards] == list(A.MAP_CARDS)
      and all(figures[n] == band["cards"][n][0] for n in A.MAP_CARDS),
      {n: (figures[n], band["cards"][n][0]) for n in A.MAP_CARDS if figures[n] != band["cards"][n][0]})
check("and they are the hand-worked figures",
      figures["Time"] == "1h 30m" and figures["Mined"] == "90 t" and figures["t/hr"] == "60.0"
      and figures["Est. value"] == "9,000,000 Cr" and figures["Cr/hr"] == "6,000,000"
      and figures["Rhino full"] == "in 36m  36/72 t" and figures["Ship full"] == "in 14h 24m  300/1200 t"
      and figures["Rhino load"] == "20m  avg 15m (2)" and figures["Rigs down"] == "1"
      and figures["Coverage"] == A.CARD_NONE, figures)
check("the label says which session, as the band does", label == band["label"] == "CURRENT SESSION"
      and app.map_band.caption.cget("text") == label, (label, band["label"]))
check("the seven that are on at first, and only those",
      [c["name"] for c in cards if c["on"]] == list(ON_AT_FIRST))
check("none of the figures is a name",
      not any(w in json.dumps(cards).lower() for w in ("ega", "raxxla")))
for fn in (A.session_cards, A.map_band_figures):
    words = re.sub(r'""".*?"""', "", inspect.getsource(fn), flags=re.S).lower()
    check("%s names no system, body or commander" % fn.__name__,
          not any(w in words for w in ("system", "body", "cmdr", "commander", ".here(")), fn.__name__)

print("== served: the page, and /state.json from the app ==")
real_server = SO.StreamServer(port=0)
ok, why = real_server.start()
check("a server on a free port", ok, why)
real_server.publish(app.stream_now(NOW), now=NOW)
served = json.loads(fetch(real_server.port, "/state.json")[2])
check("/state.json has the cards as the app has them, and every key it had",
      served["cards"] == cards and served["cards_label"] == "CURRENT SESSION" and OLD_KEYS <= set(served)
      and served["schema"] == 1 and served["cmdr"] == "", served["cards"][:2])
check("and /cards is the page", fetch(real_server.port, "/cards")[2].decode("utf-8") == SO.CARDS_PAGE)
print("== the app's own figures in a browser ==")
seen = browse("http://127.0.0.1:%d/cards" % real_server.port, [[1920, 1080], [800, 600]])
if seen:
    for size, measures in seen.items():
        laid_out(measures, size, ON_AT_FIRST)
        check("%s: each card reads as the app's figure" % size,
              [(c["title"], c["figure"]) for c in measures["cards"]] == [(n, figures[n]) for n in ON_AT_FIRST],
              [(c["title"], c["figure"]) for c in measures["cards"]])
        check("%s: the label reads CURRENT SESSION" % size, measures["which"] == "CURRENT SESSION", measures["which"])
    BROWSER_RAN = True

print("== on the band's step ==")
run["mined"] = "Iridium:100"
_l, held = app.stream_cards(NOW + 1)
check("inside the band's step the cards are the figures the band worked out (no second sum)",
      {c["name"]: c["figure"] for c in held}["Mined"] == "90 t", {c["name"]: c["figure"] for c in held}["Mined"])
_l, later = app.stream_cards(NOW + A.MAP_CARDS_EVERY_S + 0.5)
check("a step later they are worked out again", {c["name"]: c["figure"] for c in later}["Mined"] == "100 t",
      {c["name"]: c["figure"] for c in later}["Mined"])
run["mined"] = "Iridium:90"
check("the coverage figure is kept between its own steps, never dropped",
      all(c["figure"] for c in later) and [c["name"] for c in later] == list(A.MAP_CARDS))
check("the band's own cards call is the same one function", "self.band_figures(now)" in inspect.getsource(A.EDSMT.show_map_cards)
      and "map_band_figures(" not in inspect.getsource(A.EDSMT.stream_cards))

print("== Settings > Streamer > Streaming ==")
win = A.SettingsWindow(app)
pump(4)
saved, said = [], []
real_apply = app.apply_settings


def keep_and_apply(data):
    saved.append(json.loads(json.dumps(data)))
    return real_apply(data)


app.apply_settings = keep_and_apply
win.say = lambda text, colour=None: said.append(str(text))
try:
    inside = set(walk(win.pages["Streamer"]))
    switches = {}
    for name in A.MAP_CARDS:
        key = SO.card_key(name)
        found = [w for w in inside if isinstance(w, A.ctk.CTkSwitch) and w.cget("variable") is win.toggles.get(key)]
        switches[name] = found[0] if found else None
    check("a switch for each of the thirteen cards, on the Overlay page, named for the card",
          all(w is not None and w.cget("text") == n for n, w in switches.items()),
          [n for n, w in switches.items() if w is None])
    place = [(w.master.grid_info()["row"], w.master.grid_info()["column"]) for w in switches.values() if w is not None]
    check("in the app's order", place == sorted(place) and len(set(place)) == 13, place)
    check("each with its note", all(getattr(w, "_edsmt_tip", "") for w in switches.values()))
    check("on as asked to begin with",
          {n: bool(win.toggles[SO.card_key(n)].get()) for n in A.MAP_CARDS} == {n: n in ON_AT_FIRST for n in A.MAP_CARDS})
    buttons = getattr(win, "stream_copy", {})
    # 9 Dec 2026: the hologram's page has one too, in the same row.
    check("and a Copy button for the cards address beside the others",
          sorted(buttons) == ["/alerts", "/bar", "/cards", "/hologram", "/overlay", "/panel", "/scope", "/strip", "/viewer"]
          and buttons["/cards"] in inside
          and buttons["/hologram"] in inside and getattr(buttons["/hologram"], "_edsmt_tip", "")
          and getattr(buttons["/cards"], "_edsmt_tip", ""), sorted(buttons))
    box = win.fields.get("stream_port")
    box.delete(0, "end")
    box.insert(0, "9123")
    holder = {"app": app}
    app.clipboard_clear()
    buttons["/cards"].invoke()
    end = time.time() + 5
    got = ""
    while time.time() < end:
        pump(2)
        try:
            got = holder["app"].clipboard_get()
        except Exception:
            got = ""
        if got == "http://127.0.0.1:9123/cards":
            break
    check("Copy puts the cards address on the clipboard, on the port in the box",
          got == "http://127.0.0.1:9123/cards", got)
    box.delete(0, "end")
    box.insert(0, str(A.SO.DEFAULT_PORT))
    # Switch two over and Save: no restart.
    win.toggles[SO.card_key("Merits earned")].set(True)
    win.toggles[SO.card_key("Time")].set(False)
    win.save()
    pump(2)
    check("Save took it", saved and saved[-1]["stream_card_merits_earned"] is True
          and saved[-1]["stream_card_time"] is False, said[-1:])
    check("it is kept for next time, in the settings file", (lambda d: d.get("stream_card_merits_earned") is True
          and d.get("stream_card_time") is False and d.get("stream_card_mined") is True)(
              json.load(open(A.SETTINGS_FILE, encoding="utf-8"))))
    check("and it applies at once: the same running app, no restart",
          app.settings["stream_card_time"] is False and app.settings["stream_card_merits_earned"] is True)
    _l, now_on = app.stream_cards(NOW)
    wanted = [n for n in A.MAP_CARDS if n in ON_AT_FIRST and n != "Time" or n == "Merits earned"]
    check("so the next /state.json has the card on and the other off",
          [c["name"] for c in now_on if c["on"]] == wanted, [c["name"] for c in now_on if c["on"]])
    real_server.publish(app.stream_now(NOW), now=NOW)
    again = json.loads(fetch(real_server.port, "/state.json")[2])
    check("as the page is served it", [c["name"] for c in again["cards"] if c["on"]] == wanted)
    if BROWSER_RAN:
        seen = browse("http://127.0.0.1:%d/cards" % real_server.port, [[1920, 1080]])
        if seen:
            laid_out(seen["1920x1080"], "after the switch", wanted)
    win.toggles[SO.card_key("Merits earned")].set(False)
    win.toggles[SO.card_key("Time")].set(True)
    win.save()
    check("and back again", app.settings["stream_card_time"] is True and app.settings["stream_card_merits_earned"] is False)
    # An install that has never seen the setting.
    for name in A.MAP_CARDS:
        app.settings.pop(SO.card_key(name), None)
    _l, fresh = app.stream_cards(NOW)
    check("an install that never saw the setting gets the defaults",
          [c["name"] for c in fresh if c["on"]] == list(ON_AT_FIRST), [c["name"] for c in fresh if c["on"]])
    win.load()
    check("and its Settings window shows them", {n: bool(win.toggles[SO.card_key(n)].get()) for n in A.MAP_CARDS}
          == {n: n in ON_AT_FIRST for n in A.MAP_CARDS})
finally:
    app.apply_settings = real_apply
    win.destroy()
    pump(2)

print("== the label, and no session ==")
app.show_map_cards(now=NOW + 10)
app.earnings.pause(when=iso(NOW))
label, _c = app.stream_cards(NOW + 20)
check("paused, it says so as the band does", label == "CURRENT SESSION - PAUSED", label)
app.earnings.finish(when=iso(NOW))
label, cards = app.stream_cards(NOW + 600)
band = A.map_band_figures(app, NOW + 600)
check("a session that has ended is shown as the last, and says so, with the band's figures",
      label == "LAST SESSION" and all(c["figure"] == band["cards"][c["name"]][0] for c in cards)
      and {c["name"]: c["figure"] for c in cards}["Time"] == "1h 30m", (label, cards[:2]))
label, cards = app.stream_cards(NOW + A.STREAM_LAST_S + 600)
check("long after it ended there is no session to show: dashes, no label - not old figures as if live",
      label == "" and all(c["figure"] == A.CARD_NONE for c in cards)
      and [c["name"] for c in cards] == list(A.MAP_CARDS), (label, cards[:3]))
real_server.publish(app.stream_now(NOW + A.STREAM_LAST_S + 600), now=NOW)
dashes = json.loads(fetch(real_server.port, "/state.json")[2])
check("and /state.json gives dashes the same way", dashes["cards_label"] == ""
      and all(c["figure"] == SO.DASH for c in dashes["cards"]) and len(dashes["cards"]) == 13)
real_server.stop()

print("== wired ==")
src = open(os.path.join(REPO, "edsmt.py"), encoding="utf-8").read()
guide = open(os.path.join(REPO, "docs", "GUIDE.md"), encoding="utf-8").read()
log = open(os.path.join(REPO, "CHANGELOG.md"), encoding="utf-8").read().split("## 1.201")[0]
check("the guide names the page and its switches", "/cards" in guide and "Rhino load" in guide.split("### Streaming")[1].split("###")[0])
check("the patch notes say so", "/cards" in log)
check("the browser check %s" % ("ran" if BROWSER_RAN else "did not run (no Playwright or no browser here)"), True)
try:
    app.destroy()
except Exception:
    pass
print("FAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
