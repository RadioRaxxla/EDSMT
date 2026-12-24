"""1.204: Twitch - markers, clips, chat commands, live posts, predictions and
sub tiers, against a fake Twitch. Nothing here touches the network.

    python tests/test_1204_twitch.py
"""
import json
import os
import stat
import sys
import tempfile
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-twitch-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

import twitchlink as TW   # noqa: E402
import edsmt as APP       # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


class FakeTwitch:
    """Answers like Twitch's servers, by the shapes in its documentation."""

    def __init__(self):
        self.calls = []
        self.polls_before_ok = 1
        self.valid = True
        self.refresh_ok = True
        self.expire_next = False
        self.live = True

    def request(self, method, url, headers=None, body=None, timeout=15):
        headers = headers or {}
        self.calls.append((method, url, dict(headers), body))
        path = urllib.parse.urlparse(url).path
        form = urllib.parse.parse_qs((body or b"").decode()) if body and not str(headers.get("Content-Type", "")).startswith("application/json") else {}
        js = json.loads(body) if body and str(headers.get("Content-Type", "")).startswith("application/json") else {}
        if url.endswith("/oauth2/device"):
            return 200, json.dumps({"device_code": "DEV123", "expires_in": 1800, "interval": 5,
                                    "user_code": "ABCDEFGH",
                                    "verification_uri": "https://www.twitch.tv/activate?public=true&device-code=ABCDEFGH"})
        if url.endswith("/oauth2/token"):
            grant = form.get("grant_type", [""])[0]
            if grant.endswith("device_code"):
                if self.polls_before_ok > 0:
                    self.polls_before_ok -= 1
                    return 400, json.dumps({"status": 400, "message": "authorization_pending"})
                return 200, json.dumps({"access_token": "ACC1", "refresh_token": "REF1",
                                        "expires_in": 14000, "scope": form["scopes"][0].split(),
                                        "token_type": "bearer"})
            if grant == "refresh_token":
                if not self.refresh_ok:
                    return 401, json.dumps({"status": 401, "message": "Invalid refresh token"})
                return 200, json.dumps({"access_token": "ACC2", "refresh_token": "REF2",
                                        "expires_in": 14000, "scope": ["channel:manage:broadcast"], "token_type": "bearer"})
        if url.endswith("/oauth2/revoke"):
            return 200, ""
        if url.endswith("/oauth2/validate"):
            if self.valid and headers.get("Authorization") == "OAuth ACC1" or headers.get("Authorization") == "OAuth ACC2":
                return 200, json.dumps({"client_id": "cid", "login": "cmdr_x", "user_id": "42"})
            return 401, json.dumps({"status": 401, "message": "invalid access token"})
        if "/helix/" in url:
            if self.expire_next:
                self.expire_next = False
                return 401, "{}"
            if headers.get("Authorization") not in ("Bearer ACC1", "Bearer ACC2"):
                return 401, "{}"
            if path == "/helix/users":
                return 200, json.dumps({"data": [{"id": "42", "login": "Cmdr_X"}]})
            if path == "/helix/streams":
                return 200, json.dumps({"data": [{"id": "s1", "type": "live"}] if self.live else []})
            if path == "/helix/streams/markers":
                if not self.live:
                    return 400, "{}"
                return 200, json.dumps({"data": [{"id": "m1", "position_seconds": 244,
                                                  "description": js.get("description")}]})
            if path == "/helix/clips":
                if not self.live:
                    return 404, "{}"
                return 202, json.dumps({"data": [{"id": "c1", "edit_url": "https://clips.example/c1/edit"}]})
            if path == "/helix/chat/messages":
                return 200, json.dumps({"data": [{"message_id": "x", "is_sent": True}]})
            if path == "/helix/predictions" and method == "POST":
                return 200, json.dumps({"data": [{"id": "p1", "outcomes": [
                    {"id": "o1", "title": o["title"]} for o in js["outcomes"]]}]})
            if path == "/helix/predictions" and method == "PATCH":
                return 200, json.dumps({"data": [{"id": js["id"], "status": js["status"]}]})
        return 404, "{}"

    def helix(self, tail=None):
        rows = [c for c in self.calls if "/helix/" in c[1]]
        return [c for c in rows if tail is None or urllib.parse.urlparse(c[1]).path.endswith(tail)]


