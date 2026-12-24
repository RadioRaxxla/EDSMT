"""1.204: what never leaves the PC, and what is shown only when switched on.

The Frontier ID, the credit balance, carrier finance and game chat are never
sent: the strip, every sending path's source, and what Inara is really sent.
Powerplay rank and merits go to the leaderboard only when switched on.

    python tests/test_1204_sharerules.py
"""
import ast
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-sharerules-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

import sharerules as SR   # noqa: E402
import edonline as EDO    # noqa: E402
import squadshare as SQ   # noqa: E402
import edsmt as APP       # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


def read(name):
    with open(os.path.join(REPO, name), encoding="utf-8") as handle:
        return handle.read()


print("\n-- the strip --")
dirty = {
    "cmdr": "Ace", "FID": "F1", "Credits": 5, "Loan": 1,
    "header": {"commanderFrontierID": "F1", "commander_frontier_id": "F1", "commanderName": "Ace"},
    "events": [{"event": "ReceiveText", "Channel": "squadron", "Message": "hello"},
               {"event": "SendText", "Message": "hi"},
               {"event": "CarrierStats", "Finance": {"CarrierBalance": 9}, "Callsign": "A1",
                "rows": ({"balance": 3, "credits_per_hour": 7},)}],
}
before = json.dumps(dirty, sort_keys=True)
clean = SR.strip(dirty)
check("forbidden keys go at every depth, the rest stays",
      clean == {"cmdr": "Ace", "header": {"commanderName": "Ace"},
                "events": [{"event": "CarrierStats", "Callsign": "A1",
                            "rows": [{"credits_per_hour": 7}]}]}, clean)
check("what was handed in is not changed", json.dumps(dirty, sort_keys=True) == before)
check("a chat event on its own comes out empty", SR.strip({"event": "ReceiveText", "Message": "x"}) == {})
check("a deposit envelope's message is not chat",
      SR.strip({"message": {"deposits": []}}) == {"message": {"deposits": []}})
check("plain values pass", SR.strip("Credits") == "Credits" and SR.strip(3) == 3 and SR.strip(None) is None)

print("\n-- every sending path's source --")
# Whole modules that build something that leaves the PC.
MODULES = ("streampc.py", "badges.py", "board.py", "crashreport.py", "crowd.py", "eddnsend.py", "edonline.py",
           "headsetnote.py", "nowstatus.py", "pairing.py", "perks.py", "richpresence.py",
           "squadshare.py", "streamout.py", "supportbundle.py", "tonnesleft.py", "twitchlink.py",
           "webhooks.py", "weekcard.py", "wingmates.py", "wingtotals.py")
# And the builders that live in the window's module.
IN_APP = ("galactic_position", "share_row", "rig_layout", "wing_beat", "wing_auto_beat",
          "_wing_survey_beat", "_wing_tonnes_beat", "squad_sweep", "follow_now", "twitch_find",
          "discord_job", "discord_edit_job", "discord_summary", "discord_extras")


def put_in(tree):
    """(key, line) for every name a piece of source puts in a dict: a key of
    a literal, a keyword of dict() or update(), an item assigned to; and, for
    squadshare's lists of wanted fields, every name in a tuple."""
    for node in ast.walk(tree):
        found = []
        if isinstance(node, ast.Dict):
            found = [k.value for k in node.keys if isinstance(k, ast.Constant)]
        elif isinstance(node, ast.Call):
            called = getattr(node.func, "id", getattr(node.func, "attr", ""))
            if called in ("dict", "update"):
                found = [k.arg for k in node.keywords if k.arg]
        elif isinstance(node, ast.Subscript) and isinstance(node.ctx, ast.Store):
            if isinstance(node.slice, ast.Constant):
                found = [node.slice.value]
        elif isinstance(node, ast.Tuple):
            found = [e.value for e in node.elts if isinstance(e, ast.Constant)]
        for name in found:
            if isinstance(name, str):
                yield name, node.lineno


def forbidden(tree):
    return [(name, line) for name, line in put_in(tree) if SR.never(name)]


check("the check does see one", forbidden(ast.parse("x = {'FID': 1}"))
      and forbidden(ast.parse("x['Credits'] = 1")) and forbidden(ast.parse("dict(a, balance=1)")))
# A function that only adds up figures for this PC's own screen.
ON_SCREEN = {"wingtotals.py": ("totals",)}
for name in MODULES:
    tree = ast.parse(read(name))
    for node in ast.walk(tree):
        body = getattr(node, "body", None)
        if isinstance(body, list):
            node.body = [child for child in body
                         if getattr(child, "name", "") not in ON_SCREEN.get(name, ())]
    bad = forbidden(tree)
    check("%s puts no forbidden name in a payload" % name, not bad, bad)
