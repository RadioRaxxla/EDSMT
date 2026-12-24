"""1.204: channel point rewards - listening on the commander's own channel,
and the three rewards EDSMT makes, plays and marks done. Tried against a WebSocket server on this PC's own loopback address
and a made-up Twitch; nothing here leaves the machine.

    python tests/test_1204_twitchevents.py
"""
import base64
import hashlib
import json
import math
import os
import socket
import struct
import sys
import tempfile
import threading
import time
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-twitchevents-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

import wsclient as WS        # noqa: E402
import twitchlink as TW      # noqa: E402
import twitchevents as EV    # noqa: E402
import edsmt as APP          # noqa: E402

fails = []
SECRETS = ("ACC1", "ACC2", "REF1", "REF2")
REDEEM = "channel.channel_points_custom_reward_redemption.add"


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


# -- messages as the service sends them ---------------------------------------

def message(kind, payload=None, mid=None, sub_type=None):
    meta = {"message_id": mid or "m-%s-%d" % (kind, message.n), "message_type": kind,
            "message_timestamp": "2026-12-22T10:00:00Z"}
    message.n += 1
    if sub_type:
        meta["subscription_type"] = sub_type
        meta["subscription_version"] = "1"
    return json.dumps({"metadata": meta, "payload": payload or {}})


message.n = 0


def welcome(session_id="S1", keepalive=30):
    return message("session_welcome", {"session": {
        "id": session_id, "status": "connected", "connected_at": "2026-12-22T10:00:00Z",
        "keepalive_timeout_seconds": keepalive, "reconnect_url": None}})


def keepalive():
    return message("session_keepalive")


def redeemed(title="Sonar ping", user="Viewer_One", mid=None, rid="r1", reward_id="rw1",
             user_input="say @everyone something rude"):
    return message("notification", {
        "subscription": {"id": "sub1", "status": "enabled", "type": REDEEM, "version": "1",
                         "cost": 0, "condition": {"broadcaster_user_id": "42"},
                         "transport": {"method": "websocket", "session_id": "S1"}},
        "event": {"id": rid, "broadcaster_user_id": "42", "broadcaster_user_login": "cmdr_x",
                  "broadcaster_user_name": "Cmdr_X", "user_id": "7", "user_login": user.lower(),
                  "user_name": user, "user_input": user_input, "status": "unfulfilled",
                  "redeemed_at": "2026-12-22T10:00:01Z",
                  "reward": {"id": reward_id, "title": title, "cost": 500, "prompt": "p"}}},
        mid=mid, sub_type=REDEEM)


def reconnect(address):
    return message("session_reconnect", {"session": {
        "id": "S1", "status": "reconnecting", "keepalive_timeout_seconds": None,
        "reconnect_url": address, "connected_at": "2026-12-22T10:00:00Z"}})


def revocation(status="authorization_revoked", sub_type=REDEEM):
    return message("revocation", {"subscription": {"id": "sub1", "status": status,
                                                   "type": sub_type, "version": "1"}},
                   sub_type=sub_type)


# -- a made-up Twitch ----------------------------------------------------------

class FakeTwitch:
    """Answers like Twitch's servers, by the shapes in its documentation."""

    def __init__(self):
        self.calls = []
        self.sub_answers = []        # statuses to give before the usual 202
        self.refuse_types = {}       # type -> status, every time
        self.refresh_ok = True
        self.affiliate = True
        self.made = 0
        # The channel's rewards. One is the commander's own, made elsewhere.
        self.rewards = {"own-1": {"id": "own-1", "title": "Hydrate", "cost": 100, "ours": False}}
        self.reward_answers = []     # statuses to give before the usual answer
        self.fulfilled = []

    def request(self, method, url, headers=None, body=None, timeout=15):
        headers = headers or {}
        self.calls.append((method, url, dict(headers), body))
        path = urllib.parse.urlparse(url).path
        json_body = str(headers.get("Content-Type", "")).startswith("application/json")
        form = urllib.parse.parse_qs((body or b"").decode()) if body and not json_body else {}
        js = json.loads(body) if body and json_body else {}
        if url.endswith("/oauth2/device"):
            return 200, json.dumps({"device_code": "DEV", "expires_in": 1800, "interval": 5,
                                    "user_code": "ABCDEFGH",
                                    "verification_uri": "https://www.twitch.tv/activate"})
        if url.endswith("/oauth2/token"):
            if form.get("grant_type", [""])[0] == "refresh_token":
                if not self.refresh_ok:
                    return 401, json.dumps({"status": 401, "message": "Invalid refresh token"})
                return 200, json.dumps({"access_token": "ACC2", "refresh_token": "REF2",
                                        "scope": ["channel:manage:redemptions"]})
            return 200, json.dumps({"access_token": "ACC1", "refresh_token": "REF1",
                                    "scope": form["scopes"][0].split()})
        if url.endswith("/oauth2/validate"):
            return 200, json.dumps({"login": "cmdr_x", "user_id": "42"})
        if url.endswith("/oauth2/revoke"):
            return 200, ""
        if "/helix/" in url:
            if path == "/helix/users":
                return 200, json.dumps({"data": [{"id": "42", "login": "Cmdr_X"}]})
            if path == "/helix/eventsub/subscriptions" and method == "POST":
                if self.sub_answers:
                    status = self.sub_answers.pop(0)
                    if status != 202:
                        return status, "{}"
                if js.get("type") in self.refuse_types:
                    return self.refuse_types[js["type"]], "{}"
                return 202, json.dumps({"data": [{"id": "sub-" + js["type"], "status": "enabled",
                                                  "type": js["type"]}]})
            if path == "/helix/eventsub/subscriptions" and method == "DELETE":
                return 204, ""
            query = dict(urllib.parse.parse_qsl(urllib.parse.urlparse(url).query))
            if path == "/helix/channel_points/custom_rewards":
                if self.reward_answers:
                    status = self.reward_answers.pop(0)
                    if status:
                        return status, "{}"
                    return 0, ""
                if not self.affiliate:
                    return 403, json.dumps({"message": "The broadcaster is not a partner or affiliate."})
                if query.get("broadcaster_id") != "42":
                    return 400, "{}"
                if method == "GET":
                    rows = [r for r in self.rewards.values()
                            if r["ours"] or query.get("only_manageable_rewards") != "true"]
                    return 200, json.dumps({"data": rows})
                if method == "POST":
                    if any(r["title"].lower() == js["title"].lower() for r in self.rewards.values()):
                        return 400, json.dumps({"message": "CREATE_CUSTOM_REWARD_DUPLICATE_REWARD"})
                    self.made += 1
                    row = dict(js, id="made-%d" % self.made, ours=True)
                    self.rewards[row["id"]] = row
                    return 200, json.dumps({"data": [row]})
                row = self.rewards.get(query.get("id"))
                if row is None:
                    return 404, "{}"
                if not row["ours"]:
                    return 403, "{}"
                if method == "PATCH":
                    row.update(js)
                    return 200, json.dumps({"data": [row]})
                if method == "DELETE":
                    del self.rewards[row["id"]]
                    return 204, ""
            if path == "/helix/channel_points/custom_rewards/redemptions" and method == "PATCH":
                row = self.rewards.get(query.get("reward_id"))
                if row is None or not row["ours"] or query.get("broadcaster_id") != "42":
                    return 403, "{}"
                self.fulfilled.append((query.get("id"), js.get("status")))
                return 200, json.dumps({"data": [{"id": query.get("id"), "status": js.get("status")}]})
        return 404, "{}"

    def reward_calls(self, method=None):
        return [c for c in self.calls if "/channel_points/custom_rewards" in c[1]
                and (method is None or c[0] == method)]

    def titles(self):
        return sorted(r["title"] for r in self.rewards.values() if r["ours"])

    def subs(self, method="POST"):
        return [c for c in self.calls if c[1].split("?")[0].endswith("/eventsub/subscriptions")
                and c[0] == method]


class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


