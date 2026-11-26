"""1.202: the first window says how to set everything up, in order.

Asked from play, 25 November: "you need to pop on the first popup how to
setup everything properly" and "we need the user to join the radio raxxla
discord ... join the website membership portal". The welcome window now
opens with First steps: join the Discord, open your member page, pair EDSMT
with it, and the streamers' guide. The addresses are the website's own.

    xvfb-run -a -s "-screen 0 1920x1200x24" python3.12 tests/test_1202_firststeps.py
"""
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)

import welcome as WL      # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


def read(*parts):
    with io.open(os.path.join(REPO, *parts), encoding="utf-8") as handle:
        return handle.read()


print("== the steps ==")
steps = WL.FIRST_STEPS
check("four steps, in the order they are done",
      [title for title, _b, _t, _w in steps]
      == ["Join the Discord", "Open your member page", "Pair EDSMT with it", "Streaming?"],
      [title for title, _b, _t, _w in steps])
targets = {title: target for title, _b, target, _w in steps}
check("the Discord is the Radio Raxxla one, by the invite the website gives",
      targets["Join the Discord"] == "https://discord.gg/vPrqkHY2HX" == WL.DISCORD_URL, targets["Join the Discord"])
check("the member page opens on its own first steps",
      targets["Open your member page"] == "https://radioraxxla.com/portal.html#first-steps", targets)
check("pairing opens Settings, where the code is entered", targets["Pair EDSMT with it"] == WL.OPEN_SETTINGS)
check("streamers get their guide", targets["Streaming?"] == "https://radioraxxla.com/streamers.html#setup")
words = {title: text for title, _b, _t, text in steps}
check("pairing says where the code is made and where it goes, by the names on screen",
      "Pair an app" in words["Pair EDSMT with it"] and "Sharing" in words["Pair EDSMT with it"]
      and "Radio Raxxla account" in words["Pair EDSMT with it"], words["Pair EDSMT with it"])
check("the member page step says to link Twitch and YouTube",
      "Twitch" in words["Open your member page"] and "YouTube" in words["Open your member page"])
check("every step has a button name and words, and every address is https",
      all(b and w and (t == WL.OPEN_SETTINGS or t.startswith("https://")) for _n, b, t, w in steps), steps)
check("the old invite is nowhere in the program or its pages",
      not any("DjH9uZabet" in read(*path) for path in (("welcome.py",), ("richpresence.py",), ("site", "index.html"),
                                                         ("README.md",), ("docs", "GUIDE.md"))))
check("the community links use the same invite",
      dict((label, url) for label, url, _n in WL.COMMUNITY_LINKS)["Join the Discord"] == WL.DISCORD_URL)

print("== the window ==")
app = read("edsmt.py")
check("the welcome window lays the steps out from welcome.py", "WL.FIRST_STEPS" in app and "WL.FIRST_STEPS_TITLE" in app)
check("above What's new, so it is the first thing read after the settings call",
      app.index("WL.FIRST_STEPS_TITLE") < app.index('"What\'s new in "'))
check("the pairing step's button opens Settings", "WL.OPEN_SETTINGS" in app)
check("the guide has the steps too", "First steps" in read("docs", "GUIDE.md")
      and "portal.html#first-steps" in read("docs", "GUIDE.md"))

print("FAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
