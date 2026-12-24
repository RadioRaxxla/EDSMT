"""1.204: Twitch markers, clips and posts for a record, a lost rig and the end
of a session; the question put to viewers as a prediction or a poll, started
and settled only by a press; the stream category. Against a fake Twitch;
nothing here touches the network.

    python tests/test_1204_twitchmoments.py
"""
import json
import os
import sys
import tempfile
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-twitchmoments-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

import deckbuttons as DK  # noqa: E402
import inputdev as IND    # noqa: E402
import records as REC     # noqa: E402
import survey as SV       # noqa: E402
import twitchlink as TW   # noqa: E402
import edsmt as APP       # noqa: E402

APP.DATA_DIR = TMP
fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


ALL = ("channel:manage:broadcast", "clips:edit", "user:write:chat",
       "channel:manage:predictions", "channel:manage:polls")


class Fake:
    """Twitch, as its pages describe it."""

    def __init__(self):
        self.calls, self.live, self.refuse = [], True, {}
        self.held = {"/helix/predictions": [], "/helix/polls": []}
        self.games = [{"id": "111", "name": "Elite Dangerous: Arena"}, {"id": "222", "name": "Elite Dangerous"}]

    def request(self, method, url, headers=None, body=None, timeout=15):
        path = urllib.parse.urlparse(url).path
        js = json.loads(body) if body else {}
        self.calls.append((method, path, js, url))
        if (method, path) in self.refuse:
            return self.refuse[(method, path)], "{}"
        if path == "/helix/streams":
            return 200, json.dumps({"data": [{"type": "live"}] if self.live else []})
        if path == "/helix/streams/markers":
            return 200, json.dumps({"data": [{"id": "m"}]})
        if path == "/helix/clips":
            return 202, json.dumps({"data": [{"id": "c", "edit_url": "https://clips.example/c"}]})
        if path == "/helix/chat/messages":
            return 200, json.dumps({"data": [{"is_sent": True}]})
        if path == "/helix/games":
            return 200, json.dumps({"data": self.games})
        if path == "/helix/channels":
            return 204, ""
        if path in self.held:
            if method == "GET":
                return 200, json.dumps({"data": self.held[path]})
            if method == "POST":
                parts = "outcomes" if path.endswith("predictions") else "choices"
                row = {"id": "q1", "title": js["title"], "status": "ACTIVE",
                       parts: [{"id": "o%d" % n, "title": o["title"]} for n, o in enumerate(js[parts])]}
                self.held[path].insert(0, row)
                return 200, json.dumps({"data": [row]})
            for row in self.held[path]:
                row["status"] = js["status"]
            return 200, json.dumps({"data": self.held[path]})
        return 404, "{}"

    def of(self, method, path):
        return [c for c in self.calls if c[:2] == (method, "/helix" + path)]


class Clock:
    t = 100000.0

    def __call__(self):
        return self.t


def fresh(settings, fake=None, scopes=ALL):
    fake, clock = fake or Fake(), Clock()
    store = TW.TokenStore(tempfile.mkdtemp(dir=TMP))
    store.save({"access_token": "ACC", "refresh_token": "REF", "scopes": list(scopes),
                "user_id": "42", "login": "cmdr_x"})
    client = TW.Client(TW.CLIENT_ID, store, fake, clock=clock)
    box = dict(APP.DEFAULT_SETTINGS, **settings)
    return TW.Hub(lambda: box, client, clock=clock, ledger=TW.SubLedger()), fake, clock


