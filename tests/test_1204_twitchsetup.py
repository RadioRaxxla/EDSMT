"""1.204: Twitch works out of the box - the application id is built in, the
sign-in opens Twitch's own page instead of putting a code on the status
line, signing out ends it on Twitch's side too, a "live and mining" post
waits for a live stream, and the sign-in never reaches a log or a bundle.
Nothing here touches the network.

    python tests/test_1204_twitchsetup.py
"""
import json
import os
import re
import sys
import tempfile
import urllib.parse
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-twitchsetup-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

import supportbundle as SB   # noqa: E402
import twitchlink as TW      # noqa: E402
import edsmt as APP          # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


class Fake:
    """Twitch's id and api servers, by the shapes in its documentation."""

    def __init__(self):
        self.calls = []
        self.token_answer = (400, {"status": 400, "message": "authorization_pending"})
        self.live = False
        self.revoke_status = 200

    def request(self, method, url, headers=None, body=None, timeout=15):
        headers = headers or {}
        self.calls.append((method, url, dict(headers), body))
        path = urllib.parse.urlparse(url).path
        if path.endswith("/oauth2/device"):
            return 200, json.dumps({"device_code": "DEVCODE99", "expires_in": 1800, "interval": 5,
                                    "user_code": "WXYZQRST",
                                    "verification_uri": "https://www.twitch.tv/activate?device-code=WXYZQRST"})
        if path.endswith("/oauth2/token"):
            return self.token_answer[0], json.dumps(self.token_answer[1])
        if path.endswith("/oauth2/revoke"):
            return self.revoke_status, ""
        if path.endswith("/helix/users"):
            return 200, json.dumps({"data": [{"id": "42", "login": "Cmdr_X"}]})
        if path.endswith("/helix/streams"):
            rows = [{"id": "1", "user_id": "42", "type": "live"}] if self.live else []
            return 200, json.dumps({"data": rows})
        if path.endswith("/helix/chat/messages"):
            return 200, json.dumps({"data": [{"message_id": "m", "is_sent": True}]})
        return 404, "{}"

    def paths(self):
        return [urllib.parse.urlparse(u).path for _, u, _, _ in self.calls]


def signed_in_client(fake, folder, clock=None):
    store = TW.TokenStore(folder)
    store.save({"access_token": "ACCESSTOKEN1234", "refresh_token": "REFRESHTOKEN5678",
                "scopes": ["user:write:chat"], "user_id": "42", "login": "cmdr_x"})
    return TW.Client(TW.CLIENT_ID, store, fake, clock=clock or (lambda: 1000.0))


print("the application id is built in")
cid = APP.DEFAULT_SETTINGS.get("twitch_client_id")
check("the default settings carry an application id", bool(cid) and cid == TW.CLIENT_ID, repr(cid))
check("it has the shape of a Twitch application id", bool(re.fullmatch(r"[a-z0-9]{30}", TW.CLIENT_ID or "")))
check("a client made from the defaults is set up",
      TW.Client(cid, None, Fake()).configured)
check("every Twitch switch is still off by default",
      not TW.features_on(APP.DEFAULT_SETTINGS))
check("no client secret is named anywhere in the module",
      "client_secret" not in open(os.path.join(REPO, "twitchlink.py"), encoding="utf-8").read())

print("waiting for the commander to approve")
fake = Fake()
folder = os.path.join(TMP, "a")
client = TW.Client(TW.CLIENT_ID, TW.TokenStore(folder), fake, clock=lambda: 1000.0)
device = client.device_start(["clips:edit"])
check("a code is given", bool(device) and device["device_code"] == "DEVCODE99")
check("the first request sends the id and the scopes, and nothing else",
      urllib.parse.parse_qs(fake.calls[0][3].decode()) == {"client_id": [TW.CLIENT_ID], "scopes": ["clips:edit"]})
check("not yet approved reads as waiting", client.device_poll(device) == ("pending", None))
fake.token_answer = (400, {"status": 400, "message": "invalid device code"})
state, why = client.device_poll(device)
check("a spent code ends the wait", state == "failed", (state, why))
fake.token_answer = (200, {"access_token": "ACCESSTOKEN1234", "refresh_token": "REFRESHTOKEN5678",
                           "expires_in": 14000, "scope": ["clips:edit"], "token_type": "bearer"})
check("approved signs in", client.device_poll(device) == ("ok", None) and client.signed_in)
check("the login is kept in lower case", client.login == "cmdr_x")
check("where to approve is Twitch's own page, with the code in it",
      TW.approve_page(device) == "https://www.twitch.tv/activate?device-code=WXYZQRST")
check("a page that is not Twitch's is never opened",
      TW.approve_page({"verification_uri": "https://example.com/activate?device-code=X"}) == TW.ACTIVATE_PAGE
      and TW.approve_page({"verification_uri": "http://www.twitch.tv/activate"}) == TW.ACTIVATE_PAGE
      and TW.approve_page({}) == TW.ACTIVATE_PAGE)