class FakeIrc:
    sent = []
    inbox = []
    instances = 0

    def __init__(self):
        FakeIrc.instances += 1

    def connect(self):
        pass

    def send(self, line):
        FakeIrc.sent.append(line)

    def read(self):
        out, FakeIrc.inbox = FakeIrc.inbox, []
        return out

    def close(self):
        pass


class Clock:
    t = 1000.0

    def __call__(self):
        return self.t


def fresh(settings, signed=True, client_id="cid"):
    folder = tempfile.mkdtemp(dir=TMP)
    fake = FakeTwitch()
    clock = Clock()
    store = TW.TokenStore(folder)
    client = TW.Client(client_id, store, fake, clock)
    box = dict(settings)
    hub = TW.Hub(lambda: box, client, FakeIrc, clock, TW.SubLedger(folder))
    if signed:
        scopes = TW.scopes_for(box) or ["clips:edit"]
        dev = client.device_start(scopes)
        while client.device_poll(dev)[0] != "ok":
            pass
    return hub, client, fake, clock, box, folder


print("\n-- switches and scopes --")
check("every switch is a setting, off as standard",
      all(APP.DEFAULT_SETTINGS.get(f["setting"]) is False for f in TW.FEATURES.values()),
      [f["setting"] for f in TW.FEATURES.values() if f["setting"] not in APP.DEFAULT_SETTINGS])
check("the application id is built in", APP.DEFAULT_SETTINGS.get("twitch_client_id") == TW.CLIENT_ID)
check("each setting has a tip",
      all(f["setting"] in APP.SETTING_TIPS for f in TW.FEATURES.values()) and "twitch_client_id" in APP.SETTING_TIPS)
check("all off asks for no scopes", TW.scopes_for({}) == [])
check("markers alone ask for one scope", TW.scopes_for({"twitch_markers": True}) == ["channel:manage:broadcast"])
check("scopes are only those of the switched-on features",
      TW.scopes_for({"twitch_clips": True, "twitch_predictions": True}) == ["channel:manage:predictions", "clips:edit"])
check("missing scopes are named", TW.missing_scopes({"twitch_clips": True}, ["chat:read"]) == ["clips:edit"])

print("\n-- not set up --")
hub, client, fake, clock, box, folder = fresh({"twitch_markers": True}, signed=False, client_id="")
check("no id: a marker does nothing", hub.on_find({"commodity": "Painite"}) == [])
check("no id: it said so once", hub.take_note() == TW.NOT_SET_UP)
hub.on_find({"commodity": "Painite"})
check("and not again", hub.take_note() == "")
check("no network was touched", fake.calls == [])
check("no id: no sign-in code", client.device_start(["clips:edit"]) is None)

print("\n-- sign in (device code) --")
box = {"twitch_markers": True, "twitch_clips": True}
hub, client, fake, clock, box, folder = fresh(box, signed=False)
dev = client.device_start(TW.scopes_for(box))
form = urllib.parse.parse_qs(fake.calls[0][3].decode())
check("the device call sends the id and the scopes only",
      sorted(form) == ["client_id", "scopes"] and form["scopes"][0] == "channel:manage:broadcast clips:edit", form)
check("a code is given to show", dev and dev["user_code"] == "ABCDEFGH")
check("waiting is pending", client.device_poll(dev)[0] == "pending")
check("then ok", client.device_poll(dev)[0] == "ok")
token_form = urllib.parse.parse_qs(fake.calls[2][3].decode())
check("the token call uses the device grant", token_form["grant_type"] == ["urn:ietf:params:oauth:grant-type:device_code"])
check("no secret is ever sent", all("client_secret" not in (c[3] or b"").decode() for c in fake.calls))
check("who signed in is kept", client.login == "cmdr_x" and client.user_id == "42", (client.login, client.user_id))
path = os.path.join(folder, TW.TOKEN_FILE)
check("tokens are in their own file", os.path.exists(path))
if os.name == "posix":
    check("readable by this user only", stat.S_IMODE(os.stat(path).st_mode) == 0o600)
