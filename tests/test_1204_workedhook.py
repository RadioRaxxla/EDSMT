"""1.204: a Discord webhook can be told when a find is worked out.

A channel that plans trips off your finds also needs to hear when one is
gone. Each webhook has a "Worked out" switch, off unless it is turned on.

    python tests/test_1204_workedhook.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-workedhook-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

import webhooks as WH     # noqa: E402
import edonline as EDO    # noqa: E402
import edsmt as APP       # noqa: E402

fails = []
HOOK = "https://discord.com/api/webhooks/123456789012345678/" + "a" * 60


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


print("\n-- the switch --")
check("a webhook row has a Worked out switch", "worked" in WH.KINDS, WH.KINDS)
check("it is off on a new row", WH.NEW_ROW.get("worked") is False and WH.entry("x", HOOK)["worked"] is False)
old = WH.clean([{"name": "Mine", "url": HOOK, "finds": True, "sessions": True, "map": True, "card": True}])
check("a row saved before it existed reads as off", old[0]["worked"] is False, old)
check("and keeps its other switches", old[0]["finds"] is True and old[0]["sessions"] is True)
check("it has a tip", "worked out" in APP.HOOK_TIPS.get("worked", "").lower())
with open(os.path.join(REPO, "edsmt.py"), encoding="utf-8") as handle:
    source = handle.read()
check("Settings draws the switch", '("worked", "Worked out")' in source)

print("\n-- the message --")
deposit = {"commodity": "Monazite", "system": "HIP 29200", "body": "HIP 29200 4 b", "location": "2",
           "amount": "Depleted", "lat": -12.3456, "lon": 101.5, "rigs": "6"}
message = EDO.discord_worked_out_message(deposit, "Jameson", tonnes=212)
embed = message["embeds"][0]
fields = {row["name"]: row["value"] for row in embed.get("fields", [])}
check("the title says what and that it is worked out", embed["title"] == "Worked out: Monazite", embed["title"])
check("it says where", fields.get("System") == "HIP 29200" and fields.get("Body") == "HIP 29200 4 b"
      and fields.get("Signal") == "2", fields)
check("it says what it gave", fields.get("Gave") == "212 t", fields)
check("and who", fields.get("CMDR") == "Jameson", fields)
check("no tonnes, no Gave line", "Gave" not in {
    row["name"] for row in EDO.discord_worked_out_message(deposit, "Jameson")["embeds"][0]["fields"]})
check("nobody is pinged by it", message["allowed_mentions"] == {"parse": []})

print("\n-- sending it --")


class Worker:
    def __init__(self):
        self.jobs = []

    def submit(self, tag, fn):
        self.jobs.append(tag)


app = APP.EDSMT.__new__(APP.EDSMT)
app.worker = Worker()
app.settings = dict(APP.DEFAULT_SETTINGS)
app.watcher = type("W", (), {"cmdr": "Jameson"})()
check("with no webhook, nothing is posted", app.post_discord_worked_out(deposit) is False and app.worker.jobs == [])
app.settings["discord_webhooks"] = [{"name": "Mine", "url": HOOK, "finds": True, "sessions": True}]
check("with a webhook and the switch off, nothing is posted",
      app.post_discord_worked_out(deposit) is False and app.worker.jobs == [])
app.settings["discord_webhooks"][0]["worked"] = True
check("with the switch on, it goes", app.post_discord_worked_out(deposit, 212) is True
      and app.worker.jobs == [EDO.DISCORD_TAG], app.worker.jobs)

print("\n-- when it is sent --")
check("a deposit that was not worked out and now is", APP.newly_worked_out({"amount": "High"}, {"amount": "Depleted"}))
check("one already worked out is not said twice", not APP.newly_worked_out({"amount": "Depleted"}, {"amount": "Depleted"}))
check("an edit that leaves it live says nothing", not APP.newly_worked_out({"amount": "High"}, {"amount": "Low"}))
check("a deposit with no earlier copy says nothing", not APP.newly_worked_out(None, {"amount": "Depleted"}))
start = source.index("    def deposit_edited(")
body = source[start:source.index("\n    def ", start + 10)]
check("every edit that works a deposit out posts it",
      "if newly_worked_out(was, row):" in body and "self.post_discord_worked_out(row, tonnes)" in body)

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