def signed_client(scopes=("channel:manage:redemptions",), sign_in=True):
    folder = tempfile.mkdtemp(dir=TMP)
    fake, clock = FakeTwitch(), Clock()
    client = TW.Client("cid", TW.TokenStore(folder), fake, clock)
    if sign_in:
        dev = client.device_start(list(scopes))
        while client.device_poll(dev)[0] != "ok":
            pass
    return client, fake, clock, folder


# -- a connection that plays a script, with no socket --------------------------

class FakeWs:
    """Stands in for wsclient.WsClient: read() gives the next thing in its
    script (a text, None for a quiet wait, or an exception to raise)."""
    made = []

    def __init__(self, url, script, fail_connect=False):
        self.url, self.script, self.fail_connect = url, list(script), fail_connect
        self.closed = False
        self.connected = False
        FakeWs.made.append(self)

    def connect(self):
        if self.fail_connect:
            raise OSError("nobody there")
        self.connected = True
        return self

    def read(self):
        if self.closed:
            raise WS.WsClosed(0, "not connected")
        if not self.script:
            return None
        item = self.script.pop(0)
        if isinstance(item, Exception):
            raise item
        return item

    def close(self):
        self.closed = True

    def __getattr__(self, name):
        if name in ("send", "_send", "write", "sendall"):
            raise AssertionError("the listener tried to send")
        raise AttributeError(name)


def scripted(*scripts):
    """A factory handing out one FakeWs for each script, in order. A script
    of "refuse" is a connection that cannot be made."""
    left = list(scripts)
    FakeWs.made = []

    def factory(url):
        script = left.pop(0) if left else []
        if script == "refuse":
            return FakeWs(url, [], fail_connect=True)
        return FakeWs(url, script)
    return factory


def listener(factory, client, clock, wanted=None, url="wss://events.example.twitch.tv/ws"):
    wanted = wanted or (lambda: [TW.REDEMPTION])
    return EV.EventListener(client, wanted, factory, url, clock, read_wait=0.05)


print("== the session: one message at a time ==")
clock = Clock()
session = EV.EventSession(clock)
check("nothing yet, and not dead at once", session.session_id == "" and not session.dead())
check("a hello asks for a subscription with its session id",
      session.feed(welcome("S9", 30)) == [("subscribe", "S9")] and session.session_id == "S9")
check("and takes the line's keepalive from it", session.keepalive == 30)
clock.t += 9
check("nine seconds on, there is still time to subscribe", not session.subscribe_overdue())
clock.t += 2
check("past ten, there is not", session.subscribe_overdue())
clock.t += 20
check("a quiet line is alive inside its keepalive", not session.dead())
check("a keepalive asks for nothing", session.feed(keepalive()) == [])
clock.t += 34
check("and resets the wait", not session.dead())
got = session.feed(redeemed(mid="same"))
check("a notification is an event with its type and what happened",
      len(got) == 1 and got[0][0] == "event" and got[0][1] == REDEEM
      and got[0][2]["reward"]["title"] == "Sonar ping", got)
clock.t += 34
check("a notification resets the wait too", not session.dead())
check("the same message again is dropped", session.feed(redeemed(mid="same")) == [])
check("a different one is not", len(session.feed(redeemed(mid="other"))) == 1)
clock.t += 36
check("nothing for longer than the keepalive and a little: the line is dead", session.dead())
check("a move names the new address",
      session.feed(reconnect("wss://x.example.twitch.tv/ws?id=1")) == [("reconnect", "wss://x.example.twitch.tv/ws?id=1")])
check("a move with no address is ignored", session.feed(reconnect(None)) == [])
check("a revocation names the type and why",
      session.feed(revocation("user_removed")) == [("revoked", REDEEM, "user_removed")])
check("a kind nobody knows is ignored", session.feed(message("session_party")) == [])
for broken in ("{not json", "", "[]", "null", "42", b"\xff\xfe", None, 7, {"metadata": "x"},
               {"metadata": {"message_type": "notification"}, "payload": "x"},
               json.dumps({"metadata": {"message_type": "notification"}, "payload": {"event": []}}),
               json.dumps({"metadata": {"message_type": "session_welcome"}, "payload": {"session": {"id": 5}}}),
               json.dumps({"metadata": {"message_type": "session_welcome"}, "payload": {}})):
    try:
        out = session.feed(broken)
    except Exception as exc:     # noqa: BLE001 - reported by the check
        out = exc
    check("broken input %r gives nothing and does not raise" % (str(broken)[:24],), out == [], out)
check("a hello with no usable id left the session as it was", session.session_id == "S9")
seen = EV.Seen(limit=500)
for n in range(1200):
    seen.first("id-%d" % n)
check("only the last 500 ids are remembered", len(seen) == 500 and len(seen.ids) == 500)
check("an old one is forgotten, a recent one is not", seen.first("id-0") and not seen.first("id-1199"))
before = EV.EventSession(Clock())
before.clock.t += 16
check("a connection that never says hello is dead after its ten seconds and a little", before.dead())

print("== the listener: hello, subscribe, listen ==")
client, fake, clock, folder = signed_client()
lis = listener(scripted([welcome("S1"), redeemed(mid="a1"), keepalive(), redeemed(mid="a1"),
                         redeemed(title="Rhino horn", mid="a2")]), client, clock)
events = lis.step()
posts = fake.subs()
body = json.loads(posts[0][3]) if posts else {}
check("one subscription was asked for", len(posts) == 1, len(posts))
check("of the redemption type, version 1", body.get("type") == REDEEM and body.get("version") == "1", body)
check("for the signed-in commander's own channel", body.get("condition") == {"broadcaster_user_id": "42"}, body)
check("over this connection's session", body.get("transport") == {"method": "websocket", "session_id": "S1"}, body)
check("with the commander's own token and the application id",
      posts and posts[0][2].get("Authorization") == "Bearer ACC1" and posts[0][2].get("Client-Id") == "cid")
check("it went to Twitch's subscription address",
      posts and posts[0][1] == "https://api.twitch.tv/helix/eventsub/subscriptions", posts and posts[0][1])
check("the events came back, the repeat dropped",
      [e[1]["reward"]["title"] for e in events] == ["Sonar ping", "Rhino horn"], events)
check("each with its type", all(e[0] == REDEEM for e in events))
check("it is listening", lis.listening and lis.held == {REDEEM: "sub-" + REDEEM}, lis.held)
check("a quiet step gives nothing and asks nothing more", lis.step() == [] and len(fake.subs()) == 1)
check("it opened the address it was given", FakeWs.made[0].url == "wss://events.example.twitch.tv/ws")
check("the ordinary address is Twitch's, with a keepalive inside its limits",
      EV.WS_URL == "wss://eventsub.wss.twitch.tv/ws?keepalive_timeout_seconds=30")

print("== a step is bounded ==")
client, fake, clock, folder = signed_client()
lis = listener(scripted([welcome("S1")] + [redeemed(mid="b%d" % n) for n in range(100)]), client, clock)
first = lis.step()
check("one step reads only so much", 0 < len(first) <= EV.READS_A_STEP + EV.WELCOME_READS, len(first))
rest = []
for _ in range(10):
    rest += lis.step()
check("and the rest comes in later steps, none lost", len(first) + len(rest) == 100, len(first) + len(rest))

print("== the line goes dead ==")
client, fake, clock, folder = signed_client()
factory = scripted([welcome("S1", 10)], "refuse", "refuse", [welcome("S2", 10), redeemed(mid="c1")])
lis = listener(factory, client, clock)
lis.step()
check("listening on the first", lis.listening and len(fake.subs()) == 1)
clock.t += 14
lis.step()
check("inside the keepalive and a little, nothing happens", lis.listening)
clock.t += 2
lis.step()
check("past it the line is dropped", not lis.listening and FakeWs.made[0].closed)
lis.step()
check("and not tried again at once", len(FakeWs.made) == 1, len(FakeWs.made))
clock.t += 5.1
lis.step()
check("after 5 s it tries the ordinary address", len(FakeWs.made) == 2
      and FakeWs.made[1].url == "wss://events.example.twitch.tv/ws")
