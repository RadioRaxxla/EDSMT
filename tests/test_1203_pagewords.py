"""1.203: the download page says the game version it was run against, that
shared sites need no scouting from orbit, and how to keep the map right.

The page said Elite Dangerous 4.4.2.0 after the game went to 4.5.0.0 on
9 Dec 2026; 1.202 was run against a journal written by 4.5.0.0 on 10 Dec.
Players lose time scouting bodies from orbit when the sites are already
shared. And the words for checking finds were written and never put on the
page.

    python tests/test_1203_pagewords.py
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else "   <-- %s" % (extra,)))
    if not cond:
        fails.append(label)


with open(os.path.join(ROOT, "site", "index.html"), encoding="utf-8") as handle:
    page = handle.read()
text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", page))

versions = re.findall(r"Elite Dangerous(?: on PC,)?\s*(?:<b>)?\s*(\d+\.\d+\.\d+\.\d+)", page)
check("the game version is said twice, both 4.5.0.0", versions == ["4.5.0.0", "4.5.0.0"], versions)
check("no older game version is left", "4.4.2.0" not in page)
check("shared sites need no scouting from orbit, said beside Find",
      "no scouting from orbit" in text and text.index("no scouting from orbit") < text.index("Sell prices"))
check("Keep the map right is on the page", "Keep the map right" in text)
for words in ("Still there?", "UPDATE", "DEPOSIT DEPLETED", "Visited, not updated", "Due a check",
              "2 points for an update", "Site checker"):
    check("it says %s" % words, words in text, words)
check("no button name the app no longer uses", "MINED OUT" not in page)

print()
print("FAILURES:", len(fails))
sys.exit(1 if fails else 0)
