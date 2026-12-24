"""1.204: a find saved by an older version stays on this PC.

It may have been saved while sharing was off, and nothing on it says so: none
is ever sent by EDSMT on its own. A find that could not go for want of a
connection still goes, with the time it was made.

Every commander, system and figure here is made up.

    xvfb-run -a python3.12 tests/test_1204_olderstay.py
"""
import json
import os
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-olderstay-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["XDG_DATA_HOME"] = os.path.join(TMP, "xdg")
os.environ["HOME"] = TMP
os.environ["EDSMT_BACKUP_DIR"] = os.path.join(TMP, "backup")
os.environ["EDSMT_DOCUMENTS_DIR"] = os.path.join(TMP, "documents")

import edsmt as APP       # noqa: E402
import sharehold as SH    # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


class Map:
    ready = True

    def __init__(self):
        self.sent = []

    def upload(self, cmdr, rows):
        self.sent.append([dict(r) for r in rows])
        return True

    def ask_health(self):
        return True

    def take_failed(self):
        return []


class Thing:
    def __init__(self, **kw):
        self.__dict__.update(kw)


OLD_FIND = {"id": "d1", "system": "Made Up 1", "body": "Made Up 1 A 2", "location": "3",
            "commodity": "Platinum", "lat": "1.5", "lon": "2.5", "rigs": "4", "amount": "High",
            "density": "Medium", "cmdr": "Bea Quarry", "notes": "",
            "cycles": "2026-09-20=56", "recorded": "2026-10-03T19:41:07Z"}


def new_app():
    app = APP.EDSMT.__new__(APP.EDSMT)
    app.settings = dict(APP.DEFAULT_SETTINGS)
    app.said, app.troubles = [], []
    app.say = lambda text, *a, **kw: app.said.append(text)
    app.trouble = lambda *a: app.troubles.append(a)
    app.watcher = Thing(cmdr="Bea Quarry")
    app.community = Map()
    app.store = Thing(deposits=[dict(OLD_FIND)])
    app.share_hold = SH.Hold(tempfile.mkdtemp(dir=TMP))
    app.map_features = {"older_finds"}
    return app


print("== a find already in the records ==")
app = new_app()
for minutes in range(0, 48 * 60, 10):
    app.held_finds_check(None, now=1_800_000_000.0 + minutes * 60)
check("two days of ticks send none of it, whatever the map offers",
      app.community.sent == [] and app.said == [] and not app.troubles, (app.community.sent, app.said, app.troubles))
with open(os.path.join(REPO, "edsmt.py"), encoding="utf-8") as handle:
    source = handle.read()
check("nothing in the app goes back through the records to send them",
      not any(word in source for word in ("send_older", "olderfinds", "tonnes_catchup")))

print("== a find that could not go for want of a connection ==")
MADE = 1_800_000_000.0
STAMP = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(MADE))
row = {"system": "Made Up 1", "planet": "A 2", "spot": "3", "type": "Platinum", "lat": 1.5, "lon": 2.5}
app = new_app()
app.share_hold.add([row], now=MADE)
check("the row handed in is left as it was", "found_at" not in row)
with open(app.share_hold.path, encoding="utf-8") as handle:
    check("it is kept with the time it was made", json.load(handle)[0].get("found_at") == STAMP)
again = app.share_hold.take()
app.share_hold.add(again, now=MADE + 86400)
check("held a second time, it keeps the first time", app.share_hold.rows[0]["found_at"] == STAMP, app.share_hold.rows)
app.held_finds_check(None, now=MADE + 2 * 86400)
check("it goes when the link is back, with that time",
      len(app.community.sent) == 1 and app.community.sent[0][0].get("found_at") == STAMP, app.community.sent)
check("and only that one", len(app.community.sent[0]) == 1 and app.share_hold.count == 0)

print("== what the pages say ==")
for page in (("SECURITY.md",), ("docs", "PRIVACY.md")):
    with open(os.path.join(REPO, *page), encoding="utf-8") as handle:
        text = " ".join(handle.read().split())
    check("%s says it stays on the PC" % page[-1], "sharing off stays on your PC" in text
          or "sharing was off stays on this PC" in text)

print()
print("%d failed" % len(fails) if fails else "All passed")
sys.exit(1 if fails else 0)