clock.t += 9
lis.step()
check("that failed, so the next wait is longer", len(FakeWs.made) == 2)
clock.t += 1.1
lis.step()
check("10 s", len(FakeWs.made) == 3)
clock.t += 19
lis.step()
check("then 20 s", len(FakeWs.made) == 3)
clock.t += 1.1
events = lis.step()
check("then it connects", len(FakeWs.made) == 4 and lis.listening)
check("and subscribes again, on the new session", len(fake.subs()) == 2
      and json.loads(fake.subs()[1][3])["transport"]["session_id"] == "S2")
check("events flow again", len(events) == 1)
check("a line that worked puts the wait back to 5 s", lis.wait == EV.RETRY_FIRST_S)
lis2 = listener(scripted(*["refuse"] * 12), client, clock)
waits = []
for _ in range(12):
    lis2.step()
    waits.append(lis2.next_try - clock.t)
    clock.t = lis2.next_try + 0.1
check("the wait doubles from 5 s and stops at 5 minutes",
      waits[:7] == [5, 10, 20, 40, 80, 160, 300] and waits[-1] == 300, waits)

print("== the server closes ==")
for code, word in ((4003, "nothing was being listened for"), (4001, "something was sent"),
                   (4002, ""), (0, "")):
    client, fake, clock, folder = signed_client()
    lis = listener(scripted([welcome("S1"), WS.WsClosed(code, "x")], [welcome("S2")]), client, clock)
    lis.step()
    notes = lis.take_notes()
    if word:
        check("close %d is told plainly" % code, len(notes) == 1 and word in notes[0]
              and str(code) in notes[0], notes)
    else:
        check("close %d is not worth a line" % code, notes == [], notes)
    check("close %d: the line is dropped and tried again later" % code,
          not lis.listening and not lis.stopped and lis.next_try > clock.t)
    clock.t += 5.1
    lis.step()
    check("close %d: it reconnects and subscribes again" % code, lis.listening and len(fake.subs()) == 2)
client, fake, clock, folder = signed_client()
lis = listener(scripted([welcome("S1"), WS.WsError("a frame of a kind nobody knows")], [welcome("S2")]),
               client, clock)
lis.step()
check("a broken frame drops the line too", not lis.listening and not lis.stopped)
client, fake, clock, folder = signed_client()
lis = listener(scripted([]), client, clock)
lis.step()
check("no hello yet: nothing asked", fake.subs() == [] and not lis.listening)
clock.t += 16
lis.step()
check("no hello at all: dropped and tried again later", FakeWs.made[0].closed and lis.next_try > clock.t)

print("== Twitch asks us to move ==")
client, fake, clock, folder = signed_client()
moved = "wss://other.example.twitch.tv/ws?challenge=1"
factory = scripted([welcome("S1"), redeemed(mid="d1"), reconnect(moved), redeemed(mid="d2")],
                   [redeemed(mid="d2"), welcome("S1b"), redeemed(mid="d3")])
lis = listener(factory, client, clock)
events = lis.step()
old, new = FakeWs.made[0], FakeWs.made[1]
check("the new address is opened, unchanged", len(FakeWs.made) == 2 and new.url == moved, [m.url for m in FakeWs.made])
check("the old line is kept until the new one says hello", not old.closed and not new.closed)
check("events still come from the old one meanwhile", [e[1]["id"] for e in events] == ["r1", "r1"]
      and len(events) == 2, events)
events = lis.step()
check("once the new one says hello the old one is closed", old.closed and not new.closed and lis.ws is new)
check("an event sent on both lines is acted on once", len(events) == 1, events)
check("no new subscription was asked for", len(fake.subs()) == 1, len(fake.subs()))
check("and it is still listening", lis.listening and lis.session.session_id == "S1b")
client, fake, clock, folder = signed_client()
lis = listener(scripted([welcome("S1"), reconnect("wss://elsewhere.example.net/ws")]), client, clock)
lis.step()
check("an address that is not Twitch's is not opened", len(FakeWs.made) == 1)
lis = listener(scripted([welcome("S1"), reconnect("ws://other.example.twitch.tv/ws")]), client, clock)
lis.step()
check("nor one that is not secure", len(FakeWs.made) == 1)
client, fake, clock, folder = signed_client()
lis = listener(scripted([welcome("S1"), reconnect(moved)], "refuse", [welcome("S3")]), client, clock)
lis.step()
check("a new address that cannot be opened leaves the old line in use", lis.listening and lis.fresh is None)
client, fake, clock, folder = signed_client()
lis = listener(scripted([welcome("S1"), reconnect(moved), WS.WsClosed(4004, "late")], [welcome("S1b")]),
               client, clock)
lis.step()
lis.step()
check("the old line closing first: it carries on with the new one",
      lis.ws is FakeWs.made[1] and lis.listening and len(fake.subs()) == 1, (lis.held, len(fake.subs())))
client, fake, clock, folder = signed_client()
lis = listener(scripted([welcome("S1"), reconnect(moved)], [WS.WsClosed(0, "gone")]), client, clock)
lis.step()
lis.step()
check("the new line failing leaves the old one in use", lis.ws is FakeWs.made[0] and lis.fresh is None)

print("== Twitch says no ==")
client, fake, clock, folder = signed_client()
fake.sub_answers = [401]
lis = listener(scripted([welcome("S1")]), client, clock)
lis.step()
check("a 401 is refreshed by the client and tried once more", len(fake.subs()) == 2 and lis.listening
      and client.tokens["access_token"] == "ACC2")
client, fake, clock, folder = signed_client()
fake.sub_answers = [401, 401]
lis = listener(scripted([welcome("S1")], [welcome("S2")]), client, clock)
lis.step()
notes = lis.take_notes()
check("still refused: it stops and says so", bool(lis.stopped) and not lis.listening
      and len(notes) == 1 and "Sign in to Twitch again" in notes[0], notes)
check("and hangs up", FakeWs.made[0].closed)
clock.t += 1000
lis.step()
check("a stopped listener stays stopped", len(FakeWs.made) == 1 and lis.step() == [])
client, fake, clock, folder = signed_client()
fake.sub_answers = [401]
fake.refresh_ok = False
lis = listener(scripted([welcome("S1")]), client, clock)
lis.step()
check("a refresh Twitch refuses stops it as well", bool(lis.stopped) and not client.signed_in)
client, fake, clock, folder = signed_client(scopes=("clips:edit",))
lis = listener(scripted([welcome("S1")]), client, clock)
lis.step()
check("a scope the sign-in lacks is never asked of Twitch", fake.subs() == [] and bool(lis.stopped))
client, fake, clock, folder = signed_client(sign_in=False)
lis = listener(scripted([welcome("S1")]), client, clock)
lis.step()
check("not signed in: stopped, nothing asked", fake.subs() == [] and bool(lis.stopped))
client, fake, clock, folder = signed_client()
fake.sub_answers = [0, 503, 202]
lis = listener(scripted([welcome("S1")]), client, clock)
lis.step()
check("no answer: not listening yet, not stopped", not lis.listening and not lis.stopped)
lis.step()
check("and not asked again at once", len(fake.subs()) == 1)
clock.t += 2.1
lis.step()
clock.t += 2.1
lis.step()
check("asked again inside the ten seconds until it takes", lis.listening and len(fake.subs()) == 3)
client, fake, clock, folder = signed_client()
fake.sub_answers = [0] * 20
lis = listener(scripted([welcome("S1")], [welcome("S2")]), client, clock)
for _ in range(6):
    lis.step()
    clock.t += 2.1
check("ten seconds with nothing taken: the line is dropped to start again",
      FakeWs.made[0].closed and not lis.stopped and lis.next_try > 0)

print("== a list of things to listen for ==")
FOLLOW = TW.Subscription("channel.follow", "2",
                         lambda c: {"broadcaster_user_id": c.user_id, "moderator_user_id": c.user_id},
                         "moderator:read:followers", "rewards")
