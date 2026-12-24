"""1.204 (row 822): "My sites page is very complicated".

The rule: a window opens on the one thing most people came for, and
everything else is a click away. It applies to: My sites first; Find,
Earnings, Land and Settings are to follow.
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = open(os.path.join(os.path.dirname(HERE), "edsmt.py"), encoding="utf-8").read()
FAILURES = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else "  %r" % (detail,)))
    if not ok:
        FAILURES.append(name)


start = SRC.index("class SitesWindow(")
body = SRC[start:SRC.index("\n    def refresh(self):", start)]
check("one More button holds the rest", "self.more_button" in body and "def open_more" in SRC)
for name in ("Tidy my finds", "Copy all", "Body filters", "Systems list"):
    check("More offers %s" % name, name in SRC[SRC.index("def open_more"):SRC.index("def _more_var")])
check("Tidy my finds is no longer packed on the top row",
      not re.search(r"self\.tidy_button\.pack\(", body))
check("the systems list starts hidden unless asked for",
      'settings.get("sites_show_places", False)' in body)
check("the body filters start hidden", "self._body_panel.pack_forget()" in body)
check("the note is one line, still naming the galaxy map",
      "SITES_FOOTNOTE_SHORT" in body and "galaxy map" in SRC[SRC.index("SITES_FOOTNOTE_SHORT"):SRC.index("SITES_FOOTNOTE =")])

print("FAILURES: %d" % len(FAILURES))
if FAILURES:
    sys.exit(1)
print("Everything passed.")
