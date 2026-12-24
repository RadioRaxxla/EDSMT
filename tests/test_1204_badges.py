"""1.204: badges for the paired member page, sent only when switched on.

    python tests/test_1204_badges.py
"""
import os
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-badges-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

import badges as BD     # noqa: E402
import edsmt as APP     # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


def at(hour):
    """A journal stamp that is `hour` o'clock on this computer's clock."""
    local = time.mktime((2026, 6, 10, hour, 30, 0, 0, 0, -1))
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(local))


def row(mined="Rhodplumsite:20", credits="0", hour=14, kind="rhino"):
    return {"id": "r1", "kind": kind, "mined": mined, "credits": credits,
            "started": at(hour), "ended": at(hour), "body": "Sol A 1"}


print("\n-- what earns one --")
check("five first, by name", [BD.NAMES[k] for k in BD.ORDER[:5]] ==
      ["Heavy hauler", "Night rider", "Big payday", "High G", "Wingman"], BD.ORDER)
check("an ordinary run earns nothing", BD.earned([row()], row()) == [])
check("heavy hauler", BD.earned([row(mined="Iron:300;Copper:%d" % (BD.HAUL_T - 300))]) == ["heavy_hauler"])
check("night rider", BD.earned([row(hour=2)]) == ["night_rider"])
check("big payday", "big_payday" in BD.earned([row(credits=str(BD.PAYDAY_CR))]))
check("high g on the run just closed", BD.earned([], row(), gravity=BD.HIGH_G) == ["high_g"])
check("wingman", BD.earned([], row(), wing=True) == ["wingman"])
check("a run with nothing dug earns none", BD.earned([], row(mined=""), gravity=3.0, wing=True) == [])
check("a ship run is not a Rhino run", BD.earned([row(kind="ship", hour=2)]) == [])

print("\n-- the new ones, level by level --")


def find(n=1, **kw):
    return [dict({"cmdr": "CMDR Example", "system": "S%d" % i}, **kw) for i in range(n)]


def got(**kw):
    kw.setdefault("rows", [])
    return BD.earned(kw.pop("rows"), cmdr="example", **kw)


def runs(n=1, **kw):
    return [dict(row(mined="Iron:1"), id="r%d" % i, **kw) for i in range(n)]


def family(name, below, at_level, level=1):
    key = BD.keys_of(name, dict((f[0], f[2]) for f in BD.FAMILIES)[name])[level - 1]
    check("%s: %s at the level, not below it" % (name, key),
          key in got(**at_level) and key not in got(**below), got(**at_level))


family("rough_ride", {"deposits": find(4, terrain="Rough")}, {"deposits": find(5, terrain="Not drivable")})
family("volcanic", {"deposits": find(5, volcanism="None")}, {"deposits": find(5, volcanism="minor silicate magma volcanism")})
family("rich_seam", {"deposits": find(4, amount="High")}, {"deposits": find(5, amount="High")})
family("tonne_tally", {"rows": [row(mined="Iron:999")]}, {"rows": [row(mined="Iron:1000")]})
family("rhino_runs", {"rows": runs(9, closed=at(15))}, {"rows": runs(10, closed=at(15))})
family("long_shift", {"rows": runs(10, closed=at(15), paused="3600")},
       {"rows": runs(10, closed=at(15), paused="0")})
family("material_collector", {"rows": runs(), "extras": {"r0": {"materials": {"Iron": 49}}}},
       {"rows": runs(), "extras": {"r0": {"materials": {"Iron": 30, "Nickel": 20}}}})
family("full_spread", {"deposits": find(1, rigs_fit="6")}, {"deposits": find(1, rigs_fit="7")})
family("worked_again", {"deposits": find(1, cycles="2026-01-01=5;2026-02-01=6")},
       {"deposits": find(1, cycles="2026-01-01=5;2026-02-01=6;2026-03-01=7")})
family("crewed", {"rows": runs(), "extras": {"r0": {"wages": None}}},
       {"rows": runs(), "extras": {"r0": {"wages": 0}}})
