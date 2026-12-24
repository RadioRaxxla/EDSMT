"""1.204: the game on one PC and OBS on another.

Asked for: a commander who streams from a second PC must be able to show
EDSMT's overlays, alerts and hologram there. It is off until switched on;
then the OBS pages are answered on the home network and nowhere else, there
is a page to set OBS up from, and the hologram keeps time although the two
PCs' clocks differ.

Every commander, system and figure here is made up.

    python tests/test_1204_streampc.py
"""
import os
import re
import socket
import sys
import tempfile
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-streampc-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

import deckbuttons as DK   # noqa: E402
import streamout as SO     # noqa: E402
import streampc as SP      # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


def ask(port, path, host="127.0.0.1", at="127.0.0.1"):
    req = urllib.request.Request("http://%s:%d%s" % (at, port, path), headers={"Host": host})
    try:
        with urllib.request.urlopen(req, timeout=5) as answer:
            return answer.status, dict(answer.headers), answer.read()
    except urllib.error.HTTPError as exc:
        return exc.code, dict(exc.headers), exc.read()


def free_port():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def as_other_pc(client):
    """The server's own rules, with the request made to look as if it came
    from `client`: where it came from is all another PC changes."""
    class Other(SO._Handler):
        def setup(self):
            super().setup()
            self.client_address = (client, 50000)
    return Other


class Listening:
    """A server a made-up PC asks: the real handler, told where the asker is."""

    def __init__(self, client, lan=False, two_pc=False, deck_key=""):
        self.client, self.args, self.deck_key = client, (lan, two_pc), deck_key

    def __enter__(self):
        self.was, SO._Handler = SO._Handler, as_other_pc(self.client)
        self.server = SO.StreamServer(port=0)
        self.server.deck_key = self.deck_key
        self.port = free_port()
        self.server.follow(True, self.port, lan=self.args[0], two_pc=self.args[1])
        return self

    def get(self, path, host="192.168.1.20"):
        return ask(self.port, path, "%s:%d" % (host, self.port))

    def __exit__(self, *_exc):
        self.server.stop()
        SO._Handler = self.was


OTHER = "192.168.1.30"
print("== off until switched on ==")
with Listening(OTHER) as pc:
    check("with it off another PC is refused every page",
          all(pc.get(p)[0] == 403 for p in SP.PAGE_PATHS + SP.DATA_PATHS))
    check("and the server listens on this PC only", pc.server.address()[0] == "127.0.0.1")
with Listening(OTHER, lan=True) as pc:
    check("the phone's second screen does not open the OBS pages",
          pc.get("/screen")[0] == 200 and all(pc.get(p)[0] == 403 for p in SP.PAGE_PATHS),
          [pc.get(p)[0] for p in SP.PAGE_PATHS])

print("== switched on ==")
with Listening(OTHER, two_pc=True, deck_key="made-up-key") as pc:
    got = {p: pc.get(p)[0] for p in SP.PAGE_PATHS}
    check("the streaming PC is given every OBS page", set(got.values()) == {200}, got)
    check("and what they ask for", all(pc.get(p)[0] == 200 for p in
                                       ("/state.json", "/hologram.json", "/alerts.json")))
    check("and the type they are set in", pc.get("/font/rajdhani-bold.ttf")[0] == 200)
    check("but not the phone's page or the map picture, which is its own switch",
          pc.get("/screen")[0] == 403 and pc.get("/map.png")[0] == 403)
    check("nothing else is there", pc.get("/settings.json")[0] == 403 and pc.get("/hologram/../x")[0] == 404)
    check("a Stream Deck button stays this PC's own, even with the right key",
          pc.get("/do/deposit?key=made-up-key")[0] == 403 and pc.server.take_presses() == [])
    check("a web page's name for this PC is not taken", pc.get("/strip", "gaming-pc.example.com")[0] == 403
          and pc.get("/strip", "example.com")[0] == 403)
    check("Settings can say who is showing them", pc.server.visits.last[0] == OTHER, pc.server.visits.last)
with Listening("8.8.8.8", two_pc=True) as pc:
    check("an address on the internet is refused", pc.get("/strip")[0] == 403 and pc.server.visits.last is None)
with Listening(OTHER, two_pc=True) as pc:
    said = pc.server.follow(True, pc.port, lan=False, two_pc=False)
    check("switched off again, it goes back to this PC only",
          pc.server.address()[0] == "127.0.0.1" and "this PC only" in said, said)

