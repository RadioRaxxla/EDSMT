"""1.204: a Discord webhook can be sent one summary for each day you mined.

Each webhook has a "Daily summary" switch, off unless it is turned on. The
summary is for the last whole day (UTC), goes once, and a day without mining
sends nothing. Nothing here is posted anywhere: the worker is a stand-in and
the address is made up.

    python tests/test_1204_dailyhook.py
"""
import calendar
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-dailyhook-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

import daysummary as DY   # noqa: E402
import webhooks as WH     # noqa: E402
import edonline as EDO    # noqa: E402
import edsmt as APP       # noqa: E402

fails = []
HOOK = "https://discord.com/api/webhooks/123456789012345678/" + "a" * 60


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


def at(text):
    """2026-12-22 09:00 as seconds, UTC."""
    import time
    return calendar.timegm(time.strptime(text, "%Y-%m-%d %H:%M"))


def session(sid, started, ended, mined, credits=0, closed=True, system="HIP 29200", body="HIP 29200 4 b"):
    return {"id": sid, "started": started, "ended": ended, "closed": ended if closed else "",
            "mined": mined, "credits": credits, "cost": 0, "system": system, "body": body}


SESSIONS = [
    session("a", "2026-12-21T10:00:00Z", "2026-12-21T11:30:00Z", "Platinum:40;Osmium:12", 4200000),
    session("b", "2026-12-21T20:00:00Z", "2026-12-21T21:00:00Z", "Platinum:10", 0, system="Sol", body="Mars"),
    session("c", "2026-12-21T23:30:00Z", "2026-12-22T00:20:00Z", "Gold:8"),
    session("d", "2026-12-20T10:00:00Z", "2026-12-20T10:40:00Z", "Gold:5"),
    session("e", "2026-12-21T12:00:00Z", "2026-12-21T12:10:00Z", ""),
    session("f", "2026-12-21T13:00:00Z", "2026-12-21T14:00:00Z", "Gold:99", closed=False),
]

print("\n-- the switch --")
check("a webhook row has a Daily summary switch", "daily" in WH.KINDS, WH.KINDS)
check("it is off on a new row", WH.NEW_ROW.get("daily") is False and WH.entry("x", HOOK)["daily"] is False)
old = WH.clean([{"name": "Mine", "url": HOOK, "finds": True, "sessions": True, "map": True, "card": True}])
check("a row saved before it existed reads as off", old[0]["daily"] is False, old)
check("it has a tip that says when it goes", "day" in APP.HOOK_TIPS.get("daily", "").lower()
      and "off unless" in APP.HOOK_TIPS.get("daily", "").lower())
with open(os.path.join(REPO, "edsmt.py"), encoding="utf-8") as handle:
    source = handle.read()
check("Settings draws the switch", '("daily", "Daily summary")' in source)
check("the day it was last made for is kept in the settings",
      APP.DEFAULT_SETTINGS.get(DY.SENT_KEY) == "")

print("\n-- which day --")
now = at("2026-12-22 09:00")
check("the day summed up is the last whole one", DY.yesterday(now) == "2026-12-21", DY.yesterday(now))
check("never done: it is due", DY.due("", now) == "2026-12-21")
check("done for an older day: due", DY.due("2026-12-19", now) == "2026-12-21")
check("done for yesterday: not due", DY.due("2026-12-21", now) == "")
check("a session belongs to the day it ended", DY.day_of(SESSIONS[2]) == "2026-12-22", DY.day_of(SESSIONS[2]))
check("one still running belongs to none", DY.day_of(SESSIONS[5]) == "")
check("a row with no date belongs to none", DY.day_of({"closed": "x", "ended": "soon"}) == "")

print("\n-- the totals --")
day = DY.totals(SESSIONS, "2026-12-21")
check("two sessions mined that day", day is not None and day["sessions"] == 2, day)
check("their tonnes are added by commodity", day["mined"] == {"Platinum": 50, "Osmium": 12} and day["tonnes"] == 62, day)
check("and their time", abs(day["hours"] - 2.5) < 0.01 and DY.spent(day["hours"]) == "2h 30m", day["hours"])
check("and what was sold", day["credits"] == 4200000, day["credits"])
check("each place once, in order", day["places"] == ["HIP 29200 / HIP 29200 4 b", "Sol / Mars"], day["places"])
check("a day with no mining is nothing", DY.totals(SESSIONS, "2026-12-19") is None)
check("no sessions at all is nothing", DY.totals([], "2026-12-21") is None and DY.totals(None, "2026-12-21") is None)

