"""1.204: one plain page says what is shared and what never is, and SECURITY.md
and the README point to it.

    python tests/test_1204_privacypage.py
"""
import io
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


def read(*parts):
    try:
        with io.open(os.path.join(REPO, *parts), "r", encoding="utf-8") as handle:
            return " ".join(handle.read().split())
    except OSError:
        return ""


page = read("docs", "PRIVACY.md")
app = read("edsmt.py")
check("the page is there", bool(page))
check("it says every find is shared with the CMDR name, with no switch",
      "Every find is shared, with your CMDR name" in page and "no switch" in page)
for words, what in (("## Always shared", "what is always shared"),
                    ("## Shared until you switch it off", "what is on to start with"),
                    ("## Sent only if you switch it on", "what is off to start with"),
                    ("## Never sent", "what never is")):
    check("a part for %s" % what, words in page)


def part(start):
    at = page.find(start)
    end = page.find("## ", at + 3)
    return page[at:end if end > 0 else None] if at >= 0 else ""


# Each switch is under the part that matches how it starts.
for key, words in (("eddn_upload", "EDDN"), ("wing_auto", "wing"), ("auto_download_updates", "update")):
    check("%s starts on" % key, '"%s": True,' % key in app)
    check("and the page says so", words in part("## Shared until you switch it off"), words)
for key, words in (("twitch_status", "Live status"), ("tester_bundles", "Help fix EDSMT"),
                   ("squadron_share", "Squadron share"), ("inara_enabled", "Inara"),
                   ("discord_presence", "Rich Presence"), ("wing_link", "Wing link by code")):
    check("%s starts off" % key, '"%s": False,' % key in app)
    check("and the page says so", words in part("## Sent only if you switch it on"), words)
for words in ("password", "Frontier account", "game's memory", "chat", "journal files"):
    check("never: %s" % words, words in part("## Never sent"), words)
check("SECURITY.md points to it", "docs/PRIVACY.md" in read("SECURITY.md"))
check("so does the README", "docs/PRIVACY.md" in read("README.md"))
sec = read("SECURITY.md")
check("SECURITY.md says what linking sends: the code, not a password",
      "What is sent is that code" in sec and "Discord user id" in sec)
check("SECURITY.md covers the support bundle and live status",
      "Help fix EDSMT" in sec and "Live status" in sec)
check("SECURITY.md does not say the community service keeps no Discord id",
      "community service keeps no Discord id" not in sec)
check("SECURITY.md says what /edsmt link keeps, and that unlink deletes it",
      "/edsmt link" in sec and "keeps your Discord user id beside that name" in sec
      and "`/edsmt unlink` deletes it" in sec)
check("SECURITY.md says the libraries are pinned", "requirements-lock.txt" in sec)


ask = part("## A copy of it, or having it deleted")
check("a part on asking for a copy, or for it to go", bool(ask))
check("it gives the address and how long", "privacy@radioraxxla.com" in ask and "one month" in ask)
check("it says we check who is asking first", "a name typed in an email proves nothing" in ask)
check("it says what happens to the finds, both ways",
      "stay on the map with no name" in ask and "come off the map as well" in ask)
check("it owns up to what cannot be changed", "Discord posts" in ask and "backups" in ask)
check("and to using EDSMT again", "shared under your name again" in ask)
check("the change log says so", "A copy of what is held about you" in read("CHANGELOG.md"))

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
