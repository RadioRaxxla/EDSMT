"""1.204: the README names what the app has had for some time.

Colour themes, the overlay's shape, the welcome window and Discord webhooks
were in the app and not on the front page, which showed four screenshots
where six were made.

    python tests/test_1204_readme.py
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


with open(os.path.join(REPO, "README.md"), encoding="utf-8") as handle:
    readme = handle.read()
does = readme.split("## What it does", 1)[-1].split("\n## ", 1)[0].lower()

print("\n-- what it does --")
for word, label in (("theme", "colour themes"), ("shape", "the overlay's shape"),
                    ("welcome", "the welcome window"), ("webhook", "Discord webhooks"),
                    ("weekly", "the weekly leaderboard"), ("streamer mode", "streamer mode"),
                    ("linux", "Linux")):
    check("%s named" % label, word in (does if word != "linux" else readme.lower()), word)

print("\n-- the screenshots --")
shots = re.findall(r"\]\((docs/images/[a-z-]+\.png)\)", readme)
check("six screenshots are shown", len(shots) == 6, shots)
check("no screenshot twice", len(set(shots)) == len(shots), shots)
for shot in shots:
    check("%s is in the tree" % shot, os.path.isfile(os.path.join(REPO, *shot.split("/"))))
check("every picture has words for a screen reader",
      not re.search(r"!\[\]\(", readme))
check("the front page stays short", readme.count("\n") < 140, readme.count("\n"))

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
