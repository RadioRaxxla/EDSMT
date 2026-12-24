"""1.204: the stream title helper - one press sets the Twitch stream title
from the session, by a pattern the commander can change. Against a fake
Twitch; nothing here touches the network.

    python tests/test_1204_twitchtitle.py
"""
import json
import os
import sys
import tempfile
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-twitchtitle-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

import twitchlink as TW   # noqa: E402
import edsmt as APP       # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


class Fake:
    def __init__(self):
        self.calls = []
        self.status = 204

    def request(self, method, url, headers=None, body=None, timeout=15):
        self.calls.append((method, url, dict(headers or {}), body))
        if urllib.parse.urlparse(url).path.endswith("/helix/channels"):
            return self.status, ""
        return 404, "{}"


def fresh(settings, scopes=("channel:manage:broadcast",)):
    fake = Fake()
    store = TW.TokenStore(tempfile.mkdtemp(dir=TMP))
    store.save({"access_token": "ACC", "refresh_token": "REF", "scopes": list(scopes),
                "user_id": "42", "login": "cmdr_x"})
    client = TW.Client(TW.CLIENT_ID, store, fake, clock=lambda: 1000.0)
    box = dict(APP.DEFAULT_SETTINGS, **settings)
    return TW.Hub(lambda: box, client, clock=lambda: 1000.0, ledger=TW.SubLedger()), fake


STATE = {"cmdr": "Jameson", "system": "Sol", "body": "Mercury", "doing": "Mining Painite, Platinum",
         "mining": ["Painite", "Platinum"], "tonnes_total": 120}

print("the words")
check("the standard pattern", TW.title_text(TW.TITLE_PATTERN, STATE)
      == "Elite Dangerous | Mining Painite, Platinum in the Rhino | CMDR Jameson",
      TW.title_text(TW.TITLE_PATTERN, STATE))
check("nothing being mined yet reads as surface mining",
      TW.title_text(TW.TITLE_PATTERN, {"cmdr": "Jameson"})
      == "Elite Dangerous | Surface mining in the Rhino | CMDR Jameson",
      TW.title_text(TW.TITLE_PATTERN, {"cmdr": "Jameson"}))
check("a name already starting CMDR is not doubled",
      TW.title_text("{cmdr}", {"cmdr": "CMDR Jameson"}) == "Jameson"
      and TW.title_text("CMDR {cmdr}", {"cmdr": "cmdr Jameson"}) == "CMDR Jameson")
check("every part can be used",
      TW.title_text("{mining} / {body} / {system} / {tonnes} t", STATE) == "Painite, Platinum / Mercury / Sol / 120 t")
check("an empty pattern falls back to the standard one",
      TW.title_text("  ", STATE) == TW.title_text(TW.TITLE_PATTERN, STATE))
check("a part nobody offers is left as typed, not an error",
      TW.title_text("{nonsense} {cmdr}", STATE) == "{nonsense} Jameson")
check("a broken pattern is not an error", TW.title_text("{cmdr", STATE) == "{cmdr")
check("never longer than Twitch allows", len(TW.title_text("x" * 400, STATE)) == TW.TITLE_MAX == 140)
check("control characters and runs of spaces are cleaned",
      TW.title_text("a\n\tb   {cmdr}", STATE) == "a b Jameson")
check("a hidden place is simply left out",
      TW.title_text("Mining | {body} | {cmdr}", {"body": "", "cmdr": "Jameson"}) == "Mining | | Jameson")

print("setting it")
hub, fake = fresh({"twitch_title": True})
result = hub.set_title("Elite Dangerous | Mining Painite")
call = fake.calls[-1]
check("one PATCH to the commander's own channel",
      call[0] == "PATCH" and call[1].endswith("/helix/channels?broadcaster_id=42"), call[:2])
check("carrying only the title", json.loads(call[3]) == {"title": "Elite Dangerous | Mining Painite"})
check("signed by the commander and the application",
      call[2].get("Authorization") == "Bearer ACC" and call[2].get("Client-Id") == TW.CLIENT_ID)
check("it says what the title now is", result == {"ok": True, "what": "Stream title",
                                                 "detail": "Elite Dangerous | Mining Painite"}, result)
hub, fake = fresh({"twitch_title": False})
check("switched off: nothing is sent", hub.set_title("x") is None and fake.calls == [])
hub, fake = fresh({"twitch_title": True})
check("an empty title is not sent", hub.set_title("   ") is None and fake.calls == [])
hub, fake = fresh({"twitch_title": True}, scopes=("clips:edit",))
result = hub.set_title("x")
check("without the permission it asks for a new sign-in and sends nothing",
      result["ok"] is False and "Sign in" in result["detail"] and fake.calls == [], result)
hub, fake = fresh({"twitch_title": True})
fake.status = 400
check("a refusal is said plainly", hub.set_title("x")["ok"] is False)

print("settings and wiring")
check("off as standard, with the pattern", APP.DEFAULT_SETTINGS.get("twitch_title") is False
      and APP.DEFAULT_SETTINGS.get("twitch_title_pattern") == TW.TITLE_PATTERN)
check("each has a tip", "twitch_title" in APP.SETTING_TIPS and "twitch_title_pattern" in APP.SETTING_TIPS)
check("the switch needs the one permission",
      TW.scopes_for({"twitch_title": True}) == ["channel:manage:broadcast"])
src = open(os.path.join(REPO, "edsmt.py"), encoding="utf-8").read()
check("Settings has the pattern and a button",
      '_entry(body, "twitch_title_pattern"' in src and "self.app.twitch_set_title()" in src)
part = src[src.index("    def twitch_set_title("):src.index("    def twitch_set_title(") + 1500]
check("the title is made from what a stream may see", "self.stream_now(" in part and "TW.title_text(" in part)
check("and sent from the worker, never the window", "self.worker.submit(TW.TAG" in part)
check("nothing sets the title by itself",
      src.count("hub.set_title(") == 1 and "set_title" not in src[src.index("    def follow_twitch("):src.index("    def take_twitch(")])

print()
print("FAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
