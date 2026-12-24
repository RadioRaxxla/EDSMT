"""1.204: crew credit, wired into the app - behind its switch, off to start
with; nothing sent while it is off; counted only while live and mining; one
plain line when the community map has no place for it yet. Nothing here uses
the network.

    python tests/test_1204_crewwire.py
"""
import calendar
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-crewwire-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

import crewcredit as CC   # noqa: E402
import edonline as EDO    # noqa: E402
import edsmt as APP       # noqa: E402

APP.DATA_DIR = TMP        # nothing here touches the real data folder

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


print("== the setting ==")
check("off to start with", APP.DEFAULT_SETTINGS.get(CC.SETTING) is False)
tipped = APP.SETTING_TIPS.get(CC.SETTING, "")
check("its tip says what goes and what never does",
      tipped.startswith("Off unless you switch it on") and "never a viewer's name" in tipped
      and "live" in tipped, tipped)
check("it is a streamer setting", APP.is_streamer_setting(CC.SETTING))
with open(os.path.join(REPO, "edsmt.py"), encoding="utf-8") as handle:
    source = handle.read()
check("a switch for it in Settings", "self._switch(body, CC.SETTING," in source)
with open(os.path.join(REPO, "CHANGELOG.md"), encoding="utf-8") as handle:
    check("in the changelog", "Crew credit for streamers" in handle.read())
with open(os.path.join(REPO, "docs", "GUIDE.md"), encoding="utf-8") as handle:
    check("in the guide", "**Crew credit.**" in handle.read())

print("== what the community client sends ==")


class Worker:
    def __init__(self):
        self.jobs = []

    def submit(self, tag, job):
        self.jobs.append((tag, job))


posted = []
keep = EDO.post_json
EDO.post_json = lambda url, payload, **kw: (posted.append((url, payload)), {"ok": True})[1]
try:
    client = EDO.CommunityClient.__new__(EDO.CommunityClient)
    client.worker, client.base_url = Worker(), "https://map.invalid"
    client._headers = lambda: {}
    type(client).ready = property(lambda self: True)
    FIGURES = {"week": "2026-W52", "login": "jay_live", "sessions": 1,
               "crew": {"followers": 2, "subs": 0, "raids": 1}}
    check("figures are queued under their own tag",
          client.send_crew("Jay", FIGURES) and client.worker.jobs[-1][0] == EDO.CREW_TAG == "crew")
    client.worker.jobs[-1][1]()
    check("to the crew page, the commander and the figures and nothing else",
          posted[-1] == ("https://map.invalid/v1/crew", {"cmdr": "Jay", "figures": FIGURES}), posted[-1])
    client.send_crew("Jay", None)
    client.worker.jobs[-1][1]()
    check("None takes them down", posted[-1][1] == {"cmdr": "Jay", "figures": None}, posted[-1])
    check("nothing without a commander", client.send_crew("", FIGURES) is False and len(posted) == 2)
finally:
    EDO.post_json = keep
    del type(client).ready

print("== in the app ==")


class Community:
    def __init__(self):
        self.sent = []

    def send_crew(self, cmdr, figures):
        self.sent.append((cmdr, figures))
        return True


class Watcher:
    cmdr = "Jay"


class Tokens:
    login = "jay_live"


class Hub:
    client = Tokens()


class Stand:
    crew = APP.EDSMT.crew
    follow_crew = APP.EDSMT.follow_crew
    take_crew = APP.EDSMT.take_crew
    twitch_alert = APP.EDSMT.twitch_alert
    alert_queue = APP.EDSMT.alert_queue

    def __init__(self, **settings):
        self.settings = dict(settings)
        self.community, self.watcher, self._twitch = Community(), Watcher(), Hub()
        self.running, self.said, self.troubles = True, [], []

    def card_session(self, now=None):
        return ({"started": "2026-12-21T12:00:00Z"}, True) if self.running else (None, False)

    def say(self, text, colour=None):
        self.said.append(text)

    def trouble(self, what, exc):
        self.troubles.append((what, repr(exc)))

    def hide_names(self, text, now=None):
        return text

    def say_alerts(self):
        pass


