"""1.204 (row 677): a flight log to EDSM, off unless switched on, by its rules.
No request leaves this test: the network is a stand-in.

    xvfb-run -a -s "-screen 0 1920x1200x24" python3.12 tests/test_1204_edsm.py
"""
import faulthandler
import json
import os
import sys
import tempfile
import time

faulthandler.dump_traceback_later(300, exit=True)
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-edsm-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["XDG_DATA_HOME"] = os.path.join(TMP, "xdg")
os.environ["HOME"] = TMP

import edsmsend as ES       # noqa: E402
import journal as J         # noqa: E402
import settingsfile as SFL  # noqa: E402
import supportbundle as SB  # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else "   <-- %s" % (extra,)))
    if not cond:
        fails.append(label)



NOW = time.time()


def stamp(ago=10):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(NOW - ago))


HEADER = {"timestamp": stamp(), "event": "Fileheader", "part": 1, "gameversion": "4.5.0.0", "build": "r1/r0 "}
LOAD = {"timestamp": stamp(), "event": "LoadGame", "Commander": "Quill", "ShipID": 7, "Credits": 5}
JUMP = {"timestamp": stamp(), "event": "FSDJump", "StarSystem": "Ega", "SystemAddress": 11, "StarPos": [1.0, 2.0, 3.0]}
SCAN = {"timestamp": stamp(), "event": "Scan", "BodyName": "Ega 1", "SystemAddress": 11, "BodyID": 1}
DOCK = {"timestamp": stamp(), "event": "Docked", "StarSystem": "Ega", "SystemAddress": 11, "MarketID": 9,
        "StationName": "Fair Port"}


def tracker(*events):
    made = ES.Tracker()
    for event in events:
        made.see(event, now=NOW)
    return made


print("== what is sent ==")
t = tracker(HEADER, LOAD)
line = t.see(JUMP, now=NOW)["line"]
check("the line as the game wrote it", all(line[k] == v for k, v in JUMP.items()))
check("with the state EDSM asks for", line["_systemName"] == "Ega" and line["_systemAddress"] == 11
      and line["_systemCoordinates"] == [1.0, 2.0, 3.0] and line["_shipId"] == 7 and line["_marketId"] is None, line)
check("the game's own line is not changed", "_systemName" not in JUMP)
line = t.see(DOCK, now=NOW)["line"]
check("docked says the station", line["_marketId"] == 9 and line["_stationName"] == "Fair Port")
t.see({"event": "Undocked", "timestamp": stamp()}, now=NOW)
check("undocked forgets it", t.see(SCAN, now=NOW)["line"]["_stationName"] is None)
odd = t.see(dict(SCAN, SystemAddress=99), now=NOW)["line"]
check("a scan of another system claims no system", odd["_systemName"] is None and odd["_systemAddress"] is None)
for name in ("MarketSell", "Cargo", "Materials", "SendText", "ReceiveText", "MissionAccepted", "LoadGame",
             "MiningRefined", "Friends", "Loadout"):
    check("never %s" % name, tracker(HEADER, LOAD, JUMP).see({"event": name, "timestamp": stamp(),
                                                              "Commander": "Quill"}, now=NOW) is None)

print("== when nothing is ==")
check("an old journal", tracker(HEADER, LOAD).see(dict(JUMP, timestamp=stamp(3600)), now=NOW) is None)
check("the legacy game", tracker(dict(HEADER, gameversion="3.8.0.1"), LOAD).see(JUMP, now=NOW) is None)
check("a beta", tracker(dict(HEADER, gameversion="4.6.0.0 Beta 1"), LOAD).see(JUMP, now=NOW) is None)
check("before the game says who you are", tracker(HEADER).see(JUMP, now=NOW) is None)
crew = tracker(HEADER, LOAD, {"event": "JoinACrew", "Captain": "Somebody"})
check("in another commander's crew", crew.see(JUMP, now=NOW) is None)
crew.see({"event": "QuitACrew", "Captain": "Somebody"}, now=NOW)
check("and it carries on afterwards", crew.see(JUMP, now=NOW) is not None)
check("the journal reader reads every event it needs", all(not J.skipped(n) for n in ES.EVENTS),
      [n for n in ES.EVENTS if J.skipped(n)])

print("== batches ==")


def item(event=JUMP, cmdr="Quill"):
    return {"cmdr": cmdr, "gameversion": "4.5.0.0", "gamebuild": "r1/r0 ", "line": dict(event)}


box = ES.Outbox()
box.add(item())
check("nothing goes before EDSM's list has come", box.take(NOW) is None and box.wants_list(NOW))
check("the list is not asked for over and over", not box.wants_list(NOW + 5) and box.wants_list(NOW + 130))
check("an answer that is no list is not one", not box.take_list("<html>") and not box.take_list("{}"))
box.add(item(SCAN))
check("the list is taken, and what is on it dropped", box.take_list('["Scan", "Music"]') and len(box.items) == 1
      and box.add(item(SCAN)) is False)