family("profit", {"rows": runs(credits="10000000", cost="1")}, {"rows": runs(credits="10000000", cost="0")})
family("rank_climber", {"tally": {"rank": 49}}, {"tally": {"rank": 50}}, 2)
family("loyal", {"tally": {"pledged_s": 4 * BD.WEEK_S - 1}}, {"tally": {"pledged_s": 4 * BD.WEEK_S}})
family("jump_count", {"tally": {"jumps": 99}}, {"tally": {"jumps": 100}})
family("landings", {"tally": {"landings": 24}}, {"tally": {"landings": 25}})
family("surveyor", {"tally": {"scans": 49}}, {"tally": {"scans": 50}})
family("systems_with_a_find", {"deposits": find(1, system="Sol") * 9}, {"deposits": find(5)})
family("wing_joins", {"tally": {"wing_joins": 4}}, {"tally": {"wing_joins": 5}})
family("wreck", {"tally": {"wrecks": 0}}, {"tally": {"wrecks": 1}})
family("butterfingers", {"tally": {"ejects": 9}}, {"tally": {"ejects": 10}})
family("turncoat", {"tally": {"defects": 0}}, {"tally": {"defects": 1}})
check("somebody else's finds do not count", got(deposits=find(5, amount="High", cmdr="Other")) == [])
check("every level reached is sent", [n for n in got(tally={"jumps": 5000}) if n.startswith("jump")]
      == ["jump_count_1", "jump_count_2", "jump_count_3"])
old = row(hour=14)
old["closed"] = at(15)
check("an old run in a wing earns Wingman", "wingman" in got(rows=[old], tally={"wing": [[at(13), at(14)]]}))
check("not one outside it", "wingman" not in got(rows=[old], tally={"wing": [[at(11), at(12)]]}))
check("the run just closed is not counted twice",
      "rhino_runs_1" not in BD.earned(runs(9, closed=at(15)), runs(9, closed=at(15))[0]))
check("26 families, 21 of them new", len(BD.FAMILIES) == 26 and len(BD.ORDER) == len(set(BD.ORDER)) == 66,
      len(BD.ORDER))
shown = BD.listing(["night_rider", "jump_count_1", "jump_count_2", "profit_1"])
check("the list says what is earned and not", "Night rider: A Rhino session started between midnight and 05:00 - you have it"
      in shown and "Jump count: Jumps made (100 / 1000 / 5000) - you have I, II" in shown
      and "Wreck: SRVs destroyed (1 / 5 / 20) - not yet" in shown, shown)
check("never a credits figure", "100000000" not in shown and "Profit from your sessions, added up - you have I" in shown)

print("\n-- when it is sent --")
paired = {"badges_send": True, "portal_token": "x" * 30}
check("off as standard", APP.DEFAULT_SETTINGS.get("badges_send") is False)
check("not when off", BD.to_send(dict(paired, badges_send=False, badges_earned=["high_g"])) is None)
check("not when unpaired", BD.to_send({"badges_send": True, "badges_earned": ["high_g"]}) is None)
check("when on and paired", BD.to_send(dict(paired, badges_earned=["high_g"])) == ["high_g"])
check("not the same list twice", BD.to_send(dict(paired, badges_earned=["high_g"], badges_sent=["high_g"])) is None)
check("switched off after sending: an empty list, once",
      BD.to_send(dict(paired, badges_send=False, badges_earned=["high_g"], badges_sent=["high_g"])) == []
      and BD.to_send(dict(paired, badges_send=False, badges_earned=["high_g"], badges_sent=[])) is None)


class Queue:
    def __init__(self):
        self.jobs = []

    def submit(self, tag, job):
        self.jobs.append((tag, job))


import edonline as EDO  # noqa
client = EDO.CommunityClient.__new__(EDO.CommunityClient)
client.worker, client.base_url, client.token, client.enabled = Queue(), "https://api.example", "", True
client.install_key = ""
real, posted = EDO.post_json, []
EDO.post_json = lambda url, body, headers=None, **k: posted.append((url, body)) or {}
check("no grant, nothing sent", client.send_badges("Jay", "", ["high_g"]) is False and not client.worker.jobs)
check("sent with one", client.send_badges("Jay", "a.b", ["high_g"]) and client.worker.jobs[-1][0] == EDO.BADGES_TAG)
client.worker.jobs[-1][1]()
check("the name, the grant and the badges, and nothing else", posted == [
    ("https://api.example/v1/badges", {"cmdr": "Jay", "grant": "a.b", "badges": ["high_g"]})], posted)
check("a Discord code goes with the name", client.link_discord("Jay", "PWP4ZQMA"))
client.worker.jobs[-1][1]()
check("to its own address", posted[-1] == ("https://api.example/v1/discord/link", {"cmdr": "Jay", "code": "PWP4ZQMA"}),
      posted[-1])
check("not without a name", client.link_discord("", "PWP4ZQMA") is False)
EDO.post_json = real

print("\n-- the app --")


class Books:
    sessions = [row(hour=3)]


class Worker:
    jobs = []

    def submit(self, tag, job):
        self.jobs.append(tag)
        if tag == BD.COUNT_TAG:
            self.counted = job()


