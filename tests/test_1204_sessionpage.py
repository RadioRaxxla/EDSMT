"""1.204: a Rhino session as one web page.

    python tests/test_1204_sessionpage.py
"""
import os
import re
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-sessionpage-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

import sessionpage as SP   # noqa: E402
import sessioncard as SC   # noqa: E402
import edsmt as APP        # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


row = {"id": "1", "cmdr": "Test <b>Cmdr</b>", "system": "Made Up", "body": "Made Up 1 a",
       "started": "2026-01-02T03:04:05Z", "ended": "2026-01-02T05:04:05Z",
       "mined": "Platinum:30;Gold:12", "lat": "12.5", "lon": "-45.25"}
facts = SC.card_facts(row, estimate={"value": 1500000.0})
page = SP.report_html(facts, version="1.204")

print("\n-- the page --")
check("it is one file with its style inside", page.startswith("<!doctype html>") and "<style>" in page)
check("nothing is fetched and no script runs",
      not re.search(r"<script|src=|href=|http://|https://|@import|url\(", page), page[:200])
check("the system and body are there", "Made Up / Made Up 1 a" in page)
check("the tonnes by commodity are there", "Platinum" in page and "30 t" in page and "Gold" in page)
check("the total is there", "42 t" in page)
check("the credits say estimated when they are", "Credits (estimated)" in page and "1,500,000" in page)
check("a name from the game is escaped", "<b>Cmdr</b>" not in page and "&lt;b&gt;" in page)
check("no position on the body", "12.5" not in page and "45.25" not in page)
check("an empty session still makes a page", "<html" in SP.report_html({}))
check("its file name is safe", SP.page_name(row) == "report_Made_Up_Made_Up_1_a_20260102-0304.html", SP.page_name(row))

print("\n-- the window --")
with open(os.path.join(REPO, "edsmt.py"), encoding="utf-8") as handle:
    source = handle.read()
check("the app can save one", "def session_report(self" in source)
check("This session has a button for it", "command=self.make_report" in source)
check("each row has one", '("page", lambda r=row: self.make_report(r)' in source)

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
