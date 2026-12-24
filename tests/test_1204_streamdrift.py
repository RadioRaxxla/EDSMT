"""1.204: the stream pages' own colours are the shared theme's cockpit.

They are what a page wears when it is handed no colours, and they used to be
a second copy that stayed behind when the shared theme changed.

    python tests/test_1204_streamdrift.py
"""
import json
import os
import re
import subprocess
import sys
import tempfile

os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="edsmt-streamdrift-")
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
import streamout as SO  # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


with open(os.path.join(HERE, "themes_shared.json"), encoding="utf-8") as fh:
    cockpit = {k: v.lower() for k, v in json.load(fh)["themes"]["cockpit"].items()}
want = {name: cockpit[name.upper()]
        for name in ("orange", "amber", "text", "dim", "void", "green", "red", "cyan")}

check("the fallback colours are the shared cockpit's", SO.COLOURS == want, SO.COLOURS)
check("a state handed no colours carries them", SO.stream_state()["colours"] == want,
      SO.stream_state()["colours"])

ground = "rgba(%d, %d, %d, 0.62)" % tuple(int(want["void"][i:i + 2], 16) for i in (1, 3, 5))
for path, page in sorted(SO.PAGES.items()):
    # The card look's own colours come first and the theme's over them: the last one said is the one worn.
    sheet = " ".join(re.findall(r":root \{([^}]*)\}", page))
    said = dict(re.findall(r"--([a-z]+): (#[0-9a-f]{6});", sheet))
    got = {name: said.get(name) for name in want}
    check("%s starts in them" % path, got == want, got)
    check("%s has the panel on that ground" % path, "--panel: %s;" % ground in page, ground)
check("the hologram page starts in the theme's orange",
      'colour = "%s";' % want["orange"] in SO.HOLOGRAM_PAGE)

probe = ("import sys; sys.path.insert(0, %r); import streamout; "
         "print(sorted(m for m in ('edsmt', 'tkinter', 'customtkinter') if m in sys.modules))" % REPO)
loaded = subprocess.run([sys.executable, "-c", probe], capture_output=True, text=True,
                        encoding="utf-8", check=False).stdout.strip()
check("streamout still loads without the app or its windows", loaded == "[]", loaded)

print("FAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