print("\n-- the message --")
message = EDO.discord_daily_message(day, "Jameson")
embed = message["embeds"][0]
fields = {row["name"]: row["value"] for row in embed.get("fields", [])}
check("the title says whose day it is", "Jameson" in embed["title"] and "Day Summary" in embed["title"], embed["title"])
check("it says the day", fields.get("Day") == "2026-12-21 (UTC)", fields)
check("sessions, time and tonnes", fields.get("Sessions") == "2" and fields.get("Time mined") == "2h 30m"
      and fields.get("Tonnes") == "62 t", fields)
check("what was sold", fields.get("Sold") == "4,200,000 Cr", fields)
check("where", fields.get("Where") == "HIP 29200 / HIP 29200 4 b, Sol / Mars", fields)
check("each commodity on a line, most first", embed.get("description") == "Platinum: 50 t\nOsmium: 12 t",
      embed.get("description"))
unsold = EDO.discord_daily_message(DY.totals(SESSIONS, "2026-12-22"), "")
check("nothing sold, no Sold line", "Sold" not in {row["name"] for row in unsold["embeds"][0]["fields"]})
check("nobody is pinged by it", message["allowed_mentions"] == {"parse": []})

print("\n-- sending it --")


class Worker:
    def __init__(self):
        self.jobs = []

    def submit(self, tag, fn):
        self.jobs.append(tag)


SAVED = []
APP.save_settings = lambda data: SAVED.append(dict(data))
app = APP.EDSMT.__new__(APP.EDSMT)
app.worker = Worker()
app.settings = dict(APP.DEFAULT_SETTINGS)
app.watcher = type("W", (), {"cmdr": "Jameson"})()
app.earnings = type("B", (), {"sessions": SESSIONS})()
check("with no webhook, nothing is posted", app.post_discord_daily(now) == "" and app.worker.jobs == [])
app.settings["discord_webhooks"] = [{"name": "Mine", "url": HOOK, "finds": True, "sessions": True}]
check("with a webhook and the switch off, nothing is posted",
      app.post_discord_daily(now) == "" and app.worker.jobs == [] and not SAVED)
app.settings["discord_webhooks"][0]["daily"] = True
check("with the switch on, yesterday goes", app.post_discord_daily(now) == "2026-12-21"
      and app.worker.jobs == [EDO.DISCORD_TAG], app.worker.jobs)
check("the day is written down", app.settings[DY.SENT_KEY] == "2026-12-21"
      and SAVED and SAVED[-1][DY.SENT_KEY] == "2026-12-21")
check("it is not sent a second time", app.post_discord_daily(now) == "" and len(app.worker.jobs) == 1)
check("nor later the same day", app.post_discord_daily(at("2026-12-22 23:50")) == "" and len(app.worker.jobs) == 1)
check("the next day, that day goes", app.post_discord_daily(at("2026-12-23 00:05")) == "2026-12-22"
      and len(app.worker.jobs) == 2)
check("a day without mining sends nothing, and is not looked at again",
      app.post_discord_daily(at("2026-12-24 08:00")) == "" and len(app.worker.jobs) == 2
      and app.settings[DY.SENT_KEY] == "2026-12-23")
check("the app looks once a pass, beside the session posts",
      "self.post_discord_sessions()\n            self.post_discord_daily()" in source)

print("\n-- a stand-in channel takes it --")
# A listener on this machine in place of a channel: the message is sent to
# it and read back. Nothing leaves the machine.
import http.server      # noqa: E402
import json             # noqa: E402
import threading        # noqa: E402

GOT = []


class StandIn(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        GOT.append((self.path, json.loads(body.decode("utf-8"))))
        answer = b'{"id": "1"}'
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(answer)))
        self.end_headers()
        self.wfile.write(answer)

    def log_message(self, *_args):
        pass


os.environ["NO_PROXY"] = os.environ["no_proxy"] = "127.0.0.1,localhost"
server = http.server.HTTPServer(("127.0.0.1", 0), StandIn)
threading.Thread(target=server.serve_forever, daemon=True).start()
try:
    reply = EDO.post_json("http://127.0.0.1:%d/stand-in?wait=true" % server.server_address[1],
                          message, timeout=5)
finally:
    server.shutdown()
    server.server_close()
check("the stand-in answers", reply == {"id": "1"}, reply)
check("and was handed the summary whole", len(GOT) == 1 and GOT[0][1] == json.loads(json.dumps(message)), GOT)
check("inside what a channel accepts: one embed, six fields at most, a short title",
      len(GOT[0][1]["embeds"]) == 1 and len(GOT[0][1]["embeds"][0]["fields"]) <= 6
      and len(GOT[0][1]["embeds"][0]["title"]) <= 256)

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
