"""1.204: the supporter chip. The app tells the community map once for each
commander and grant, only while supporter voices hold, and never when the
commander's name is not yet known."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import perks as PK  # noqa: E402
import edonline as EDO  # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else "   <-- %s" % (extra,)))
    if not cond:
        fails.append(label)


yes = {"paired": True, "supporter": True, "tester": False, "grant": "g1", "checked": "", "why": ""}
check("a supporter with a name: sent", PK.supporter_report(yes, "CMDR One", None) == ("CMDR One", "g1"))
check("the same commander and grant again: not sent twice", PK.supporter_report(yes, "CMDR One", ("CMDR One", "g1")) is None)
check("a new grant: sent again", PK.supporter_report(dict(yes, grant="g2"), "CMDR One", ("CMDR One", "g1")) == ("CMDR One", "g2"))
check("another commander on the same install: sent", PK.supporter_report(yes, "CMDR Two", ("CMDR One", "g1")) == ("CMDR Two", "g1"))
check("no name yet: nothing", PK.supporter_report(yes, "  ", None) is None)
check("not a supporter: nothing", PK.supporter_report(dict(yes, supporter=False), "CMDR One", None) is None)
check("no grant: nothing", PK.supporter_report(dict(yes, grant=""), "CMDR One", None) is None)
check("no state at all: nothing", PK.supporter_report(None, "CMDR One", None) is None)
check("a truthy word is not a yes", PK.supporter_report(dict(yes, supporter="yes"), "CMDR One", None) is None)


class Worker:
    def __init__(self):
        self.jobs = []

    def submit(self, tag, job):
        self.jobs.append(tag)


class Ready(EDO.CommunityClient):
    ready = True

    def __init__(self):
        self.worker = Worker()
        self.base_url = "https://example.invalid"

    def _headers(self):
        return {}


online = Ready()
if online is not None:
    check("the client sends it under its own tag", online.send_supporter("CMDR One", "g1") and online.worker.jobs == [EDO.SUPPORTER_TAG],
          online.worker.jobs)
    check("the client sends nothing without a grant", online.send_supporter("CMDR One", "") is False)
check("its tag is its own", EDO.SUPPORTER_TAG not in (EDO.NOW_TAG, EDO.HEALTH_TAG))

print()
if fails:
    print("FAILED: %d" % len(fails))
    raise SystemExit(1)
print("Everything passed.")