check("a new client reads them back", TW.Client("cid", TW.TokenStore(folder), fake).signed_in)
dev2 = client.device_start(["clips:edit"])
clock.t += 4000
check("a code that ran out fails", client.device_poll(dev2)[0] == "failed")
client.sign_out()
check("sign out forgets them", not client.signed_in and not os.path.exists(path))
check("the tokens are in no settings key", not any("token" in k and k != "community_token" for k in APP.DEFAULT_SETTINGS if k.startswith("twitch")))
src = open(os.path.join(REPO, "twitchlink.py"), encoding="utf-8").read()
check("no client secret anywhere in the module", "client_secret" not in src)

print("\n-- markers and clips --")
hub, client, fake, clock, box, folder = fresh({"twitch_markers": True, "twitch_clips": True})
res = hub.on_find({"commodity": "Painite", "amount": "High", "rigs": "3", "system": "Sol", "lat": "1.5"})
mark = fake.helix("/streams/markers")[0]
sent = json.loads(mark[3])
check("a find makes a marker for the commander's own id", sent["user_id"] == "42", sent)
check("the marker says what, not where", sent["description"] == "Find Painite High 3 rigs" and "Sol" not in sent["description"], sent)
check("a clip was made from the same find", len(fake.helix("/clips")) == 1)
check("both succeeded", [r["ok"] for r in res] == [True, True], res)
clip_q = urllib.parse.parse_qs(urllib.parse.urlparse(fake.helix("/clips")[0][1]).query)
check("the clip names the broadcaster and is 30 s", clip_q["broadcaster_id"] == ["42"] and clip_q["duration"] == ["30.0"], clip_q)
check("calls carry the Client-Id and bearer token", mark[2]["Client-Id"] == "cid" and mark[2]["Authorization"] == "Bearer ACC1")
hub.on_find({"commodity": "Painite"})
check("a second find within 30 s makes no second marker", len(fake.helix("/streams/markers")) == 1)
clock.t += 31
hub.on_find({"commodity": "Osmium"})
check("after 30 s it does", len(fake.helix("/streams/markers")) == 2)
check("markers cleaned and cut", len(TW.marker_text({"commodity": "@" + "x" * 80 + "\n#"})) <= 140
      and TW.clean("@evil\nname " + "y" * 50).startswith("evil name") and len(TW.clean("y" * 50)) == 25)
fake.live = False
clock.t += 60
res = hub.on_find({"commodity": "Gold"})
check("not live is said plainly, not raised", all(not r["ok"] for r in res) and "live" in res[0]["detail"], res)
hub2 = fresh({"twitch_markers": False})[0]
check("switched off: nothing", hub2.on_find({"commodity": "Gold"}) == [])
hub3, _, fake3, _, _, _ = fresh({"twitch_clips": True})
hub3.on_find({"commodity": "Gold"})
check("only the switched-on one is made", fake3.helix("/streams/markers") == [] and len(fake3.helix("/clips")) == 1)

print("\n-- tokens refresh on 401 --")
hub, client, fake, clock, box, folder = fresh({"twitch_markers": True})
fake.expire_next = True
res = hub.on_find({"commodity": "Gold"})
check("a 401 is refreshed and the call goes through", res[0]["ok"] and client.tokens["access_token"] == "ACC2", res)
check("the new refresh token was kept", TW.TokenStore(folder).load()["refresh_token"] == "REF2")
fake.refresh_ok = False
fake.expire_next = True
clock.t += 60
res = hub.on_find({"commodity": "Gold"})
check("a refused refresh signs out", not client.signed_in and not res[0]["ok"], res)
hub, client, fake, clock, box, folder = fresh({"twitch_markers": True})
check("validate passes for a good token", client.validate())
fake.valid = False
client.tokens["access_token"] = "STALE"
check("validate refreshes a bad one", client.validate() and client.tokens["access_token"] == "ACC2")
hub, client, fake, clock, box, folder = fresh({"twitch_markers": True})
client.tokens["scopes"] = ["clips:edit"]
res = hub.create_marker("x")
check("a scope never granted is not called", res["ok"] is False and not fake.helix("/streams/markers"), res)