RAID = TW.Subscription("channel.raid", "1", lambda c: {"to_broadcaster_user_id": c.user_id}, None, "rewards")
for refused in (403, 400):
    client, fake, clock, folder = signed_client(scopes=("channel:manage:redemptions",
                                                        "moderator:read:followers"))
    fake.refuse_types = {"channel.follow": refused}
    follow_note = message("notification", {"subscription": {"type": "channel.raid"},
                                           "event": {"from_broadcaster_user_name": "Raider"}},
                          sub_type="channel.raid")
    lis = listener(scripted([welcome("S1"), redeemed(mid="e1"), follow_note]), client, clock,
                   wanted=lambda: [FOLLOW, TW.REDEMPTION, RAID])
    events = lis.step()
    asked = [json.loads(c[3]) for c in fake.subs()]
    check("%d: each was asked for once, with its own version and condition" % refused,
          [(a["type"], a["version"]) for a in asked] == [("channel.follow", "2"), (REDEEM, "1"), ("channel.raid", "1")]
          and asked[0]["condition"] == {"broadcaster_user_id": "42", "moderator_user_id": "42"}
          and asked[2]["condition"] == {"to_broadcaster_user_id": "42"}, asked)
    check("%d: the refused one does not stop the others" % refused,
          lis.listening and not lis.stopped and sorted(lis.held) == sorted([REDEEM, "channel.raid"]), lis.held)
    notes = lis.take_notes()
    check("%d: and is told once, by its type" % refused, len(notes) == 1 and "channel.follow" in notes[0]
          and str(refused) in notes[0], notes)
    check("%d: events of each kind come back with their type" % refused,
          [e[0] for e in events] == [REDEEM, "channel.raid"], events)
    lis.step()
    check("%d: the refused one is not asked again" % refused, len(fake.subs()) == 3)
client, fake, clock, folder = signed_client()
fake.refuse_types = {REDEEM: 403}
lis = listener(scripted([welcome("S1")], [welcome("S2")]), client, clock)
lis.step()
check("everything refused: it stops rather than hold an unused line",
      bool(lis.stopped) and FakeWs.made[0].closed, lis.stopped)
client, fake, clock, folder = signed_client()
box = [TW.REDEMPTION, RAID]
lis = listener(scripted([welcome("S1")]), client, clock, wanted=lambda: list(box))
lis.step()
box.remove(RAID)
lis.step()
deleted = fake.subs("DELETE")
check("one no longer wanted is given up at Twitch", len(deleted) == 1
      and deleted[0][1].endswith("?id=sub-channel.raid") and sorted(lis.held) == [REDEEM], deleted)
box.append(RAID)
lis.step()
check("and one wanted later is asked for on the same line", len(fake.subs()) == 3 and len(FakeWs.made) == 1)
client, fake, clock, folder = signed_client()
lis = listener(scripted([welcome("S1"), revocation("authorization_revoked", "channel.raid")]), client, clock,
               wanted=lambda: [TW.REDEMPTION, RAID])
lis.step()
notes = lis.take_notes()
check("a revocation is told and that type given up, the rest kept",
      sorted(lis.held) == [REDEEM] and len(notes) == 1 and "authorization_revoked" in notes[0], (lis.held, notes))
client, fake, clock, folder = signed_client()
lis = listener(scripted([welcome("S1"), revocation("user_removed")]), client, clock)
lis.step()
lis.step()
check("the only one revoked: it stops", bool(lis.stopped), lis.stopped)


class Boom:
    def connect(self):
        raise RuntimeError("ACC1 should never be shown")


lis = listener(lambda url: Boom(), client, clock)
check("anything unexpected is caught, and told without its words",
      lis.step() == [] and all("ACC1" not in n for n in lis.take_notes()))

print("== against a real connection on this PC ==")


def sframe(opcode, payload=b"", final=True):
    """A frame as a server sends it: not masked."""
    head = bytearray([(0x80 if final else 0) | opcode])
    size = len(payload)
    if size < 126:
        head.append(size)
    elif size < 65536:
        head.append(126)
        head += struct.pack("!H", size)
    else:
        head.append(127)
        head += struct.pack("!Q", size)
    return bytes(head) + payload


def text(words):
    return sframe(WS.TEXT, words.encode("utf-8"))


class Server:
    """A WebSocket server on 127.0.0.1 that plays one script to one caller.
    A step is bytes to send, "read" (take one frame from the caller),
    "close-wait" (wait for the caller to hang up, noting what it sent), or
    a threading.Event to wait for."""

    def __init__(self, script):
        self.script = script
        self.sock = socket.socket()
        self.sock.bind(("127.0.0.1", 0))
        self.sock.listen(1)
        self.port = self.sock.getsockname()[1]
        self.request = ""
        self.got = []           # (opcode, masked, payload) from the caller
        self.error = None
        self.thread = threading.Thread(target=self.run, daemon=True)
        self.thread.start()

    def read_frame(self, conn):
        def take(n):
            out = b""
            while len(out) < n:
                chunk = conn.recv(n - len(out))
                if not chunk:
                    raise OSError("gone")
                out += chunk
            return out
        first, second = take(2)
        size = second & 0x7F
        if size == 126:
            size = struct.unpack("!H", take(2))[0]
        masked = bool(second & 0x80)
        mask = take(4) if masked else b"\0\0\0\0"
        data = bytes(b ^ mask[i % 4] for i, b in enumerate(take(size)))
        self.got.append((first & 0x0F, masked, data))

    def run(self):
        try:
            conn, _addr = self.sock.accept()
            conn.settimeout(10)
            raw = b""
            while b"\r\n\r\n" not in raw:
                raw += conn.recv(4096)
            self.request = raw.decode("latin-1")
            key = [line.split(":", 1)[1].strip() for line in self.request.split("\r\n")
                   if line.lower().startswith("sec-websocket-key:")][0]
            accept = base64.b64encode(hashlib.sha1((key + WS.GUID).encode()).digest()).decode()
            conn.sendall(("HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\n"
                          "Connection: Upgrade\r\nSec-WebSocket-Accept: %s\r\n\r\n" % accept).encode())
            for step in self.script:
                if step == "read":
                    self.read_frame(conn)
                elif step == "close-wait":
                    try:
                        while True:
                            self.read_frame(conn)
                    except OSError:
                        pass
                elif isinstance(step, threading.Event):
                    step.wait(10)
                else:
                    conn.sendall(step)
            conn.close()
        except Exception as exc:     # noqa: BLE001 - a test server; shown below
            self.error = exc
        finally:
            self.sock.close()

    def url(self, path="/ws"):
        return "ws://127.0.0.1:%d%s" % (self.port, path)


def real(url):
    return WS.WsClient(url, timeout=3)


def until(fn, tries=40):
    for _ in range(tries):
        if fn():
            return True
        time.sleep(0.05)
    return False


go = threading.Event()
second = Server([text(welcome("S1b")), text(redeemed(mid="f3", rid="r3")), "close-wait"])
first = Server([text(welcome("S1")), text(redeemed(mid="f1", rid="r1")),
                sframe(WS.PING, b"still-there"), "read", text(keepalive()),
                text(reconnect(second.url("/ws?moved=1"))), text(redeemed(mid="f2", rid="r2")),
                "close-wait"])
client, fake, clock, folder = signed_client()
lis = EV.EventListener(client, lambda: [TW.REDEMPTION], real, first.url("/ws?keepalive_timeout_seconds=30"),
                       clock, read_wait=0.2)
got = []
until(lambda: got.extend(lis.step()) or len(got) >= 3)
check("hello, subscribe and three redemptions across a move", sorted(e[1]["id"] for e in got) == ["r1", "r2", "r3"],
      [e[1]["id"] for e in got])
check("one subscription only: it carried over", len(fake.subs()) == 1)
check("it asked for the path and the keepalive",
      first.request.startswith("GET /ws?keepalive_timeout_seconds=30 HTTP/1.1"), first.request[:60])
check("the new address was opened as given", second.request.startswith("GET /ws?moved=1 HTTP/1.1"),
      second.request[:60])
