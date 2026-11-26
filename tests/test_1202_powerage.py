"""1.202: Where it counts says how old each system's state is.

Checked against a real record on 25 November: of 1,818 systems, 1,777 had a
Powerplay state last seen before the month began - some as far back as 2019 -
and the table showed each as if it were today's. A system's state is only
what the journal last saw there, and it moves with every weekly cycle. Each
row now says when its state was seen if that was before this week's cycle,
and the line under the table counts them.

    python tests/test_1202_powerage.py
"""
import calendar
import io
import os
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
os.environ["LOCALAPPDATA"] = os.path.join(tempfile.mkdtemp(prefix="edsmt-page1202-"), "appdata")

import powerplay as PW     # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


def utc(text):
    return calendar.timegm(time.strptime(text, "%Y-%m-%dT%H:%M:%SZ"))


NOW = utc("2026-11-25T21:00:00Z")          # a Wednesday

print("== this week's cycle ==")
start = PW.cycle_start(NOW)
check("it began last Thursday at 07:00 UTC", time.strftime("%a %Y-%m-%dT%H:%M", time.gmtime(start)) == "Thu 2026-11-19T07:00", time.gmtime(start))
check("on a Thursday before 07:00 it is still last week's",
      time.strftime("%Y-%m-%dT%H:%M", time.gmtime(PW.cycle_start(utc("2026-11-26T06:59:00Z")))) == "2026-11-19T07:00")
check("and from 07:00 it is the new one",
      time.strftime("%Y-%m-%dT%H:%M", time.gmtime(PW.cycle_start(utc("2026-11-26T07:00:00Z")))) == "2026-11-26T07:00")

print("== when a state was seen ==")
check("seen this cycle: nothing to add", PW.seen_words("2026-11-25T17:05:55Z", NOW) == "")
check("seen on the cycle's first minute: nothing to add", PW.seen_words("2026-11-19T07:00:00Z", NOW) == "")
check("seen before it, this year: the day", PW.seen_words("2026-11-12T20:00:00Z", NOW) == "seen 12 Nov", PW.seen_words("2026-11-12T20:00:00Z", NOW))
check("seen in an earlier year: the month and year", PW.seen_words("2019-04-29T10:00:00Z", NOW) == "seen Apr 2019", PW.seen_words("2019-04-29T10:00:00Z", NOW))
check("never dated: said so", PW.seen_words("", NOW) == "seen: not dated")
rows = [{"system": "A", "seen": "2026-11-25T17:05:55Z"}, {"system": "B", "seen": "2026-11-12T20:00:00Z"},
        {"system": "C", "seen": "2019-04-29T10:00:00Z"}, {"system": "D", "seen": ""}]
check("how many are older than this cycle", PW.stale_count(rows, NOW) == 3, PW.stale_count(rows, NOW))
check("the line says so, and why it matters",
      PW.stale_line(3, 4) == "3 of 4 have a state last seen before this week's cycle: it may have changed since. Each says when.",
      PW.stale_line(3, 4))
check("nothing stale, nothing said", PW.stale_line(0, 4) == "")

print("== the table ==")
source = io.open(os.path.join(REPO, "edsmt.py"), encoding="utf-8").read()
check("each row's few words carry when its state was seen", "PW.seen_words(" in source)
check("the line under the table counts the old ones", "PW.stale_line(" in source)
guide = io.open(os.path.join(REPO, "docs", "GUIDE.md"), encoding="utf-8").read()
check("the guide says a state is as your journals last saw it", "as your own journals last saw it" in guide)

print("FAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
