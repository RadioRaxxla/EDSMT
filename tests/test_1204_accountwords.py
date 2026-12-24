"""1.204: the words about signing in say every way in, not Discord alone.

The member page takes a sign-in from Discord, Frontier, Twitch, YouTube or
Inara, and the others are linked there afterwards. The welcome window,
Settings, the guide and the security notes still said "sign in with Discord".

    python tests/test_1204_accountwords.py
"""
import os
import re
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-accountwords-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

import welcome as WL      # noqa: E402
import pairing as PG      # noqa: E402
import perks as PK        # noqa: E402
import streamout as SO    # noqa: E402
import edsmt as APP       # noqa: E402

ACCOUNT = "Radio Raxxla account"

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


def read(*parts):
    with open(os.path.join(REPO, *parts), encoding="utf-8") as fh:
        return fh.read()


# "sign in with Discord", "Discord sign-in", "radioraxxla.com with Discord,"
# across a line break too: each said Discord was the only way in.
ONLY_DISCORD = re.compile(
    r"sign\s+in\s+with\s+Discord(?!,\s+Frontier)|Discord\s+sign-in|"
    r"radioraxxla\.com\s+with\s+Discord(?!,\s+Frontier)|"
    r"your\s+Discord\s+account", re.I)
WAYS = ("Discord", "Frontier", "Twitch", "YouTube")

print("\n-- the welcome window --")
steps = {title: words for title, _b, _u, words in WL.FIRST_STEPS}
member = steps.get("Open your member page", "")
check("the member page step names every way in", all(w in member for w in WAYS), member)
check("the member page step says the others are linked there", "link the others" in member, member)
links = {title: words for title, _u, words in WL.COMMUNITY_LINKS}
site = links.get("Sign in to the site", "")
check("Sign in to the site names every way in", all(w in site for w in WAYS), site)
check("one list of the ways in, kept in one place",
      all(w in getattr(WL, "SIGN_IN_WAYS", "") for w in WAYS), getattr(WL, "SIGN_IN_WAYS", None))
for name in ("FIRST_STEPS", "COMMUNITY_LINKS"):
    text = " ".join(" ".join(str(p) for p in row) for row in getattr(WL, name))
    check("%s never says Discord is the only way in" % name, not ONLY_DISCORD.search(text),
          ONLY_DISCORD.findall(text))

print("\n-- every file a commander reads --")
for parts in (("welcome.py",), ("pairing.py",), ("edsmt.py",), ("SECURITY.md",),
              ("docs", "GUIDE.md"), ("README.md",)):
    text = read(*parts)
    found = [m.group(0) for m in ONLY_DISCORD.finditer(text)]
    check("%s never says Discord is the only way in" % "/".join(parts), not found, found)
check("pairing's own note names the member page sign-in plainly",
      "sign in on radioraxxla.com" in " ".join((PG.__doc__ or "").split()), PG.__doc__)

print("\n-- Settings, Sharing --")
app = read("edsmt.py")
at = app.find('"Radio Raxxla account"')
block = " ".join(app[at:at + 700].replace('"', " ").split())
block = re.sub(r"\s+", " ", block)
check("the Radio Raxxla account section is there", at > 0)
check("it takes the ways in from the one list", "WL.SIGN_IN_WAYS" in block, block[:300])

print("\n-- sign-in and pairing name your Radio Raxxla account --")


def joined(text):
    """One line, with the breaks between two halves of a string closed up."""
    return " ".join(re.sub(r'"\s*\n\s*"', "", text).replace("**", "").split())


check("First steps: sign-in", "your " + ACCOUNT in member, member)
check("the sign-in button's note", "your " + ACCOUNT in site, site)
check("First steps: pairing", ACCOUNT in steps.get("Pair EDSMT with it", ""))
line = PK.line(PK.current({}))
check("not paired, the supporter line", ACCOUNT in line, line)
check("pairing's own note", "your " + ACCOUNT in joined(PG.__doc__ or ""), PG.__doc__)
code = joined(app)
for said in ("Pair EDSMT with your " + ACCOUNT + ": sign in to your " + ACCOUNT,
             "Hands the code to your " + ACCOUNT,
             "and your commander name from the journal. Nothing else is sent.",
             "Revoke it in your %s as well." % ACCOUNT,
             "Paired%%s. Your %s lists this computer." % ACCOUNT,
             "Paired - this computer is on your %s." % ACCOUNT,
             "Pairing forgotten here. Revoke it in your %s as well." % ACCOUNT):
    check("the app says '%s...'" % said[:45], said in code)
guide = joined(read("docs", "GUIDE.md"))
check("the guide signs in and pairs with the account",
      "Sign in to your %s at radioraxxla.com" % ACCOUNT in guide
      and "pairs EDSMT with your " + ACCOUNT in guide)
for name in (("SECURITY.md",), ("docs", "PRIVACY.md")):
    check("%s: linking is of the account" % "/".join(name),
          "Linking your " + ACCOUNT in joined(read(*name)))

print("\n-- the local port --")
check("the stream pages are still served on 8765",
      SO.DEFAULT_PORT == 8765 and APP.DEFAULT_SETTINGS["stream_port"] == 8765,
      (SO.DEFAULT_PORT, APP.DEFAULT_SETTINGS["stream_port"]))

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