first.thread.join(5)
check("the old line was closed politely once the new one said hello",
      [g[0] for g in first.got] == [WS.PONG, WS.CLOSE], first.got)
check("the ping was answered with its own words", first.got and first.got[0][2] == b"still-there")
lis.close()
second.thread.join(5)
check("closing says goodbye on the new line", [g[0] for g in second.got] == [WS.CLOSE], second.got)
check("nothing but a pong or a goodbye was ever sent down either line",
      {g[0] for g in first.got + second.got} <= {WS.PONG, WS.CLOSE} and first.error is None
      and second.error is None, (first.got, second.got, first.error, second.error))
check("the token is in neither request to the events service",
      not any(s in first.request + second.request for s in SECRETS))

server = Server([text(welcome("S1")), sframe(WS.CLOSE, struct.pack("!H", 4003) + b"connection unused")])
client, fake, clock, folder = signed_client()
fake.sub_answers = [0] * 9
lis = EV.EventListener(client, lambda: [TW.REDEMPTION], real, server.url(), clock, read_wait=0.2)
until(lambda: lis.step() or lis.ws is None)
notes = lis.take_notes()
check("a real close 4003 is read and told plainly", len(notes) == 1 and "4003" in notes[0], notes)
server.thread.join(5)
check("and only a goodbye went back", {g[0] for g in server.got} <= {WS.CLOSE}, server.got)

server = Server(["close-wait"])
port = server.port
client, fake, clock, folder = signed_client()
lis = EV.EventListener(client, lambda: [TW.REDEMPTION], real, server.url(), clock, read_wait=0.05)
started = time.time()
lis.step()
check("a line that says nothing does not hold a step for long", time.time() - started < 3.0,
      time.time() - started)
lis.close()
dead = socket.socket()
dead.bind(("127.0.0.1", 0))
gone = "ws://127.0.0.1:%d/ws" % dead.getsockname()[1]
dead.close()
lis = EV.EventListener(client, lambda: [TW.REDEMPTION], real, gone, clock, read_wait=0.05)
check("nobody listening is waited out, not raised", lis.step() == [] and lis.next_try > clock.t)

print("== the switch, the Hub and the status line ==")
check("the switch is a setting, off as standard", APP.DEFAULT_SETTINGS.get("twitch_rewards") is False)
check("with a tip that says what is never done",
      "nothing is sent to the game" in APP.SETTING_TIPS.get("twitch_rewards", "")
      and "never read" in APP.SETTING_TIPS.get("twitch_rewards", ""))
check("it is one of the Twitch features, with its scope",
      TW.FEATURES["rewards"]["setting"] == "twitch_rewards"
      and TW.FEATURES["rewards"]["scopes"] == ("channel:manage:redemptions",))
check("so it lands on the Streamer tab", APP.is_streamer_setting("twitch_rewards"))
check("switched on, it asks Twitch for that scope and no other",
      TW.scopes_for({"twitch_rewards": True}) == ["channel:manage:redemptions"]
      and "channel:manage:redemptions" not in TW.scopes_for({"twitch_markers": True}))


class FakeIrc:
    made = 0

    def __init__(self):
        FakeIrc.made += 1

    def connect(self):
        pass

    def send(self, line):
        pass

    def read(self):
        return []

    def close(self):
        pass


ALL_ON = {"twitch_rewards": True, "twitch_reward_hello": True, "twitch_reward_sonar": True,
          "twitch_reward_horn": True}


def hub_for(settings, script, scopes=("channel:manage:redemptions",), sign_in=True, on_reward=None,
            folder=None):
    client, fake, clock, made_in = signed_client(scopes, sign_in)
    box = dict(settings)
    factory = scripted(script)
    hub = TW.Hub(lambda: box, client, FakeIrc, clock, TW.SubLedger(made_in), ws_factory=factory,
                 events_url="wss://events.example.twitch.tv/ws", on_reward=on_reward,
                 book=TW.RewardBook(folder or made_in))
    hub.folder = folder or made_in
    return hub, client, fake, clock, box


# With all three picked the made-up Twitch numbers them in the list's order.
script = [welcome("S1"), redeemed("Sonar ping", "Viewer_One", mid="g1", rid="red-1", reward_id="made-2"),
          redeemed("Hydrate", "Viewer_Two", mid="g2", rid="red-2", reward_id="own-1"),
          redeemed("Rhino horn", "@Bad\nName#", mid="g3", rid="red-3", reward_id="made-3"),
          redeemed("Sonar ping", "Viewer_Three", mid="g4", rid="red-4", reward_id="somebody-elses")]
hub, client, fake, clock, box = hub_for({}, script)
out = hub.tick(lambda: {})
check("off as standard: no line is opened and Twitch is asked nothing about events or rewards",
      out == [] and FakeWs.made == [] and fake.subs() == [] and hub.events is None
      and fake.reward_calls() == [], (out, fake.subs()))
hub, client, fake, clock, box = hub_for(dict(ALL_ON, twitch_rewards=False), script)
check("the rewards picked but the main switch off: still nothing",
      hub.tick(lambda: {}) == [] and FakeWs.made == [] and fake.reward_calls() == [])
hub, client, fake, clock, box = hub_for(ALL_ON, script, sign_in=False)
check("switched on but not signed in: nothing", hub.tick(lambda: {}) == [] and FakeWs.made == []
      and fake.calls == [])
hub, client, fake, clock, box = hub_for(ALL_ON, script, scopes=("clips:edit",))
out = hub.tick(lambda: {})
check("signed in without the scope: nothing is opened, asked or made", out == [] and FakeWs.made == []
      and fake.subs() == [] and fake.reward_calls() == [])
check("and it says once to sign in again", "Sign in to Twitch again" in hub.take_note())
hub.tick(lambda: {})
check("only once", hub.take_note() == "")
hub, client, fake, clock, box = hub_for(ALL_ON, script)
hub.client.client_id = ""
check("no application id: nothing", hub.tick(lambda: {}) == [] and FakeWs.made == [])
hub, client, fake, clock, box = hub_for({"twitch_rewards": True}, script)
out = hub.tick(lambda: {})
check("the main switch alone listens and makes no reward", len(fake.subs()) == 1 and fake.reward_calls() == []
      and out == [] and hub.other_rewards == 4, (out, hub.other_rewards))

print("== the three rewards: made, heard, played, marked done ==")
calls = []
hub, client, fake, clock, box = hub_for(ALL_ON, script,
                                        on_reward=lambda reward, kept: calls.append((reward, kept)))
out = hub.tick(lambda: {})
check("each picked reward is made on the channel", fake.titles() == ["Celestia says hello", "Rhino horn", "Sonar ping"],
      fake.titles())
first_get = fake.reward_calls("GET")
check("after asking only for the rewards EDSMT itself made",
      len(first_get) == 1 and "only_manageable_rewards=true" in first_get[0][1]
      and "broadcaster_id=42" in first_get[0][1], first_get)
made = [json.loads(c[3]) for c in fake.reward_calls("POST")]
check("with the fixed titles", [m["title"] for m in made] == [r["title"] for r in TW.REWARDS], made)
check("at 500 points until another figure is typed", all(m["cost"] == 500 for m in made))
check("never asking the viewer to type anything", all(m["is_user_input_required"] is False for m in made))
check("with a 60 s cooldown for the whole channel",
      all(m["is_global_cooldown_enabled"] is True and m["global_cooldown_seconds"] == 60 for m in made))
check("and left in the queue, so EDSMT can mark them done",
      all("should_redemptions_skip_request_queue" not in m for m in made))
check("the ids are remembered", hub.book.ids == {"hello": "made-1", "sonar": "made-2", "horn": "made-3"}, hub.book.ids)
with open(os.path.join(hub.folder, TW.REWARDS_FILE), encoding="utf-8") as handle:
    on_disk = handle.read()
check("in a small file of ids only, with no token in it",
      json.loads(on_disk) == hub.book.ids and not any(s in on_disk for s in SECRETS), on_disk)
