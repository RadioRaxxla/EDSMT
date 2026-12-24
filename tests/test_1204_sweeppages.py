"""1.204: the shared map is read page by page, and no page is counted twice.

A map that gives this copy only a short answer leaves the page asked for out
of account and sends the first one again. That used to be added up again and
again, to the limit. And a map that can answer with one commander's finds
alone is asked for those, not for everybody's.

    xvfb-run -a python3.12 tests/test_1204_sweeppages.py
"""
import json
import os
import sys
import tempfile
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
TMP = tempfile.mkdtemp(prefix="edsmt-pages-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["XDG_DATA_HOME"] = os.path.join(TMP, "xdg")
os.environ["HOME"] = TMP

import edonline as EDO    # noqa: E402
import edsmt as APP       # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


class Jobs:
    def __init__(self):
        self.jobs = []

    def submit(self, tag, fn):
        self.jobs.append((tag, fn))


def read(answer, **kw):
    """Every page `answer(query)` gives, and the questions asked."""
    asked = []

    def get(url, timeout=20.0, headers=None):
        query = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query))
        asked.append(query)
        if len(asked) > 40:
            raise AssertionError("it went round and round")
        return answer(query)

    client = EDO.CommunityClient(Jobs())
    client.configure("")
    real, EDO.get_json = EDO.get_json, get
    try:
        client.every_find(**kw)
        try:
            return json.loads(client.worker.jobs[0][1]()), asked
        except AssertionError as exc:
            return {"deposits": [], "complete": None, "said": str(exc)}, asked
    finally:
        EDO.get_json = real


def paged(total, step, tell=True):
    def answer(query):
        at = int(query.get("offset", 0))
        out = {"deposits": [{"id": i} for i in range(at, min(at + step, total))],
               "more": at + step < total, "next_offset": at + step}
        if tell:
            out["offset"] = at
        return out
    return answer


print("== page after page ==")
for tell in (True, False):
    data, asked = read(paged(1200, 500, tell))
    check("a map that %s the page: all of it, once" % ("names" if tell else "does not name"),
          [r["id"] for r in data["deposits"]] == list(range(1200)) and data["complete"] and len(asked) == 3,
          (len(data["deposits"]), len(asked)))
data, asked = read(lambda q: {"deposits": [{"id": i} for i in range(20)], "offset": 0,
                              "more": True, "next_offset": 20})
check("the first page again in place of the second: it stops, the rows are there once, and it says so",
      len(data["deposits"]) == 20 and data["complete"] is False and len(asked) == 2, (data, len(asked)))
data, asked = read(lambda q: {"deposits": [{"id": 1}], "more": True, "next_offset": 0})
check("a next page that is not further on: it stops", data["complete"] is False and len(asked) <= 2,
      (data, len(asked)))

print("== one commander's finds ==")
data, asked = read(paged(700, 500), cmdr="CMDR  Bea Quarry")
check("the name goes with every page, without CMDR",
      [q.get("uploader") for q in asked] == ["Bea Quarry"] * 2, asked)
data, asked = read(paged(10, 500))
check("no name, no question about one", "uploader" not in asked[0], asked)


class Community:
    can_read = True

    def __init__(self):
        self.asked, self.sweeps = 0, []

    def ask_health(self):
        self.asked += 1
        return True

    def every_find(self, cmdr=""):
        self.sweeps.append(cmdr)
        return True


def new_app():
    app = APP.EDSMT.__new__(APP.EDSMT)
    app.settings = dict(APP.DEFAULT_SETTINGS)
    app.trouble = lambda *a: fails.append("trouble %r" % (a,))
    app.watcher = type("W", (), {"cmdr": "Bea Quarry"})()
    app.community = Community()
    app.store = object()
    return app


app = new_app()
check("the map is asked first what it offers", app.want_own_sweep(1000.0) is False
      and app.community.asked == 1 and app.community.sweeps == [])
app.take_health(True, json.dumps({"features": ["deposits_uploader"]}))
check("one that can is asked for this commander's",
      app.want_own_sweep(1003.0) is True and app.community.sweeps == ["Bea Quarry"], app.community.sweeps)
check("once a run", app.want_own_sweep(1004.0) is False and len(app.community.sweeps) == 1)
app = new_app()
app.take_health(True, json.dumps({"status": "ok"}))
check("one that cannot is asked for all, as before",
      app.want_own_sweep(1000.0) is True and app.community.sweeps == [""], app.community.sweeps)
app = new_app()
app.want_own_sweep(1000.0)
check("one that never says is asked for all after a minute", app.want_own_sweep(1059.0) is False
      and app.want_own_sweep(1061.0) is True and app.community.sweeps == [""], app.community.sweeps)

print()
print("%d failed" % len(fails) if fails else "All passed")
sys.exit(1 if fails else 0)