print("== this PC's numbers ==")
LINK_LOCAL = ".".join(("169", "254", "3", "4"))   # what Windows gives a card with no router
check("a home router's number is offered before a VPN's and a virtual machine's",
      SP.pick(["10.8.0.2", "192.168.56.1", "192.168.1.20", "127.0.0.1", "8.8.8.8", LINK_LOCAL], "10.8.0.2")
      == ["192.168.1.20", "10.8.0.2", "192.168.56.1", LINK_LOCAL],
      SP.pick(["10.8.0.2", "192.168.56.1", "192.168.1.20", "127.0.0.1", "8.8.8.8", LINK_LOCAL], "10.8.0.2"))
check("of two home numbers, the one in use first",
      SP.pick(["192.168.0.5", "192.168.1.20"], "192.168.1.20")[0] == "192.168.1.20")
check("the one picked is used while this PC has it, else the best",
      SP.chosen("10.8.0.2", ["192.168.1.20", "10.8.0.2"]) == "10.8.0.2"
      and SP.chosen("10.9.9.9", ["192.168.1.20"]) == "192.168.1.20" and SP.chosen("", []) == "")
check("this PC's own are home network numbers", all(SO.lan_client_ok(a) for a in SP.addresses()))

print("== has it got through? ==")
url = "http://192.168.1.20:8765/obs"
check("nothing said while it is off", SP.status(False, False, None, 0, url) == ("", None))
check("before Save it says to", "Save first" in SP.status(True, False, None, 0, url)[0])
words, good = SP.status(True, True, None, 0, url)
check("nobody yet: where to go, and what usually stops it", good is False and url in words and "firewall" in words)
check("showing now", SP.status(True, True, (OTHER, 100.0), 103.0, url) == ("Connected: %s is showing your pages." % OTHER, True))
check("gone quiet", "5 min ago" in SP.status(True, True, (OTHER, 100.0), 400.0, url)[0])
seen = SP.Visits()
seen.note("192.168.1.40", "/screen", 1.0)
seen.note("192.168.1.40", "/state.json", 2.0)
check("a phone on the second screen is not the streaming PC", seen.last is None)

print("== the set-up page ==")
page = SP.SETUP_PAGE
check("lists every page there is for OBS",
      {p for p in SO.PAGES if p not in ("/", "/screen")} | {"/hologram", "/alerts"} == {s[0] for s in SP.SOURCES})
sizes = {s[0]: "%d x %d" % s[3:] for s in SP.SOURCES}
check("with the sizes Settings gives", all(sizes[path] == size for path, _n, _w, size in SO.LAYOUTS))
check("a link OBS reads the name and size from",
      'href="/strip?layer-name=EDSMT%20Strip&amp;layer-width=1920&amp;layer-height=100"' in page)
check("and it loads nothing from anywhere else", not re.search(r'(src|href)="(?!/|data:)', page) and "http" not in page)

print("== the hologram's clock ==")
holo = SO.HOLOGRAM_PAGE
check("the app's clock goes with what the voice is saying",
      SO.StreamServer(port=0) is not None and "X-EDSMT-Now" in holo and "now + skew >= state.start" in holo)
with Listening(OTHER, two_pc=True) as pc:
    check("and the server sends it", int(pc.get("/hologram.json")[1]["X-EDSMT-Now"]) > 0)

print("== the addresses Settings copies ==")
check("for this PC as before", SO.page_url(8765, "/strip") == "http://127.0.0.1:8765/strip")
check("for the streaming PC", SO.page_url(8765, "/strip", "192.168.1.20") == "http://192.168.1.20:8765/strip")
check("the buttons keep this PC's", "http://127.0.0.1:8765/do/deposit?key=k" in DK.sheet(8765, "k"))
src = open(os.path.join(REPO, "edsmt.py"), encoding="utf-8").read()
check("a setting, off to start with", re.search(r'"stream_two_pc":\s*False', src) is not None)
names = re.findall(r"^import (\w+) as (\w+)", src, re.M)
twice = sorted({short for long, short in names if len({l for l, s in names if s == short}) > 1})
check("no two parts of the app are given the same short name", not twice, twice)

if fails:
    print("\n%d failed" % len(fails))
    sys.exit(1)
print("\nEverything passed.")