app_tree = ast.parse(read("edsmt.py"))
builders = {node.name: node for node in ast.walk(app_tree)
            if isinstance(node, ast.FunctionDef) and node.name in IN_APP}
check("every builder named here is still there", set(builders) == set(IN_APP), set(IN_APP) - set(builders))
for name, node in sorted(builders.items()):
    bad = forbidden(node)
    check("edsmt.%s puts no forbidden name in a payload" % name, not bad, bad)

# A new module that opens a connection has to be named above.
KNOWN = set(MODULES) | {"certstore.py", "edsmt.py", "redirects.py", "wsclient.py"}
opens = ("urlopen(", "post_json(", "post_bytes(", "post_multipart(", "create_connection(",
         "socket.socket", "HTTPSConnection(")
missed = [name for name in sorted(os.listdir(REPO)) if name.endswith(".py") and name not in KNOWN
          and any(mark in read(name) for mark in opens)]
check("no other module sends anything", not missed, missed)

print("\n-- what Inara is sent --")
posted = []


class Now:
    def submit(self, _tag, job):
        job()


real_post = EDO.post_json
EDO.post_json = lambda url, payload, **kw: posted.append(payload) or {"header": {"eventStatus": 200}}
try:
    inara = EDO.InaraClient(Now())
    inara.configure("key", True)
    inara.set_commander("Ace", "F9876543")
    inara.travel_location("Sol")
    inara.flush(force=True)
    inara.verify()
finally:
    EDO.post_json = real_post
check("both sends went", len(posted) == 2, len(posted))
check("neither carries the Frontier ID", posted and "F9876543" not in json.dumps(posted), posted)
check("the commander's name still goes",
      all(p["header"]["commanderName"] == "Ace" for p in posted), posted)

print("\n-- what the squadron box holds --")
stats = SQ.pick({"timestamp": "2026-10-28T02:21:10Z", "event": "CarrierStats", "CarrierID": 1,
                 "Finance": {"CarrierBalance": 123456789}})
check("carrier finance never gets into it", stats and SR.strip(stats) == stats, stats)
check("the share is off to start with", APP.DEFAULT_SETTINGS["squadron_share"] is False)

print("\n-- Powerplay rank and merits on the leaderboard --")
check("off to start with", APP.DEFAULT_SETTINGS.get("leaderboard_powerplay") is False)
check("it has a tip", "Powerplay" in APP.SETTING_TIPS.get("leaderboard_powerplay", ""))
check("Settings has its switch", 'self._switch(body, "leaderboard_powerplay",' in read("edsmt.py"))


class Watcher:
    cmdr, power, power_rank, power_merits = "Ace", "Li Yong-Rui", 41, 2100000


class Board:
    def __init__(self):
        self.sent = []

    def report_merits(self, report, tag=""):
        self.sent.append(report)
        return True

    def report_standing(self, report, tag=""):
        self.sent.append(report)
        return True


class App:
    board_merits = APP.EDSMT.board_merits
    keep_standing = APP.EDSMT.keep_standing
    hide_standing = APP.EDSMT.hide_standing
    note_powerplay_shown = APP.EDSMT.note_powerplay_shown

    def __init__(self, **settings):
        self.settings = dict(APP.DEFAULT_SETTINGS, **settings)
        self.community, self.watcher = Board(), Watcher()

    def board_cmdr(self):
        return "Ace"


paid = {"event": "PowerplayMerits", "merits": 800, "when": "2026-10-22T09:00:00Z"}
app = App()
check("as standard neither is sent",
      not app.board_merits(paid) and not app.keep_standing() and not app.community.sent, app.community.sent)
app = App(leaderboard_powerplay=True)
check("switched on, both are", app.board_merits(paid) and app.keep_standing()
      and len(app.community.sent) == 2, app.community.sent)
app = App(leaderboard_powerplay=True, leaderboard_optin=False)
check("and not after Leave", not app.board_merits(paid) and not app.keep_standing(), app.community.sent)

print("\n-- a copy that had been sending is told once --")
APP.DATA_DIR = os.path.join(TMP, "notice")
os.makedirs(APP.DATA_DIR)
APP.SETTINGS_FILE = os.path.join(APP.DATA_DIR, "settings.json")


def told(saved, power="Li Yong-Rui"):
    """The lines start-up has to say for this settings file and this pledge."""
    for name, data in (("settings.json", saved),
                       ("powerplay.json", {"me": {"power": power, "rank": 41, "merits": 5}})):
        with open(os.path.join(APP.DATA_DIR, name), "w", encoding="utf-8") as handle:
            json.dump(data, handle)
    del APP.SETTINGS_NOTICE[:]
    APP.load_settings()
    return [line for line in APP.SETTINGS_NOTICE if "leaderboard" in line]