check("beside the sign-in", os.path.exists(os.path.join(hub.folder, TW.TOKEN_FILE)))
told = [r for r in out if r["what"] == "Reward" and "on your channel" in r["detail"]]
check("each is told once on the status line", len(told) == 3 and "500 points" in told[0]["detail"], out)
check("it listens", len(FakeWs.made) == 1 and len(fake.subs()) == 1)
check("no chat connection was made for it", FakeIrc.made == 0)
played = [r for r in out if r.get("reward")]
check("a redemption of one of EDSMT's rewards gives one result each",
      [(r["ok"], r["what"], r["reward"]) for r in played] == [(True, "Reward", "sonar"), (True, "Reward", "horn")], out)
check("which says the reward and not who: the status line is logged", played and played[0]["detail"] == "Sonar ping was redeemed", played)
check("the second too, with no name", played and played[1]["detail"] == "Rhino horn was redeemed", played)
check("each is marked done at Twitch", fake.fulfilled == [("red-1", "FULFILLED"), ("red-3", "FULFILLED")], fake.fulfilled)
check("a reward of the commander's own, and one of the same name EDSMT did not make, are left alone",
      hub.other_rewards == 2 and len(calls) == 2, hub.other_rewards)
kept = calls[0][1] if calls else {}
check("the callback gets the reward and a small dict",
      calls and calls[0][0]["key"] == "sonar"
      and kept == {"reward_id": "made-2", "reward_title": "Sonar ping", "user_name": "Viewer_One",
                   "redemption_id": "red-1", "cost": 500}, kept)
check("what the viewer typed is nowhere in it", "rude" not in json.dumps([c[1] for c in calls]) + json.dumps(out))
check("nothing was ever marked cancelled", all(status == "FULFILLED" for _id, status in fake.fulfilled))
before = len(fake.reward_calls())
clock.t += 100
hub.tick(lambda: {})
check("once Twitch matches what is picked, it is asked nothing more", len(fake.reward_calls()) == before)
box["twitch_reward_sonar_cost"] = "1,250"
clock.t += 5
hub.tick(lambda: {})
patch = [c for c in fake.reward_calls("PATCH") if "/redemptions" not in c[1]]
check("a new cost is sent for that reward only", len(patch) == 1 and "&id=made-2" in patch[0][1]
      and json.loads(patch[0][3]) == {"cost": 1250}, patch)
box["twitch_reward_horn"] = False
clock.t += 5
out = hub.tick(lambda: {})
check("switching a reward off takes it off the channel", fake.titles() == ["Celestia says hello", "Sonar ping"]
      and "horn" not in hub.book.ids, fake.titles())
check("and says so", any("taken off your channel" in r["detail"] for r in out), out)
check("the commander's own reward was never touched", "own-1" in fake.rewards
      and not any("own-1" in c[1] for c in fake.reward_calls()))
box["twitch_rewards"] = False
clock.t += 5
hub.tick(lambda: {})
check("the main switch off takes the rest off and closes the line",
      fake.titles() == [] and hub.book.ids == {} and FakeWs.made[0].closed and hub.events is None, fake.titles())
check("and there is nothing left to keep calling for", not hub.rewards_left())

hub, client, fake, clock, box = hub_for(ALL_ON, script)
hub.tick(lambda: {})
again = TW.Hub(lambda: box, client, FakeIrc, clock, book=TW.RewardBook(hub.folder), ws_factory=scripted([welcome("S2")]),
               events_url="wss://events.example.twitch.tv/ws")
posts_before = len(fake.reward_calls("POST"))
again.tick(lambda: {})
check("after a restart the remembered rewards are not made twice",
      len(fake.reward_calls("POST")) == posts_before and len(fake.titles()) == 3)
del fake.rewards["made-1"]
third = TW.Hub(lambda: box, client, FakeIrc, clock, book=TW.RewardBook(hub.folder), ws_factory=scripted([welcome("S3")]),
               events_url="wss://events.example.twitch.tv/ws")
third.tick(lambda: {})
check("one the commander deleted on Twitch is made again", len(fake.titles()) == 3
      and third.book.ids["hello"] == "made-4", third.book.ids)
check("signing out is still signed in until asked", client.signed_in and third.rewards_left())
third.sign_out()
check("signing out takes EDSMT's rewards off the channel first", fake.titles() == [] and third.book.ids == {})
check("and then signs out and closes the line", not client.signed_in and third.events is None)
check("leaving the commander's own reward", list(fake.rewards) == ["own-1"])

hub, client, fake, clock, box = hub_for(ALL_ON, script)
fake.affiliate = False
out = hub.tick(lambda: {})
check("not an affiliate or partner: one plain line", len(out) == 1 and out[0]["detail"] == TW.NOT_AFFILIATE
      and not out[0]["ok"], out)
check("nothing made and no line opened", fake.titles() == [] and FakeWs.made == [] and fake.subs() == [])
calls_then = len(fake.calls)
for _ in range(5):
    clock.t += 100
    out = hub.tick(lambda: {})
check("and the feature stays idle: no more lines, no more calls", out == [] and len(fake.calls) == calls_then)
box["twitch_rewards"] = False
hub.tick(lambda: {})
box["twitch_rewards"] = True
fake.affiliate = True
clock.t += 100
hub.tick(lambda: {})
check("switched off and on again, it tries once more", len(fake.titles()) == 3)

hub, client, fake, clock, box = hub_for(ALL_ON, [welcome("S1")])
fake.reward_answers = [0]
hub.tick(lambda: {})
check("no answer from Twitch: nothing made yet", fake.titles() == [])
clock.t += 5
hub.tick(lambda: {})
check("and not asked again at once", len(fake.reward_calls()) == 1)
clock.t += 30
hub.tick(lambda: {})
check("but again half a minute on", len(fake.titles()) == 3)
hub, client, fake, clock, box = hub_for(dict(ALL_ON, twitch_reward_sonar=False, twitch_reward_horn=False), [welcome("S1")])
fake.rewards["own-2"] = {"id": "own-2", "title": "celestia says HELLO", "cost": 5, "ours": False}
out = hub.tick(lambda: {})
check("a name already taken by the commander's own reward is said plainly, and theirs is left",
      len(out) == 1 and "would not make Celestia says hello" in out[0]["detail"] and "own-2" in fake.rewards
      and hub.book.ids == {}, out)
clock.t += 100
check("and not tried over and over", hub.tick(lambda: {}) == [] and len(fake.reward_calls("POST")) == 1)
check("a cost is what was typed, inside Twitch's limits, or the usual one",
      [TW.reward_cost({"twitch_reward_horn_cost": v}, TW.REWARDS[2])
       for v in ("750", " 1,000 ", "0", "-5", "abc", "", None, "99999999999", "12.9")]
      == [750, 1000, 500, 500, 500, 500, 500, 1000000000, 12])
check("the picks are settings of their own, off as standard, each with a tip",
      all(APP.DEFAULT_SETTINGS.get(r["setting"]) is False and APP.DEFAULT_SETTINGS.get(r["cost_setting"]) == "500"
          and r["setting"] in APP.SETTING_TIPS and r["cost_setting"] in APP.SETTING_TIPS
          and APP.is_streamer_setting(r["setting"]) and APP.is_streamer_setting(r["cost_setting"])
          for r in TW.REWARDS))
book = TW.RewardBook(tempfile.mkdtemp(dir=TMP))
with open(book.path, "w", encoding="utf-8") as handle:
    handle.write('{"hello": "a", "other": "b", "horn": ""}')
check("the file is read with care", TW.RewardBook(os.path.dirname(book.path)).ids == {"hello": "a"})
with open(book.path, "w", encoding="utf-8") as handle:
    handle.write("not json")
check("a broken file is no rewards, not an error", TW.RewardBook(os.path.dirname(book.path)).ids == {})

hub, client, fake, clock, box = hub_for(ALL_ON, script, on_reward=lambda reward, kept: 1 / 0)
check("a callback that fails does not stop the pass",
      len([r for r in hub.tick(lambda: {}) if r.get("reward")]) == 2)
