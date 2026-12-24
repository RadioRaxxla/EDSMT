"""1.204: wherever EDSMT makes a support bundle it says nothing was sent,
where the file is, and how it reaches the team."""
import io
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-words-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["XDG_DATA_HOME"] = os.path.join(TMP, "xdg")
os.environ["HOME"] = TMP

import reportflow as RPF  # noqa: E402

fails = 0


def check(name, ok, extra=""):
    global fails
    print("  %s  %s%s" % ("PASS" if ok else "FAIL", name, ("  " + repr(extra)) if (extra and not ok) else ""))
    if not ok:
        fails += 1


with io.open(os.path.join(REPO, "edsmt.py"), "r", encoding="utf-8") as handle:
    source = handle.read()

start = source.index("def make_support_bundle(self):")
made = source[start:source.index("def _write_support_bundle(self):", start)]
check("making one says nothing has been sent", "Nothing has been sent" in made)
check("and names the press that sends it", "Send it to the Radio" in made)

page = source[source.index("\"Make a support bundle\""):source.index("\"Trace mode - for support\"")]
check("the button that sends is beside the one that makes",
      "text=\"Send it to the Radio Raxxla team\"" in page and "command=self.send_bundle_now" in page)
check("its tip says the press is the yes", "nothing is sent without it" in page)
check("the maker's tip says nothing is sent", "Nothing is sent." in page)

intro = source[source.index("\"Something wrong? One zip"):source.index("\"Make a support bundle\"")]
check("the section says where the zip is", "EDSMT support" in intro)
check("and both ways it reaches the team", "Attach it to your report" in intro and "goes to us directly" in intro)

for kind in RPF.KINDS:
    words = RPF.status_words(kind, os.path.join(TMP, "EDSMT-support.zip"))
    check("a %s report says nothing was sent and to attach the zip" % kind,
          "Nothing has been sent" in words and "attach EDSMT-support.zip" in words, words)

print("Everything passed." if not fails else "%d FAILED" % fails)
sys.exit(1 if fails else 0)
