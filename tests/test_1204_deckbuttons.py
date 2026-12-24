"""1.204: buttons for a Stream Deck, with no key pressed and nothing sent to the game.

Each action has an address on this PC; opening it does what the action's
key does. Off until switched on, 127.0.0.1 only, and a key in the address.

    python tests/test_1204_deckbuttons.py
"""
import os
import sys
import tempfile
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-deck-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP
for name in ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy", "ALL_PROXY", "all_proxy"):
    os.environ.pop(name, None)
os.environ["NO_PROXY"] = os.environ["no_proxy"] = "127.0.0.1,localhost"

import deckbuttons as DK   # noqa: E402
import streamout as SO     # noqa: E402
import edsmt as APP        # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


print("\n-- the buttons --")
names = [action for action, _label in DK.ACTIONS]
check("the main jobs each have a button", all(name in names for name in (
    "location", "border", "deposit", "update", "rigs", "allup", "rig1", "rig6", "rig1up", "rig6up",
    "overlay", "lock", "sites", "seen", "stop_guiding")), names)
check("no button twice", len(names) == len(set(names)))
with open(os.path.join(REPO, "edsmt.py"), encoding="utf-8") as handle:
    source = handle.read()
start = source.index("    def run_hotkeys(")
runner = source[start:source.index("\n    def ", start + 10)]
missing = [name for name in names
           if '"%s"' % name not in runner and not name.startswith("rig")]
check("every button is something a key already does", not missing, missing)
check("a key is long and different each time", len(DK.new_key()) >= 12 and DK.new_key() != DK.new_key())
check("an address is on this PC and carries the key",
      DK.url(8765, "deposit", "abc") == "http://127.0.0.1:8765/do/deposit?key=abc", DK.url(8765, "deposit", "abc"))
check("the right address is understood", DK.parse("/do/deposit", "key=abc", "abc") == "deposit")
check("the wrong key is not", DK.parse("/do/deposit", "key=abd", "abc") is None)
check("no key in the address is not", DK.parse("/do/deposit", "", "abc") is None)
check("with no key set nothing is", DK.parse("/do/deposit", "key=", "") is None)
check("an action EDSMT does not have is not", DK.parse("/do/quit", "key=abc", "abc") is None)
check("another path is not", DK.parse("/state.json", "key=abc", "abc") is None)
sheet = DK.sheet(8765, "abc").splitlines()
check("the sheet has a line a button, name then address", len(sheet) == len(DK.ACTIONS)
      and sheet[2] == "Mark deposit: http://127.0.0.1:8765/do/deposit?key=abc", sheet[:3])

print("\n-- the server --")
server = SO.StreamServer(port=0)
ok, why = server.start()
check("the server starts", ok, why)
port = server.port


def get(path):
    try:
        with urllib.request.urlopen("http://127.0.0.1:%d%s" % (port, path), timeout=5) as reply:
            return reply.status, reply.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode("utf-8")


try:
    check("with the buttons off an address is not found", get("/do/deposit?key=abc")[0] == 404
          and server.take_presses() == [])
    server.deck_key = "abc"
    status, text = get("/do/deposit?key=abc")
    check("with them on, the right address is answered", status == 200 and "Mark deposit" in text, (status, text))
    check("and the press waits for the app", server.take_presses() == ["deposit"])
    check("once taken it is gone", server.take_presses() == [])
    check("the wrong key is not found, and presses nothing", get("/do/deposit?key=nope")[0] == 404
          and server.take_presses() == [])
    check("an unknown action is not found", get("/do/quit?key=abc")[0] == 404)
    for _ in range(DK.QUEUE_MAX + 5):
        server.press("rig1")
    check("a stuck button cannot pile up", len(server.take_presses()) == DK.QUEUE_MAX)
    check("the other pages still answer", get("/state.json")[0] == 200)
    request = urllib.request.Request("http://127.0.0.1:%d/do/deposit?key=abc" % port,
                                     headers={"Host": "example.com"})
    try:
        urllib.request.urlopen(request, timeout=5)
        refused = False
    except urllib.error.HTTPError as exc:
        refused = exc.code == 403
    check("a page under another name is refused", refused and server.take_presses() == [])
finally:
    server.stop()

print("\n-- the app --")
check("off as standard", APP.DEFAULT_SETTINGS.get("deck_buttons") is False)
check("no key until it is switched on", APP.DEFAULT_SETTINGS.get("deck_key") == "")
check("the switch has a tip that says nothing goes to the game",
      "game" in APP.SETTING_TIPS.get("deck_buttons", "").lower())
check("Settings has the switch", 'self._switch(body, "deck_buttons",' in source)
check("and a button that copies the addresses", "command=self.copy_deck_addresses" in source)
import supportbundle as SB  # noqa: E402
check("the key is left out of a support bundle", SB.is_secret_key("deck_key"))


class Events:
    def __init__(self):
        self.items = []

    def put(self, item):
        self.items.append(item)


class Server:
    def __init__(self):
        self.deck_key = ""
        self.waiting = ["deposit", "rig2"]

    def take_presses(self):
        out, self.waiting = self.waiting, []
        return out


class App:
    follow_deck = APP.EDSMT.follow_deck

    def __init__(self, settings):
        self.settings = settings
        self.hotkeys = type("H", (), {})()
        self.hotkeys.events = Events()
        self.saved = 0


saves = []
real_save = APP.save_settings
APP.save_settings = lambda settings: saves.append(dict(settings))
try:
    off = App({"deck_buttons": False, "deck_key": "abc"})
    server = Server()
    check("switched off, the server is given no key and presses are dropped",
          off.follow_deck(server) == 0 and server.deck_key == "" and off.hotkeys.events.items == [])
    on = App({"deck_buttons": True, "deck_key": ""})
    server = Server()
    count = on.follow_deck(server)
    check("switched on with no key yet, one is made and saved", len(on.settings["deck_key"]) >= 12
          and saves and saves[-1]["deck_key"] == on.settings["deck_key"], on.settings)
    check("the server is given it", server.deck_key == on.settings["deck_key"])
    check("and the presses go where the keys go, in order", count == 2
          and on.hotkeys.events.items == ["deposit", "rig2"], on.hotkeys.events.items)
finally:
    APP.save_settings = real_save
start = source.index("    def follow_stream(")
body = source[start:source.index("\n    def ", start + 10)]
check("the server runs for the buttons even with the OBS page off",
      'settings.get("stream_enabled") or settings.get("deck_buttons")' in body and "self.follow_deck(server)" in body)

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