hub, client, fake, clock, box = hub_for({"twitch_rewards": True}, [welcome("S1"), WS.WsClosed(4003, "unused")])
fake.sub_answers = [0]
out = hub.tick(lambda: {})
check("a plain close reaches the status line as a result", len(out) == 1 and not out[0]["ok"]
      and "4003" in out[0]["detail"], out)
hub, client, fake, clock, box = hub_for({"twitch_rewards": True}, [welcome("S1")])
hub.tick(lambda: {})
hub.client.sign_out()
hub.tick(lambda: {})
check("signed out some other way: the line is closed at the next pass", hub.events is None)

print("== the fixed list and the lookup ==")
check("three rewards, each with a key and a title Twitch allows",
      [r["key"] for r in TW.REWARDS] == ["hello", "sonar", "horn"]
      and all(1 <= len(r["title"]) <= 45 for r in TW.REWARDS), TW.REWARDS)
check("titles are unlike each other whatever the capitals",
      len({r["title"].lower() for r in TW.REWARDS}) == len(TW.REWARDS))
check("found by title, whatever the capitals", TW.reward_for("celestia SAYS hello")["key"] == "hello")
check("found by the id Twitch gave it", TW.reward_for("id-9", {"horn": "id-9"})["key"] == "horn")
check("anything else is not one of ours", TW.reward_for("Hydrate") is None and TW.reward_for("") is None
      and TW.reward_for(None) is None)
small = TW.redemption({"id": "x", "user_name": "@A\x07B" + "c" * 60, "user_input": "words",
                       "reward": {"id": "i", "title": "T" * 90, "cost": "12"}})
check("what is kept is cleaned and cut", small["user_name"] == ("A B" + "c" * 60)[:25]
      and len(small["reward_title"]) == 45 and small["cost"] == 12 and "user_input" not in small, small)
check("a broken event is kept as blanks, not raised",
      TW.redemption(None)["reward_id"] == "" and TW.redemption({"reward": 5})["cost"] == 0)

print("== the app ==")


class Voice:
    pass


class Shown:
    """Just enough of the window for take_twitch and play_reward."""

    def __init__(self):
        self.lines = []
        self.spoken = []
        self.beeps = []
        self._twitch = None
        self.sonar = APP.SN.Sonar(beep=lambda hertz, millis: self.beeps.append((hertz, millis)))

    def say(self, text, colour=None):
        self.lines.append(text)

    def trouble(self, what, exc):
        self.lines.append("TROUBLE %s %r" % (what, exc))

    def speak(self, line_id, force=False, theme=None, rate=None):
        self.spoken.append((line_id, force, theme))
        return True


app_class = [v for v in vars(APP).values() if isinstance(v, type) and "take_twitch" in vars(v)][0]
Shown.play_reward = app_class.play_reward
Shown.reward_horn = app_class.reward_horn
shown = Shown()
hub, client, fake, clock, box = hub_for(ALL_ON, script)
shown._twitch = hub
app_class.take_twitch(shown, True, json.dumps(hub.tick(lambda: {})))
heard = [line for line in shown.lines if "was redeemed" in line]
check("a redemption puts one line on the status line",
      heard == ["Twitch: Reward - Sonar ping was redeemed",
                "Twitch: Reward - Rhino horn was redeemed"], shown.lines)
check("nothing went wrong on the way", not any(line.startswith("TROUBLE") for line in shown.lines), shown.lines)
check("the sonar reward plays one tone of the sonar's own",
      until(lambda: len(shown.beeps) == 1) and shown.beeps[0] == (APP.SN.HIGH_HZ, APP.SN.TONE_MS), shown.beeps)
check("the horn reward says no line and plays no tone of the sonar's", shown.spoken == [] and len(shown.beeps) == 1)
check("the hello reward is a line Celestia already has, in her own voice",
      app_class.play_reward(shown, "hello") is True and shown.spoken == [("online", True, "celestia")]
      and "online" in APP.VO.TAKES and "celestia" in dict(APP.VO.THEMES), shown.spoken)
check("a reward nobody knows plays nothing", app_class.play_reward(shown, "airlock") is False
      and len(shown.spoken) == 1)
silent = APP.SN.Sonar(beep=None) if os.name != "nt" else None
check("with nothing to play a tone on, the ping says so rather than fail",
      silent is None or (silent.beep is None and silent.ping() is False))
with open(os.path.join(REPO, "edsmt.py"), encoding="utf-8") as handle:
    app_source = handle.read()
follow = app_source[app_source.index("    def follow_twitch("):app_source.index("    def take_twitch(")]
check("the pass that drives the Hub is the one that drives the listener",
      "hub.tick(" in follow and "hub.stop_listening()" in follow)
check("and it keeps going while a reward of EDSMT's is still on the channel", "busy()" in follow)
play = app_source[app_source.index("    def play_reward("):app_source.index("    # -- 1.2: the new Basic lines")]
check("a reward never types, presses or sends anything to the game",
      not any(word in play for word in ("keyboard", "press(", "SendInput", "keybd", "send_key", "say_text",
                                        "say_words", "user_input")), play)
out_part = app_source[app_source.index("    def twitch_sign_out("):app_source.index("    def twitch_set_title(")]
check("signing out goes through the Hub, so the rewards go first, on the worker",
      "hub.sign_out()" in out_part and "self.worker.submit(TW.TAG, job)" in out_part)
settings_part = app_source[app_source.index('self._section(body, BTA.tag("Twitch"),'):]
settings_part = settings_part[:settings_part.index('self.pages["Sharing"]')]
check("Settings has a switch and a cost box for each reward",
      "for reward in TW.REWARDS:" in settings_part and 'reward["cost_setting"]' in settings_part)
with open(os.path.join(REPO, "twitchlink.py"), encoding="utf-8") as handle:
    link_source = handle.read()
check("nothing in the Twitch code cancels a redemption or speaks of refunds",
      '"CANCELED"' not in link_source.split("# -- the rewards EDSMT makes")[1].split("# -- the regular pass")[0]
      and "refund" not in link_source.lower() and "refund" not in " ".join(APP.SETTING_TIPS.values()).lower())

print("== alerts and crew credit ==")
SA, CC = APP.SA, APP.CC
KINDS_ON = {about["key"]: True for about in SA.KINDS.values()}
by_type = {sub.type: sub for sub in TW.ALERT_SUBSCRIPTIONS}
check("every kind of alert has one subscription, by its own switch",
      sorted(k for sub in TW.ALERT_SUBSCRIPTIONS for k in sub.settings if k != CC.SETTING) == sorted(KINDS_ON))
check("crew credit's setting is the one listened for", TW.CREW_SETTING == CC.SETTING)
check("and it wants just the kinds it counts",
      sorted(SA.from_event(sub.type, {})[0] for sub in TW.ALERT_SUBSCRIPTIONS if CC.SETTING in sub.settings)
      == sorted(CC.KINDS))
check("no switch on: no scope asked and nothing on", TW.scopes_for({}) == [] and not TW.anything_on({}))
check("crew credit is given its scopes at sign-in",
      TW.scopes_for({CC.SETTING: True}) == ["channel:read:subscriptions", "moderator:read:followers"])
check("a cheer alert asks for cheers and nothing else", TW.scopes_for({"stream_alert_cheer": True}) == ["bits:read"])
check("raids alone can still be signed in for", TW.scopes_for({"stream_alert_raid": True}) == [TW.FOLLOW_SCOPE])
check("beside anything else they ask for nothing more",
      TW.scopes_for({"stream_alert_raid": True, "twitch_clips": True}) == ["clips:edit"])


def asks(fake):
    return [json.loads(call[3]) for call in fake.subs()]


def told(name, event, mid):
    note = message("notification", {"subscription": {"type": name}, "event": event}, mid, name)
    return note


