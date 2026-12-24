"""1.204: a find the map could not take is kept and goes up later.

Every find from every site is shared, as standard. A find marked while
the connection was down used to be said in red and then forgotten. Now the
map client keeps a batch the link or the server could not take, the app
holds it on disk, and it goes up by itself later - said once, not every
time it is tried.

Every commander, system and figure here is made up.

    python tests/test_1204_unsent.py
"""
import os
import sys
import tempfile
import urllib.error

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-unsent-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

import edonline as EDO    # noqa: E402
import sharehold as SH    # noqa: E402
import edsmt as APP       # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


ROW = {"system": "Made Up 1", "planet": "A 2", "spot": "1", "type": "Platinum", "rigs": 4,
       "lat": 1.5, "lon": 2.5}

print("== the map client keeps what it could not send ==")


class RunsNow:
    """A worker that runs the job at once and keeps how it ended."""

    def __init__(self):
        self.ended = []

    def submit(self, tag, job):
        try:
            self.ended.append((tag, True, job()))
        except Exception as exc:      # noqa: BLE001 - the real worker does the same
            self.ended.append((tag, False, str(exc)))


def client_with(post):
    worker = RunsNow()
    client = EDO.CommunityClient(worker=worker)
    client.configure("", enabled=True, share_name=True)
    real = EDO.post_json
    EDO.post_json = post
    try:
        client.upload("Bea Quarry", [dict(ROW)])
    finally:
        EDO.post_json = real
    return client, worker


def no_link(*_a, **_k):
    raise urllib.error.URLError("no route")


def busy(*_a, **_k):
    raise urllib.error.HTTPError("u", 503, "busy", None, None)


def refused(*_a, **_k):
    raise urllib.error.HTTPError("u", 422, "no", None, None)


def fine(*_a, **_k):
    return {"accepted": 1, "duplicates": 0}


client, worker = client_with(no_link)
check("no connection: the job fails as before", worker.ended and worker.ended[0][1] is False, worker.ended)
kept = client.take_failed()
check("and the find is kept", kept == [ROW], kept)
check("taken once: nothing is kept twice", client.take_failed() == [])
client, worker = client_with(busy)
check("a busy server: kept", client.take_failed() == [ROW])
client, worker = client_with(refused)
check("a find the server refuses is not sent for ever", client.take_failed() == [])
client, worker = client_with(fine)
check("a find that went: nothing kept", worker.ended[0][1] is True and client.take_failed() == [])

print("== EDSMT holds it, says so once, and tries again later ==")


class Watcher:
    cmdr = "Bea Quarry"


class Map:
    def __init__(self):
        self.ready, self.failed, self.got = True, [], []

    def take_failed(self):
        rows, self.failed = self.failed, []
        return rows

    def upload(self, cmdr, rows):
        self.got.append((cmdr, list(rows)))
        return True


class Stand:
    keep_unsent_finds = APP.EDSMT.keep_unsent_finds
    send_held_finds = APP.EDSMT.send_held_finds
    keep_for_removal = APP.EDSMT.keep_for_removal

    def __init__(self, folder):
        self.settings = {"community_auto_share": True}
        self.watcher, self.community = Watcher(), Map()
        self.share_hold = SH.Hold(folder)
        self.said = []

    def say(self, text, colour=None):
        self.said.append(text)

    def trouble(self, what, exc):
        self.said.append("%s: %s" % (what, exc))


LIVE = os.path.join(TMP, "live")
os.makedirs(LIVE)
app = Stand(LIVE)
check("nothing failed: nothing kept, nothing said", app.keep_unsent_finds(now=1000.0) == 0 and app.said == [])
app.community.failed = [dict(ROW)]
check("a failed find is held", app.keep_unsent_finds(now=1000.0) == 1 and app.share_hold.count == 1)
check("on disk, so closing EDSMT loses nothing", SH.Hold(LIVE).count == 1)
check("the commander is told once, in plain words",
      len(app.said) == 1 and "shared by itself" in app.said[0], app.said)
check("it is not tried again straight away",
      app.send_held_finds(now=1000.0 + APP.HELD_RETRY_S - 1) == 0 and app.community.got == [])
check("it is tried again later",
      app.send_held_finds(now=1000.0 + APP.HELD_RETRY_S + 1) == 1 and [(who, [{k: v for k, v in r.items() if k != "found_at"} for r in rows])
                                                            for who, rows in app.community.got] == [("Bea Quarry", [ROW])],
      app.community.got)
check("without saying anything more", len(app.said) == 1, app.said)
app.community.failed = [dict(ROW)]
app.keep_unsent_finds(now=2000.0)
check("still down: held again, still said only once", app.share_hold.count == 1 and len(app.said) == 1, app.said)

print("== EDSMT's own wiring ==")
with open(os.path.join(REPO, "edsmt.py"), encoding="utf-8") as handle:
    src = handle.read()
check("a failed share is kept before it is said in red",
      'if tag == "share" and not ok and self.keep_unsent_finds():' in src)
check("a share that went clears the once-only notice", "self._held_said = False" in src)

print()
print("FAILURES:", len(fails))
for f in fails:
    print("  -", f)
raise SystemExit(1 if fails else 0)