def stamp(minutes, day=20):
    return "2026-12-%02dT%02d:%02d:00Z" % (day, 10 + minutes // 60, minutes % 60)


def row(day=20, minutes=60, tonnes=0, aboard=None, credits=0, closed=True):
    return {"kind": "rhino", "system": "Sol", "body": "Mercury", "started": stamp(0, day), "ended": stamp(minutes, day),
            "mined": SV.pack_counts({"Painite": tonnes}),
            "transferred": SV.pack_counts({"Painite": tonnes if aboard is None else aboard}),
            "credits": credits, "closed": stamp(minutes, day) if closed else ""}


print("-- records as they are passed --")
check("the test's rows read as the app's do", SV.unpack_counts(row(tonnes=7)["mined"]) == {"Painite": 7},
      SV.unpack_counts(row(tonnes=7)["mined"]))
old = [row(day=18, tonnes=100, credits=1000000)]
watch = REC.Watch()
now = row(minutes=5, tonnes=20, closed=False)
check("a session first seen says nothing", watch.step(old + [now], now, True) == ([], False))
now = row(minutes=30, tonnes=99, closed=False)
check("short of the record: nothing", watch.step(old + [now], now, True) == ([], False))
now = row(minutes=30, tonnes=101, aboard=0, closed=False)
check("still in the Rhino: not counted yet", watch.step(old + [now], now, True) == ([], False))
now = row(minutes=30, tonnes=101, closed=False)
told, ended = watch.step(old + [now], now, True)
check("the tonne that passes it is a record", told == ["most tonnes in a session, 101 t"] and not ended, told)
now = row(minutes=40, tonnes=150, closed=False)
check("said once a session", watch.step(old + [now], now, True) == ([], False))
now = row(minutes=50, tonnes=150)
check("the end is told once", watch.step(old + [now], now, False) == ([], True)
      and watch.step(old + [now], now, False) == ([], False))
now = row(minutes=50, tonnes=150, credits=2000000)
told, _ = watch.step(old + [now], now, False)
check("sold after the session closed: the credits records", told == [
    "best session, 2,000,000 cr", "best credits an hour, 2,400,000 cr"], told)
check("no place in any of it", "Sol" not in " ".join(told) and "Mercury" not in " ".join(told))
watch = REC.Watch()
now = row(minutes=30, tonnes=130, closed=False)
watch.step(old + [now], now, True)
now = row(minutes=31, tonnes=131, closed=False)
check("EDSMT started after the record was passed: not said again", watch.step(old + [now], now, True) == ([], False))
watch = REC.Watch()
now = row(minutes=11, tonnes=1, closed=False)
watch.step([now], now, True)
now = row(minutes=30, tonnes=300, closed=False)
check("a first session has no record to beat", watch.step([now], now, True) == ([], False))
now = row(minutes=30, tonnes=300)
watch = REC.Watch()
check("one already over when EDSMT starts has not just ended", watch.step([now], now, False) == ([], False))
check("nothing to go by is not an error", REC.Watch().step(None, None, False) == ([], False))

print("\n-- what goes to Twitch --")
hub, fake, clock = fresh({})
check("all off: nothing is asked or sent", hub.on_moment(("record", "end"), "x", "C", ["r"]) == [] and not fake.calls)
hub, fake, clock = fresh({"twitch_mark_rig": True})
check("a lost rig is marked", hub.on_moment(("rig",), "Rig 3 lost")[0]["ok"]
      and fake.of("POST", "/streams/markers")[0][2]["description"] == "Rig 3 lost")
check("the record's and the end's switches are off", hub.on_moment(("record", "end"), "x", "C", ["r"]) == [])
clock.t += 5
check("one marker in 30 seconds", hub.on_moment(("rig",), "Rig 4 lost") == [])
clock.t += 30
check("then another", len(hub.on_moment(("rig",), "Rig 5 lost")) == 1)
hub, fake, clock = fresh({"twitch_mark_record": True, "twitch_mark_end": True, "twitch_clip_record": True,
                          "twitch_announce": True})
out = hub.on_moment(("record", "end"), "Session ended, 150 t mined. Record: x", "Jameson", ["most tonnes in a session, 150 t"])
check("a record at the end: one marker, one clip, one post", [r["what"] for r in out]
      == ["Stream marker", "Clip", "Chat post"] and all(r["ok"] for r in out), out)
check("the post names the commander and the record", fake.of("POST", "/chat/messages")[0][2]["message"]
      == "CMDR Jameson: a new record - most tonnes in a session, 150 t", fake.of("POST", "/chat/messages")[0][2])
hub, fake, clock = fresh({"twitch_mark_record": True, "twitch_clip_record": True, "twitch_announce": True})
fake.live = False
check("not live: nothing is sent and nothing is said", hub.on_moment(("record",), "x", "C", ["r"]) == []
      and not [c for c in fake.calls if c[0] != "GET"], fake.calls)

print("\n-- the question --")
check("the goal while it is ahead", TW.ask_target(500, 120, 90) == 500)
check("past the goal: an hour at this rate, in tens", TW.ask_target(100, 120, 91) == 220, TW.ask_target(100, 120, 91))
check("no goal and no rate: nothing to ask", TW.ask_target(0, 120, 0) == 0)
check("it fits Twitch's limit at the biggest goal", len(TW.question(100000)) <= 45, len(TW.question(100000)))
check("EDSMT knows its own question", TW.our_question(TW.question(1500)) and not TW.our_question("Will I win?"))
asked = {"session": "s", "target": 500, "until": 1000.0}
check("open while it can still go either way", TW.answer_now(asked, "s", 400, 900) is None)
check("no once the hour is up", TW.answer_now(asked, "s", 400, 1001) == TW.NO)
check("reaching it late is still no", TW.answer_now(asked, "s", 600, 1001) == TW.NO)
check("yes when it gets there", TW.answer_now(asked, "s", 500, 950) == TW.YES)
check("and still yes when settled later", TW.answer_now(asked, "s", 510, 5000) == TW.YES)
check("another session answers nothing", TW.answer_now(asked, "other", 900, 950) is None)

print("\n-- predictions --")
hub, fake, clock = fresh({"twitch_predictions": True})
words = TW.question(500)
check("one is started", hub.start_prediction(words, (TW.YES, TW.NO))["ok"]
      and fake.of("POST", "/predictions")[0][2]["title"] == words)
check("a winner that is not an answer changes nothing", hub.end_prediction("Maybe")["ok"] is False
      and not fake.of("PATCH", "/predictions"))
check("settled as No", hub.end_prediction(TW.NO)["ok"]
      and fake.of("PATCH", "/predictions")[0][2]["winning_outcome_id"] == "o1", fake.calls[-1])
held = Fake()
held.held["/helix/predictions"] = [{"id": "other", "title": "Will I crash?", "status": "ACTIVE", "outcomes": []}]
hub, fake, clock = fresh({"twitch_predictions": True}, held)
check("somebody else's prediction is never touched", hub.end_prediction(None)["ok"] is False
      and not fake.of("PATCH", "/predictions"))
held.held["/helix/predictions"].append({"id": "ours", "title": words, "status": "LOCKED", "outcomes": [
    {"id": "y", "title": "Yes"}, {"id": "n", "title": "No"}]})
check("EDSMT's own is found again after a restart", hub.end_prediction(TW.YES)["ok"]
      and fake.of("PATCH", "/predictions")[0][2]["id"] == "ours"
      and fake.of("PATCH", "/predictions")[0][2]["winning_outcome_id"] == "y")
hub, fake, clock = fresh({"twitch_predictions": True})
fake.refuse[("POST", "/helix/predictions")] = 400
check("refused: said in words", "channel points" in hub.start_prediction(words, ("Yes", "No"))["detail"])

print("\n-- polls --")
hub, fake, clock = fresh({"twitch_polls": True})
sent = hub.start_poll(words, (TW.YES, TW.NO))
body = fake.of("POST", "/polls")[0][2]
check("a poll as Twitch asks for it", sent["ok"] and body == {
    "broadcaster_id": "42", "title": words, "choices": [{"title": "Yes"}, {"title": "No"}], "duration": 120}, body)
check("ended early, still shown", hub.end_poll()["ok"] and fake.of("PATCH", "/polls")[0][2]
      == {"broadcaster_id": "42", "id": "q1", "status": "TERMINATED"}, fake.calls[-1])
check("with none running it says so", hub.end_poll()["ok"] is False)
fake.refuse[("POST", "/helix/polls")] = 403
check("not an affiliate: said in words", "affiliate" in hub.start_poll(words, ("Yes", "No"))["detail"])
check("off: nothing", fresh({})[0].start_poll(words, ("Yes", "No")) is None)
hub, fake, clock = fresh({"twitch_polls": True}, scopes=("clips:edit",))
check("without the permission it asks for a new sign-in and sends nothing",
      "Sign in" in hub.start_poll(words, ("Yes", "No"))["detail"] and not fake.calls)

print("\n-- the category --")
hub, fake, clock = fresh({"twitch_category": True})
check("set by the exact name", hub.set_category()["ok"] and fake.of("PATCH", "/channels")[0][2] == {"game_id": "222"},
      fake.calls)
hub.set_category()
check("looked up once", len(fake.of("GET", "/games")) == 1)
hub, fake, clock = fresh({"twitch_category": True})
fake.games = fake.games[:1]
check("no such category: nothing is changed", hub.set_category()["ok"] is False and not fake.of("PATCH", "/channels"))
hub, fake, clock = fresh({"twitch_category": True})
fake.games = [{"id": "111", "name": "Elite Dangerous: Arena"}, {"id": "333", "name": "Elite: Dangerous"}]
check("Twitch's own spelling, with a colon, is the same category", hub.set_category()["ok"]
      and fake.of("PATCH", "/channels")[0][2] == {"game_id": "333"}, fake.calls)
check("off: nothing", fresh({})[0].set_category() is None)

print("\n-- in the app --")


class Worker:
    def __init__(self):
        self.jobs = []

    def submit(self, tag, job):
        self.jobs.append(job)

    def run(self):
        out = [json.loads(job()) for job in self.jobs]
        self.jobs = []
        return [item for part in out for item in part]


class Books:
    rows = []

    def recent(self):
        return list(self.rows)


class Watcher:
    cmdr = "Jameson"


class Stand:
    for name in ("twitch_moment", "follow_moments", "twitch_session", "twitch_ask", "twitch_settle", "twitch_end_poll",
                 "twitch_prediction_key", "twitch_poll_key", "twitch_set_title", "take_twitch"):
        locals()[name] = getattr(APP.EDSMT, name)

    def __init__(self, **settings):
        self.settings = dict(APP.DEFAULT_SETTINGS, **settings)
        self.hub, self.fake, self.clock = fresh(settings)
        self.worker, self.earnings, self.watcher = Worker(), Books(), Watcher()
        self.said, self.now_row, self.on = [], None, True

    def twitch_hub(self):
        return self.hub

    def card_session(self, now=None):
        return self.now_row, self.on

    def stream_now(self, now=None):
        return {"cmdr": "Jameson"}

    def say(self, text, colour=None):
        self.said.append(text)

    def trouble(self, where, exc):
        fails.append(where)
        print("  FAIL  raised in %s: %r" % (where, exc))


app = Stand(twitch_predictions=True, twitch_polls=True, stream_goal_t="500")
check("nothing to ask with no session", app.twitch_prediction_key(1000.0) is False and not app.worker.jobs and app.said)
app.now_row = row(minutes=30, tonnes=120, closed=False)
app.twitch_prediction_key(1000.0)
got = app.worker.run()
check("the first press starts it from the goal", got[0]["ok"]
      and app.fake.of("POST", "/predictions")[0][2]["title"] == TW.question(500), got)
app.said = []
app.twitch_prediction_key(1060.0)
check("a second press while it is open only says how it stands", not app.worker.jobs
      and "120 of 500 t, 59 minutes" in app.said[-1], app.said)
app.now_row = row(minutes=50, tonnes=505, closed=False)
app.follow_moments(2000.0)
app.now_row = row(minutes=59, tonnes=505)
app.on = False
app.twitch_prediction_key(9000.0)
app.worker.run()
check("reached in time, settled later: Yes", app.fake.of("PATCH", "/predictions")[0][2]["winning_outcome_id"] == "o0")
app.on = True
app.now_row = row(day=21, minutes=30, tonnes=10, closed=False)
app.twitch_prediction_key(20000.0)
app.worker.run()
check("then the key starts the next one", len(app.fake.of("POST", "/predictions")) == 2)
app.now_row = row(day=22, minutes=30, tonnes=900, closed=False)
app.said = []
app.twitch_prediction_key(20100.0)
check("a new session never settles the old question", not app.worker.jobs and "session that is over" in app.said[-1], app.said)
app.twitch_settle(None)
app.worker.run()
check("the Cancel button cancels it", app.fake.of("PATCH", "/predictions")[-1][2]["status"] == "CANCELED"
      and app._twitch_asked is None)
app.twitch_poll_key(30000.0)
app.worker.run()
app.twitch_poll_key(30030.0)
app.worker.run()
check("the poll key starts one, then ends it", len(app.fake.of("POST", "/polls")) == 1
      and app.fake.of("PATCH", "/polls")[0][2]["status"] == "TERMINATED")
app.twitch_poll_key(31000.0)
app.worker.run()
check("and starts another after that", len(app.fake.of("POST", "/polls")) == 2)
app = Stand()
app.now_row = row(minutes=30, tonnes=120, closed=False)
app.twitch_prediction_key(1.0), app.twitch_poll_key(1.0), app.twitch_settle(TW.YES), app.twitch_end_poll()
check("switched off: nothing sent, and why", not app.worker.jobs and len(app.said) == 4, app.said)

app = Stand(twitch_mark_record=True, twitch_mark_end=True, twitch_announce=True)
app.earnings.rows = old
app.now_row = row(minutes=30, tonnes=90, closed=False)
app.follow_moments(1000.0)
app.now_row = row(minutes=31, tonnes=110, closed=False)
app.follow_moments(1002.0)
check("looked at every few seconds, not every tick", not app.worker.jobs)
app.follow_moments(1010.0)
app.worker.run()
check("a record in the middle of a session is marked and posted",
      app.fake.of("POST", "/streams/markers")[0][2]["description"] == "Record: most tonnes in a session, 110 t"
      and len(app.fake.of("POST", "/chat/messages")) == 1, app.fake.calls)
app.clock.t += 60
app.now_row = row(minutes=40, tonnes=140)
app.on = False
app.follow_moments(1100.0)
app.worker.run()
check("and its end", app.fake.of("POST", "/streams/markers")[1][2]["description"] == "Session ended, 140 t mined")
app = Stand(twitch_category=True)
app.twitch_set_title()
app.worker.run()
check("the button with only the category on sets only that",
      [c[2] for c in app.fake.of("PATCH", "/channels")] == [{"game_id": "222"}])
app.said = []
app.hub.note = ""
app._twitch = app.hub
app.take_twitch(True, json.dumps([{"ok": False, "what": "Stream marker", "detail": "not live", "quiet": True}]))
check("a find marked while not live says nothing about Twitch", app.said == [], app.said)

print("\n-- settings, keys and buttons --")
NEW = ("twitch_mark_record", "twitch_mark_rig", "twitch_mark_end", "twitch_clip_record", "twitch_polls", "twitch_category")
check("each is off, with a tip that says so", all(APP.DEFAULT_SETTINGS.get(k) is False
      and APP.SETTING_TIPS.get(k, "").startswith("Off unless") for k in NEW))
source = open(os.path.join(REPO, "edsmt.py"), encoding="utf-8").read()
for action in ("twitch_prediction", "twitch_poll"):
    key = "hotkey_" + action
    check("%s: a key, a joystick button and a deck button" % action, APP.DEFAULT_SETTINGS.get(key) == ""
          and key in APP.SETTING_TIPS and action in IND.JOY_ACTIONS and action in DK.NAMES
          and APP.EDSMT.wanted_hotkeys(dict(APP.DEFAULT_SETTINGS, **{key: "Ctrl+Alt+D"})).get(action)
          and 'table["%s"]' % action in source and '_binding(body, "%s"' % key in source)
follow = source[source.index("    def follow_moments("):source.index("    def twitch_session(")]
check("nothing starts or settles a question by itself",
      not any(w in follow for w in ("twitch_ask(", "twitch_settle(", "start_", "end_prediction", "end_poll")))
check("a lost rig is told to Twitch where it is lost", 'self.twitch_moment(("rig",)' in source)

print()
print("FAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