box.add(item(DOCK))
box.add(item(JUMP, cmdr="Other"))
batch = box.take(NOW)
check("one commander's lines in one request", [i["cmdr"] for i in batch] == ["Quill", "Quill"], batch)
check("one request at a time", box.take(NOW + 100) is None)
check("100: sent and counted", box.result(100, NOW) == "sent" and box.sent == 2)
check("no sooner than the batch time", box.take(NOW + 5) is None and box.take(NOW + ES.BATCH_S) is not None)
check("no answer: kept for later", box.result(0, NOW) == "retry" and len(box.items) == 1
      and box.take(NOW + 60) is None)
for attempt in range(ES.MAX_TRIES - 1):
    if box.take(NOW + 100000 * (attempt + 1)):
        last = box.result(500, NOW + 100000 * (attempt + 1))
check("and not for ever", last == "drop" and not box.items, (last, box.items))
box.add(item())
box.take(NOW + 9e6)
check("a wrong key stops it", box.result(203, NOW) == "stop" and "Check the key" in box.stopped
      and box.add(item()) is False)
box.restart()
check("until the settings change", box.add(item()) is True)
check("the box has a top", [box.add(item()) for _ in range(ES.MOST + 50)] and len(box.items) == ES.MOST)

print("== the request ==")
KEY = "SECRETKEY123"
body = ES.body_of([item(), item(DOCK)], KEY, "1.20400")
check("every field EDSM requires", set(body) == {"commanderName", "apiKey", "fromSoftware", "fromSoftwareVersion",
                                                 "fromGameVersion", "fromGameBuild", "message"} and len(body["message"]) == 2)
seen = []


class Reply:
    def __init__(self, text):
        self.text = text

    def read(self):
        return self.text.encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False


def answers(text):
    def opener(request):
        seen.append(request)
        return Reply(text)
    return opener


check("EDSM's own number comes back", ES.upload(body, answers('{"msgnum": 100, "events": []}')) == 100)
check("it is a POST over HTTPS to EDSM", seen[0].get_method() == "POST"
      and seen[0].full_url == "https://www.edsm.net/api-journal-v1")
check("the key is in the body, not the address or a header", KEY not in seen[0].full_url
      and KEY not in str(seen[0].headers) and KEY.encode() in seen[0].data)


def broken(_request):
    raise OSError("down " + KEY)


check("no answer, or a page in place of one, is 0", ES.upload(body, broken) == ES.upload(body, answers("<html>")) == 0)

print("== the key stays here ==")
check("it is a secret to the support bundle", SB.is_secret_key(ES.KEY_SETTING))
check("and to a saved settings file", KEY not in SFL.export_text({ES.KEY_SETTING: KEY}))

print("== in the app ==")
import edsmt as A           # noqa: E402
check("off to start with, with no key", A.DEFAULT_SETTINGS[ES.SETTING] is False and A.DEFAULT_SETTINGS[ES.KEY_SETTING] == "")


class Watcher:
    items = []

    def take_edsm(self):
        out, self.items = self.items, []
        return out


class Worker:
    def __init__(self):
        self.jobs = []

    def submit(self, tag, job):
        self.jobs.append((tag, job))


class App:
    edsm_sweep, take_edsm = A.EDSMT.edsm_sweep, A.EDSMT.take_edsm

    def __init__(self):
        self.watcher, self.worker, self.edsm_box = Watcher(), Worker(), ES.Outbox()
        self.settings, self.said = {}, []

    def say(self, text, colour=None):
        self.said.append(text)


app = App()
for settings in ({}, {ES.SETTING: True}, {ES.KEY_SETTING: KEY}):
    app.settings = settings
    app.watcher.items = [item()]
    app.edsm_sweep(NOW)
    check("nothing goes or is kept with %s" % sorted(settings), not app.worker.jobs and not app.edsm_box.items)
app.settings = {ES.SETTING: True, ES.KEY_SETTING: KEY}
app.watcher.items = [item()]
app.edsm_sweep(NOW)
check("on, with a key: the list is asked for first", [j[0] for j in app.worker.jobs] == [ES.DISCARD_TAG])
app.take_edsm(ES.DISCARD_TAG, True, '["Music"]')
app.edsm_sweep(NOW + 1)
check("then the batch goes", [j[0] for j in app.worker.jobs] == [ES.DISCARD_TAG, ES.TAG])
check("a good answer is not talked about", app.take_edsm(ES.TAG, True, "100") == "sent" and not app.said)
app.watcher.items = [item()]
app.edsm_sweep(NOW + 1000)
check("a refused key is said once, without the key", app.take_edsm(ES.TAG, True, "203") == "stop"
      and len(app.said) == 1 and KEY not in app.said[0], app.said)
source = open(os.path.join(REPO, "edsmt.py"), encoding="utf-8").read()
check("swept every tick, answered, and put right by a save", "self.edsm_sweep()" in source
      and "tag in (ES.TAG, ES.DISCARD_TAG)" in source and "self.edsm_box.restart()" in source)

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