class Game:
    def body_profile(self, body=None):
        return {"gravity": 2.5 if body == "Sol A 1" else 0.1}


class Map:
    def __init__(self, app):
        self.app, self.codes = app, []

    def send_badges(self, *sent):
        return self.app.send_badges_to_map(*sent)

    def link_discord(self, cmdr, code):
        self.codes.append((cmdr, code))
        return True


class App:
    note_badges = APP.EDSMT.note_badges
    take_badges = APP.EDSMT.take_badges
    badge_books = APP.EDSMT.badge_books
    count_badges = APP.EDSMT.count_badges
    take_badge_count = APP.EDSMT.take_badge_count
    keep_badges = APP.EDSMT.keep_badges
    send_badges = APP.EDSMT.send_badges
    link_discord = APP.EDSMT.link_discord
    take_discord_link = APP.EDSMT.take_discord_link
    say_link = APP.EDSMT.say_link
    grant = "a.b"

    def __init__(self, settings):
        self.settings = settings
        self.earnings, self.game, self.worker = Books(), Game(), Worker()
        self.worker.jobs = []
        self.community, self.sent, self.said = Map(self), [], []

    def send_badges_to_map(self, cmdr, grant, names):
        if grant:
            self.sent.append((cmdr, names))
        return bool(grant)

    def perks_state(self):
        return {"grant": self.grant}

    def board_cmdr(self):
        return "Jay"

    def say(self, text, *_colour):
        self.said.append(text)

    def trouble(self, what, exc):
        raise exc

    def wing_roster(self):
        return ["A Friend"]

    def save_settings(self):
        pass


off = App({"badges_send": False, "portal_token": "x" * 30})
off.note_badges(row())
off.count_badges()
check("off: nothing worked out or sent", not off.worker.jobs and not off.settings.get("badges_earned"))
on = App(dict(paired))
on.note_badges(row(hour=3))
check("on: the journals are counted on the worker first", on.worker.jobs == [BD.COUNT_TAG], on.worker.jobs)
on.take_badge_count(True, '{"jumps": 100}')
GOT = ["night_rider", "high_g", "wingman", "jump_count_1"]
check("on: they are sent", on.sent == [("Jay", GOT)], on.sent)
check("and kept", on.settings["badges_earned"] == GOT, on.settings)
on.take_badges(False)
check("not reached: sent again another time", BD.to_send(on.settings) == GOT)
on.take_badges(True)
check("taken: not sent again", BD.to_send(on.settings) is None and on.send_badges() is False and len(on.sent) == 1)
on.settings["badges_send"] = False
on.send_badges()
on.take_badges(True)
check("switched off: taken down, once", on.sent[-1] == ("Jay", []) and on.send_badges() is False, on.sent)
wait = App(dict(paired, badges_earned=["high_g"]))
wait.grant = ""
check("no grant yet: it waits", wait.send_badges() is False and not wait.sent)
wait.grant = "a.b"
check("and goes with the next one", wait.send_badges() and wait.sent == [("Jay", ["high_g"])])

print("\n-- linking Discord --")
check("a code that cannot be right is not sent", on.link_discord("PWP4") is False and not on.community.codes)
check("one that can is, as Discord gave it", on.link_discord("pwp4-zqma") and on.community.codes == [("Jay", "PWP4ZQMA")])
on.take_discord_link(True, "{}")
check("linked is said", "count as yours" in on.said[-1], on.said)
on.take_discord_link(False, "HTTP 404 from api.example")
check("a wrong code is said", "wrong or has run out" in on.said[-1], on.said)
on.take_discord_link(False, "no connection")
check("no connection is not called a wrong code", "try again" in on.said[-1] and "wrong" not in on.said[-1], on.said)

with open(os.path.join(REPO, "edsmt.py"), encoding="utf-8") as handle:
    source = handle.read()
check("a closed session notes them", "self.note_badges(row)" in source)
check("a new grant sends what was waiting", source.count("self.send_badges()") >= 3)
check("the Discord box is there only when the map offers it", 'offers("discord_link")' in source)
check("the answer is taken", "tag == EDO.BADGES_TAG" in source and "tag == EDO.DISCORD_LINK_TAG" in source and "tag == BD.COUNT_TAG" in source)
check("switching it on counts the old journals", "not before.get(BD.SWITCH)" in source)
bad = App(dict(paired))
bad.note_badges(row(hour=3))
bad.take_badge_count(False, "no such folder")
check("a count that failed still sends the books' badges", bool(bad.sent), bad.worker.jobs)
check("Settings has the switch with a tip", '"badges_send"' in source and "badges_send" in APP.SETTING_TIPS)

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