T = float(calendar.timegm((2026, 12, 21, 12, 0, 0)))     # a Monday
FILE = os.path.join(APP.DATA_DIR, CC.FILE)
off = Stand()
check("switched off: nothing made, counted, written or sent",
      off.follow_crew(T) == "" and getattr(off, "_crew", None) is None
      and not off.community.sent and not os.path.exists(FILE))
off.twitch_alert("channel.follow", {"user_name": "Bea"})
check("and an event changes nothing", getattr(off, "_crew", None) is None and not os.path.exists(FILE))

on = Stand(**{CC.SETTING: True})
check("switched on but not live: nothing sent",
      on.follow_crew(T) == "" and not on.community.sent)
on._crew_live = True
check("asked again inside five seconds: nothing done", on.follow_crew(T + 1) == "")
check("live and mining: the session is counted and the figures go to the map",
      on.follow_crew(T + 10) == "sent" and on.community.sent[-1][0] == "Jay"
      and on.community.sent[-1][1]["login"] == "jay_live"
      and on.community.sent[-1][1]["sessions"] == 1, on.community.sent)
on.twitch_alert("channel.follow", {"user_name": "Bea_Q"}, now=T + 11)
on.twitch_alert("channel.subscription.gift", {"user_name": "Dee", "total": 3}, now=T + 12)
on.twitch_alert("channel.raid", {"from_broadcaster_user_name": "Gil", "viewers": 40}, now=T + 13)
on.twitch_alert("channel.cheer", {"user_name": "Fen", "bits": 100}, now=T + 14)
on.follow_crew(T + 20)
check("events are counted with every alert switch off",
      on.crew().ledger.week(T) == {"followers": 1, "subs": 3, "raids": 1, "sessions": 1},
      on.crew().ledger.week(T))
with open(FILE, encoding="utf-8") as handle:
    kept = handle.read()
check("the file holds numbers and no name",
      not any(name in kept for name in ("Bea", "Dee", "Gil", "Fen", "Jay", "jay_live")), kept)
on.running = False
on.follow_crew(T + 30)
on.twitch_alert("channel.follow", {"user_name": "Hal"}, now=T + 31)
check("no session running: an event does not count", on.crew().ledger.week(T)["followers"] == 1)
on.running = True
check("sent again after the gap, with the new counts",
      on.follow_crew(T + 10 + CC.SEND_EVERY_S) == "sent"
      and on.community.sent[-1][1]["crew"] == {"followers": 1, "subs": 3, "raids": 1},
      on.community.sent[-1])
check("no trouble on the way", not on.troubles, on.troubles)

print("== a map with no place for it yet ==")
on.take_crew(True, "{}")
on.take_crew(False, "the map is having trouble at its end (HTTP 503) - try again in a few minutes.")
check("fine or passing trouble says nothing", not on.said, on.said)
on.take_crew(False, "the map replied HTTP 404.")
on.take_crew(False, "the map replied HTTP 404.")
check("a missing page is said once, in plain words", on.said == [CC.MISSING], on.said)
count = len(on.community.sent)
on.twitch_alert("channel.follow", {"user_name": "Ivy"}, now=T + 40)
check("and nothing more is sent",
      on.follow_crew(T + 10 + 3 * CC.SEND_EVERY_S) == "" and len(on.community.sent) == count)

print("== switched off again ==")
again = Stand(**{CC.SETTING: True})
again._crew_live = True
again.follow_crew(T + 10)
again.settings[CC.SETTING] = False
check("the counts go, the file goes, and the figures are taken down once",
      again.follow_crew(T + 20) == "cleared" and again.community.sent[-1] == ("Jay", None)
      and not os.path.exists(FILE) and again.follow_crew(T + 30) == ""
      and again.community.sent.count(("Jay", None)) == 1, again.community.sent)

print("== the rules ==")
check("the live check is made off the window's thread",
      "self._crew_live = bool(crew_on and hub.client.signed_in and hub.is_live())" in source)
check("its answer is taken apart from the others", "if tag == EDO.CREW_TAG:" in source)
check("named in the test list",
      "test_1204_crewwire.py" in open(os.path.join(HERE, "run_all.py"), encoding="utf-8").read())

print("\nFAILURES: %d" % len(fails))
raise SystemExit(1 if fails else 0)