print("signing out ends it on Twitch's side too")
fake = Fake()
folder = os.path.join(TMP, "b")
client = signed_in_client(fake, folder)
client.sign_out()
revokes = [c for c in fake.calls if c[1].endswith("/oauth2/revoke")]
check("Twitch is asked to revoke", len(revokes) == 1)
form = urllib.parse.parse_qs(revokes[0][3].decode()) if revokes else {}
check("with the id and the token",
      form == {"client_id": [TW.CLIENT_ID], "token": ["ACCESSTOKEN1234"]}, form)
check("the token file is gone", not os.path.exists(os.path.join(folder, TW.TOKEN_FILE)))
check("and the client is signed out", not client.signed_in)
fake = Fake()
fake.revoke_status = 0
client = signed_in_client(fake, os.path.join(TMP, "c"))
client.sign_out()
check("with no connection it still signs out here", not client.signed_in)

print("a live post waits for a live stream")
fake = Fake()
now = [1000.0]
client = signed_in_client(fake, os.path.join(TMP, "d"), clock=lambda: now[0])
settings = dict(APP.DEFAULT_SETTINGS, twitch_announce=True)
hub = TW.Hub(lambda: settings, client, clock=lambda: now[0], ledger=TW.SubLedger())
check("offline: nothing is posted", hub.announce_live("Jameson", True) is None
      and "/helix/chat/messages" not in fake.paths())
asked = fake.paths().count("/helix/streams")
hub.announce_live("Jameson", True)
check("and Twitch is not asked again within the minute", fake.paths().count("/helix/streams") == asked)
fake.live = True
now[0] += TW.LIVE_CHECK_S + 1
result = hub.announce_live("Jameson", True)
check("live: the post is made", bool(result) and result.get("ok") and "/helix/chat/messages" in fake.paths())
check("once only", hub.announce_live("Jameson", True) is None)
check("the live check asks for the commander's own channel",
      any(u.endswith("/helix/streams?user_id=42") for _, u, _, _ in fake.calls))

print("the sign-in never reaches a log or a bundle")
data = os.path.join(TMP, "appdata", "bundle-data")
os.makedirs(data, exist_ok=True)
TW.TokenStore(data).save({"access_token": "ACCESSTOKEN1234", "refresh_token": "REFRESHTOKEN5678",
                          "scopes": [], "login": "cmdr_x"})
secrets = SB.file_secrets(data)
check("both tokens are known as secrets", set(secrets) == {"ACCESSTOKEN1234", "REFRESHTOKEN5678"}, secrets)
check("a folder with no sign-in has none", SB.file_secrets(os.path.join(TMP, "nothing")) == [])
with open(os.path.join(data, "crash.log"), "w", encoding="utf-8") as out:
    out.write("Authorization: Bearer ACCESSTOKEN1234\nrefresh REFRESHTOKEN5678 failed\n")
with open(os.path.join(data, SB.APP_LOG), "w", encoding="utf-8") as out:
    out.write("12:00 Twitch: sent ACCESSTOKEN1234\n")
path = SB.make_bundle(os.path.join(TMP, "out"), data, dict(APP.DEFAULT_SETTINGS), "1.204", "test")
with zipfile.ZipFile(path) as bundle:
    names = bundle.namelist()
    everything = "\n".join(bundle.read(n).decode("utf-8", "replace") for n in names)
check("the token file is not in a bundle", TW.TOKEN_FILE not in names, names)
check("neither token is in any file of a bundle",
      "ACCESSTOKEN1234" not in everything and "REFRESHTOKEN5678" not in everything)
check("the bundle's own words say so", any("Twitch" in words for words in SB.NEVER_WORDS))
check("a start backup takes no token file",
      not TW.TOKEN_FILE.endswith(tuple(__import__("startbackup").KINDS)))

print("wiring")
src = open(os.path.join(REPO, "edsmt.py"), encoding="utf-8").read()
take = src[src.index("    def take_twitch("):src.index("    def take_twitch(") + 2600]
check("the code is not put on the status line", "user_code" not in take, "take_twitch names user_code")
check("Twitch's page is opened instead", "TW.approve_page(" in take and "open_link(" in take)
check("with the page open the words carry no code",
      "WXYZQRST" not in TW.sign_in_words(device, True) and "browser" in TW.sign_in_words(device, True))
check("with no browser the code is given, to enter by hand",
      "WXYZQRST" in TW.sign_in_words(device, False) and "twitch.tv/activate" in TW.sign_in_words(device, False))
scrub = src[src.index("    def without_secrets("):src.index("    def without_secrets(") + 700]
check("the status line and crash log lose the tokens too", "SB.file_secrets(" in scrub)
check("Settings no longer asks for an application id",
      '_entry(body, "twitch_client_id"' not in src)
check("no wording says an id must be typed in",
      "ships without one" not in src and "type it in" not in src.lower())

print()
print("FAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