ALL_SCOPES = tuple(TW.scopes_for(KINDS_ON))
rude = {"text": "RUDE WORDS"}
events_in = [
    told("channel.follow", {"user_name": "Bea_Q", "user_id": "9"}, "a1"),
    told("channel.subscribe", {"user_name": "Cal", "is_gift": False, "tier": "1000"}, "a2"),
    told("channel.subscription.gift", {"user_name": None, "is_anonymous": True, "total": 5}, "a3"),
    told("channel.subscription.message", {"user_name": "Dee", "message": rude}, "a4"),
    told("channel.cheer", {"user_name": "Eve", "bits": 100, "message": "RUDE WORDS"}, "a5"),
    told("channel.raid", {"from_broadcaster_user_name": "Fay", "viewers": 12}, "a6")]
hub, client, fake, clock, box = hub_for(KINDS_ON, [welcome("S1")] + events_in, ALL_SCOPES)
out = hub.tick(lambda: {})
asked = {row["type"]: row for row in asks(fake)}
check("each is asked for once, at the version Twitch names",
      {name: row["version"] for name, row in asked.items()} == {name: sub.version for name, sub in by_type.items()}
      and len(asks(fake)) == 6 and asked["channel.follow"]["version"] == "2", asks(fake))
check("follows name the reader as well", asked["channel.follow"]["condition"]
      == {"broadcaster_user_id": "42", "moderator_user_id": "42"}, asked["channel.follow"])
check("raids are the ones arriving", asked["channel.raid"]["condition"] == {"to_broadcaster_user_id": "42"})
check("all six reach the app", [item["alert"][0] for item in out if item.get("alert")] == list(by_type), out)
check("nothing a viewer wrote goes further than here", "RUDE" not in json.dumps(out), out)


class Told(Shown):
    twitch_alert = None

    def __init__(self):
        Shown.__init__(self)
        self.alerts = []
        self.twitch_alert = lambda name, event: self.alerts.append(SA.words_for(*SA.from_event(name, event)))


told_app = Told()
told_app._twitch = hub
app_class.take_twitch(told_app, True, json.dumps(out))
check("each goes to the alerts page in its own words", told_app.alerts == [
    "Bea Q has joined the crew", "Cal subscribed", "Someone gifted 5 subs", "Dee resubscribed",
    "Eve cheered 100 bits", "Fay raided with 12"], told_app.alerts)
check("and no name to the status line, which is logged", told_app.lines == [], told_app.lines)
line_was = hub.events
for key in KINDS_ON:
    box[key] = False
check("the app is called on while the line is open", hub.busy())
hub.tick(lambda: {})
check("every switch off again: the line is closed", hub.events is None and FakeWs.made[-1].closed and not hub.busy())

hub, client, fake, clock, box = hub_for({CC.SETTING: True}, [welcome("S1")], ALL_SCOPES)
hub.tick(lambda: {})
check("crew credit alone listens for its five and no cheers",
      sorted(row["type"] for row in asks(fake)) == sorted(set(by_type) - {"channel.cheer"}), asks(fake))

hub, client, fake, clock, box = hub_for({"stream_alert_follow": True}, [welcome("S1")], ("clips:edit",))
hub.tick(lambda: {})
check("signed in without the scope: nothing opened, and it says to sign in again",
      hub.events is None and hub.take_note() == "Sign in to Twitch again to allow: %s." % TW.ALERTS_LABEL)

# Refused, then signed in again: tried afresh, not left out until a restart.
hub, client, fake, clock, box = hub_for({"stream_alert_follow": True}, [welcome("S1")], ALL_SCOPES)
fake.refuse_types["channel.follow"] = 403
hub.tick(lambda: {})
gave_up = hub.events
check("refused: the line gives up", bool(gave_up.stopped))
clock.t += 6
hub.tick(lambda: {})
check("and is left alone while nothing has changed", hub.events is gave_up)
fake.refuse_types.clear()
client.tokens["obtained"] = clock.t
hub.ws_factory = scripted([welcome("S2")])
hub.tick(lambda: {})
check("a new sign-in tries again", hub.events is not gave_up and not hub.events.stopped
      and list(hub.events.held) == ["channel.follow"], hub.events.stopped)
client.tokens["user_id"] = "77"
hub.ws_factory = scripted([welcome("S3")])
before = hub.events
hub.tick(lambda: {})
check("another account gets a line of its own", hub.events is not before
      and asks(fake)[-1]["condition"]["broadcaster_user_id"] == "77")

print("== the horn ==")
import wave                                                 # noqa: E402
horn_dir = tempfile.mkdtemp(prefix="edsmt-horn-")
path = APP.RHN.horn_file(horn_dir)
with wave.open(path, "rb") as horn:
    frames, rate, shape = horn.getnframes(), horn.getframerate(), (horn.getnchannels(), horn.getsampwidth())
loud = max(abs(v) for v in APP.RHN.samples())
check("it is a short plain wave file, never louder than it should be",
      shape == (1, 2) and 1.0 < frames / rate < 4.0 and loud <= 0.73 * 32767, (shape, frames, rate, loud))
made_at = os.stat(path).st_mtime_ns
_horn = list(APP.RHN.samples())
_turns = {hz: abs(sum(v * complex(math.cos(6.283185 * hz * i / APP.RHN.RATE), math.sin(6.283185 * hz * i / APP.RHN.RATE))
                      for i, v in enumerate(_horn[11025:33075]))) for hz in (73.5, 155.0)}
check("it is the low ship's horn, with its echo", _turns[73.5] > 5 * _turns[155.0]
      and 3.5 < len(_horn) / APP.RHN.RATE < 4.0, (_turns, len(_horn)))
check("made once and kept", APP.RHN.horn_file(horn_dir) == path and os.stat(path).st_mtime_ns == made_at)
blocker = os.path.join(horn_dir, "a-file")
open(blocker, "w", encoding="utf-8").close()
check("a folder that cannot be written gives nothing, not a fault", APP.RHN.horn_file(blocker) == "")


class Speaker:
    played = []

    def say_file(self, wave_path):
        self.played.append(wave_path)
        return True


shown.voice, shown.point_audio = Speaker(), lambda speaker=None: True
check("with an audio device chosen the horn goes there",
      app_class.reward_horn(shown) is True and os.path.basename(Speaker.played[0]) == APP.RHN.FILE, Speaker.played)

print("== nothing secret is said, nothing is sent ==")
everything = []
for scopes, answers, refresh in ((("channel:manage:redemptions",), [], True),
                                 (("channel:manage:redemptions",), [401, 401], True),
                                 (("channel:manage:redemptions",), [401], False),
                                 (("channel:manage:redemptions",), [403], True),
                                 (("clips:edit",), [], True)):
    hub, client, fake, clock, box = hub_for(ALL_ON, script + [revocation(), WS.WsClosed(4001, "ACC1")], scopes)
    fake.sub_answers, fake.refresh_ok = list(answers), refresh
    shown = Shown()
    shown._twitch = hub
    for _ in range(3):
        app_class.take_twitch(shown, True, json.dumps(hub.tick(lambda: {})))
        clock.t += 6
    everything += shown.lines
    if hub.events is not None:
        everything += [hub.events.stopped] + hub.events.notes
check("lines were said in those runs", len(everything) >= 5, everything)
check("and no token is in any of them", not any(s in line for line in everything for s in SECRETS), everything)
with open(os.path.join(REPO, "twitchevents.py"), encoding="utf-8") as handle:
    source = handle.read()
check("the module never touches a token", "access_token" not in source and "refresh_token" not in source
      and "Authorization" not in source and "tokens" not in source)
check("it has no way to send down the line",
      not any(word in source for word in (".send(", "._send(", ".sendall(", "frame(", ".sock.send")))
check("and prints and logs nothing", "print(" not in source and "logging" not in source)
imports = sorted(set(line.split()[1].split(".")[0] for line in source.splitlines()
                     if line.startswith(("import ", "from "))))
check("standard library and EDSMT's own modules only",
      set(imports) <= {"collections", "json", "time", "wsclient", "twitchlink"}, imports)
check("no window code in it", "tkinter" not in source and "edsmt" not in imports)

print("\nFAILURES: %d" % len(fails))
raise SystemExit(1 if fails else 0)