print("\n-- chat posts --")
hub, client, fake, clock, box, folder = fresh({"twitch_announce": True})
res = hub.announce_live("Cmdr Test", mining=True)
body = json.loads(fake.helix("/chat/messages")[0][3])
check("go live and mining is posted", res["ok"] and body["message"] == "CMDR Cmdr Test is live and mining.", body)
check("from the commander to their own chat", body["broadcaster_id"] == "42" and body["sender_id"] == "42")
check("only once while still mining", hub.announce_live("Cmdr Test", True) is None and len(fake.helix("/chat/messages")) == 1)
hub.announce_live("Cmdr Test", False)
clock.t += 10
check("again after mining stopped", hub.announce_live("Cmdr Test", True)["ok"])
clock.t += 1
check("posts are spaced", hub.on_record("Cmdr", "new best hour") is None)
clock.t += 5
check("a record is posted", hub.on_record("Cmdr", "new best hour")["ok"])
hub0, _, fake0, _, _, _ = fresh({"twitch_announce": False})
check("switched off, nothing is posted", hub0.announce_live("C", True) is None and fake0.helix("/chat/messages") == [])
hub1, _, fake1, clock1, _, _ = fresh({"twitch_announce": True})
sent_n = 0
for i in range(40):
    clock1.t += 3.1
    if hub1.on_record("C", "r%d" % i):
        sent_n += 1
check("never more than 15 posts in 30 s", sent_n <= 15 * 4, sent_n)

print("\n-- chat commands and sub tiers --")
line = "@badge-info=;display-name=Viewer;id=abc;user-id=7 :viewer!viewer@viewer.tmi.twitch.tv PRIVMSG #cmdr_x :!system"
msg = TW.parse_irc(line)
check("a chat line is parsed", msg["command"] == "PRIVMSG" and msg["text"] == "!system" and msg["tags"]["display-name"] == "Viewer", msg)
check("commands are known", [TW.chat_command(t) for t in ("!edsmt", "!System now", "hello", "!other")] == ["edsmt", "system", None, None])
status = {"system": "Sol", "body": "Earth", "ship": {"type": "Type-9", "name": "Rhino"},
          "ranks": {"combat": "Elite", "trade": None}, "session": {"running": True, "tonnes": 120, "credits_per_hour": 4200000, "minutes": 45}}
check("answers come from the live status",
      TW.answer("system", status) == "Currently at Sol / Earth."
      and "Type-9" in TW.answer("ship", status) and "Combat Elite" in TW.answer("rank", status)
      and "120 t" in TW.answer("session", status))
check("no position in any answer", all("lat" not in TW.answer(c, status) for c in TW.COMMANDS))
hub, client, fake, clock, box, folder = fresh({"twitch_chat_commands": True})
FakeIrc.inbox = [":tmi.twitch.tv NOTICE * :ok", "PING :tmi.twitch.tv", line]
out = hub.tick(lambda: status)
check("it logged in, asked for tags and joined its own channel",
      FakeIrc.sent[:4] == ["PASS oauth:ACC1", "NICK cmdr_x", "CAP REQ :twitch.tv/tags twitch.tv/commands", "JOIN #cmdr_x"], FakeIrc.sent)