old = {"welcome_seen_version": "1.203", "sonar_reset_1202": True}
lines = told(old)
check("an older file of a pledged commander: one line, saying where", len(lines) == 1
      and "now off" in lines[0] and "Settings > Sharing" in lines[0], lines)
check("not for one who was never pledged", told(old, power="") == [])
check("not for one who had pressed Leave", told(dict(old, leaderboard_optin=False)) == [])
check("not for a file that already has the switch",
      told(dict(old, leaderboard_powerplay=False)) == [])
check("not on a new install", told({}) == [])
told(old)
APP.save_settings(APP.load_settings())
del APP.SETTINGS_NOTICE[:]
APP.load_settings()
check("once it has been saved it is not said again", APP.SETTINGS_NOTICE == [], APP.SETTINGS_NOTICE)

short = [alias.asname for node in ast.parse(read("edsmt.py")).body if isinstance(node, ast.Import)
         for alias in node.names if alias.asname]
check("no short module name in the window's module means two modules",
      len(short) == len(set(short)), sorted({s for s in short if short.count(s) > 1}))

print("\n-- the build names the module --")
for spec in ("EDSMT.spec", "EDSMT-onefile.spec"):
    check(spec, '"sharerules"' in read(os.path.join("build", spec)))

print("\n-- switched off, the board is asked to stop showing it --")


class HidingApp(App):
    take_board = APP.EDSMT.take_board


class HidingBoard(Board):
    def hide_standing(self, cmdr, tag=""):
        self.sent.append(("off", cmdr))
        return True


def hiding(**settings):
    app = HidingApp(**settings)
    app.community = HidingBoard()
    return app


app = hiding(leaderboard_powerplay=True)
app.keep_standing()
check("a standing sent is remembered", app.settings["powerplay_shown"] == ["Ace"], app.settings["powerplay_shown"])
app.settings["leaderboard_powerplay"] = False
app.community.sent.clear()
app.keep_standing()
app.keep_standing()
check("off: asked once", app.community.sent == [("off", "Ace")], app.community.sent)
app.take_board(APP.LB_HIDE_TAG, False, "404")
check("no answer yet: still remembered, for the next session", app.settings["powerplay_shown"] == ["Ace"])
app.take_board(APP.LB_HIDE_TAG, True, json.dumps({"ok": True, "cmdr": "ace"}))
check("answered: forgotten", app.settings["powerplay_shown"] == [], app.settings["powerplay_shown"])
app = hiding()
app.keep_standing()
check("one who never shared is never asked about", app.community.sent == [], app.community.sent)
told(old)
check("a copy that had been sending asks for whoever plays next",
      APP.load_settings()["powerplay_shown"] == ["*"] and SR.to_hide(["*"], "Ace") == ["Ace"]
      and SR.to_hide(["*"], "") == [] and SR.hidden(["*", "Ace"], "Ace") == [])

print("\n-- your own carrier's prices --")
check("the game's own-carrier events name it", SR.own_carrier(
      {"event": "CarrierStats", "CarrierID": 3700000001}) == "3700000001")
check("riding a carrier's jump does not", SR.own_carrier({"event": "CarrierJump", "MarketID": 3700000002}) == "")


class Market:
    at_own_carrier = APP.EDSMT.at_own_carrier

    def __init__(self, seen, kept=()):
        self.settings = dict(APP.DEFAULT_SETTINGS, own_carriers=list(kept))
        self.watcher = type("W", (), {})()
        self.watcher.own_carriers = set(seen)


app = Market({"3700000001"})
check("aboard your own: not shared", app.at_own_carrier({"market_id": 3700000001}))
check("another commander's, or a station: shared", not app.at_own_carrier({"market_id": 3700000002})
      and not app.at_own_carrier({"market_id": None}))
check("known next time before the game says so", Market((), app.settings["own_carriers"]).at_own_carrier(
      {"market_id": 3700000001}))
check("the send asks first", "not self.at_own_carrier(market)" in read("edsmt.py"))
JR = os.path.join(TMP, "journals")
os.makedirs(JR)
with open(os.path.join(JR, "Journal.2026-12-22T100000.01.log"), "w", encoding="utf-8") as handle:
    for row in ({"event": "Fileheader", "part": 1, "gameversion": "4.4.1.1"},
                {"event": "Commander", "Name": "Ace", "FID": "F1"},
                {"event": "CarrierLocation", "CarrierID": 3700000001, "StarSystem": "Sol"}):
        handle.write(json.dumps(dict(row, timestamp="2026-12-22T10:00:00Z")) + "\n")
import journal   # noqa: E402
watcher = journal.JournalWatcher(JR)
for _ in range(3):
    watcher.poll()
check("read from the journal", watcher.own_carriers == {"3700000001"}, watcher.own_carriers)
import supportbundle as SB   # noqa: E402
check("never in a support bundle", SB.is_secret_key("own_carriers"))

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