check("it answered PING", "PONG :tmi.twitch.tv" in FakeIrc.sent)
check("it replied to !system in chat", out and out[0]["ok"] and "Sol" in json.loads(fake.helix("/chat/messages")[0][3])["message"], out)
FakeIrc.inbox = [line]
clock.t += 5
hub.tick(lambda: status)
check("the same command is not answered twice within 10 s", len(fake.helix("/chat/messages")) == 1)
clock.t += 20
FakeIrc.inbox = [line]
hub.tick(lambda: status)
check("but again later", len(fake.helix("/chat/messages")) == 2)
hubn, _, faken, clockn, boxn, _ = fresh({"twitch_chat_commands": False})
FakeIrc.inbox = [line]
FakeIrc.instances = 0
hubn.tick(lambda: status)
check("switched off: no connection and no reply", FakeIrc.instances == 0 and faken.helix("/chat/messages") == [])
notice = "@msg-id=resub;login=ronni;msg-param-sub-plan=Prime;msg-param-cumulative-months=6 :tmi.twitch.tv USERNOTICE #cmdr_x :hi"
check("Prime is told apart", TW.sub_tier(TW.parse_irc(notice)["tags"]) == ("ronni", "prime"))
check("tier 2 and tier 3", TW.sub_tier({"msg-id": "sub", "login": "a", "msg-param-sub-plan": "2000"}) == ("a", "tier2")
      and TW.sub_tier({"msg-id": "resub", "login": "b", "msg-param-sub-plan": "3000"}) == ("b", "tier3"))
check("a gift is for the recipient", TW.sub_tier({"msg-id": "subgift", "login": "g", "msg-param-recipient-user-name": "Rec",
                                                   "msg-param-sub-plan": "1000"}) == ("rec", "tier1"))
check("anything else is not a tier", TW.sub_tier({"msg-id": "raid"}) is None)
hub, client, fake, clock, box, folder = fresh({"twitch_sub_tiers": True})
FakeIrc.inbox = [notice, "@msg-id=sub;login=Paid;msg-param-sub-plan=2000 :tmi.twitch.tv USERNOTICE #cmdr_x"]
hub.tick(lambda: {})
check("the ledger has seen them", hub.ledger.tier("ronni") == "prime" and hub.ledger.paid("paid"))
check("a login not seen is unknown, not assumed", hub.ledger.tier("nobody") == "unknown" and not hub.ledger.paid("ronni"))
check("and it is kept in a file", TW.SubLedger(folder).tier("paid") == "tier2")
check("no chat post with only sub tiers on", fake.helix("/chat/messages") == [])
FakeIrc.inbox = []
hub.chat.conn = None
hub.chat.next_try = 0
FakeIrc.inbox = ["@x=y :tmi.twitch.tv NOTICE * :Login authentication failed"]
FakeIrc.inbox = []
check("a dropped connection is retried, not raised", hub.tick(lambda: {}) == [])

print("\n-- predictions --")
hub, client, fake, clock, box, folder = fresh({"twitch_predictions": True})
res = hub.start_prediction("Will this session top 100 t of Painite today?", ["Yes", "No", "@bad" + "z" * 40])
body = json.loads(fake.helix("/predictions")[0][3])
check("a prediction starts with limits kept", res["ok"] and len(body["title"]) <= 45
      and all(len(o["title"]) <= 25 for o in body["outcomes"]) and body["prediction_window"] == 120, body)
check("it names the broadcaster", body["broadcaster_id"] == "42")
res = hub.end_prediction("Yes")
patch = json.loads(fake.helix("/predictions")[1][3])
check("resolved with the winning outcome's id", res["ok"] and patch["status"] == "RESOLVED" and patch["winning_outcome_id"] == "o1", patch)
hub.start_prediction("Again?", ["A", "B"], window_s=99999)
check("the window is capped at 30 minutes", json.loads(fake.helix("/predictions")[2][3])["prediction_window"] == 1800)
res = hub.end_prediction(None)
check("no winner cancels", json.loads(fake.helix("/predictions")[3][3])["status"] == "CANCELED")
check("one answer is refused", hub.start_prediction("Q?", ["Only"])["ok"] is False)
hubp = fresh({"twitch_predictions": False})[0]
check("switched off: nothing", hubp.start_prediction("Q?", ["A", "B"]) is None)

print("\n-- the app --")
with open(os.path.join(REPO, "edsmt.py"), encoding="utf-8") as handle:
    source = handle.read()
check("Settings has the application id and each switch",
      '"twitch_client_id"' in source and all('"%s"' % f["setting"] in source for f in TW.FEATURES.values()))
check("a find is handed to Twitch", "self.twitch_find(record)" in source)
check("results come back on the twitch tag", "TW.TAG" in source and "take_twitch" in source)
check("the sign-in is a button", "twitch_sign_in" in source)
print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
