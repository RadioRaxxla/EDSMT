"""1.204: every theme of the app reaches every stream page.

The OBS pages and the second screen are drawn in one look (cardlook.py) and
coloured by the theme the commander picked. This holds that for each theme
the app has: the eight colours handed to the pages are that theme's own,
each a plain colour, and each page puts them on - its words, its glass and
the thin edge and grid of the glass.

    python tests/test_1204_obsthemes.py
"""
import json
import os
import re
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-obsthemes-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

import overlay as OV       # noqa: E402
import streamout as SO     # noqa: E402
import edsmt as A          # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


NAMES = {"orange": "ORANGE", "amber": "AMBER", "text": "TEXT", "dim": "DIM",
         "void": "VOID", "green": "GREEN", "red": "RED", "cyan": "CYAN"}
HEX = re.compile(r"#[0-9a-f]{6}")

print("== each theme, as the pages are handed it ==")
check("the app has more than one theme", len(OV.PALETTES) > 1, list(OV.PALETTES))
seen = set()
try:
    for theme in OV.PALETTES:
        A.apply_app_theme(theme)
        full = OV.theme_palette(theme)
        handed = A.EDSMT.stream_colours()
        check("%s: the eight colours are the theme's own" % theme,
              handed == {low: full[up] for low, up in NAMES.items()}, handed)
        state = SO.stream_state(cmdr="Bea Quarry", colours=handed, version="1.204")
        check("%s: and reach the page's data unchanged, each a plain colour" % theme,
              all(HEX.fullmatch(state["colours"][low]) and state["colours"][low] == full[up].lower()
                  for low, up in NAMES.items()), state["colours"])
        seen.add(tuple(sorted(state["colours"].items())))
finally:
    A.apply_app_theme("cockpit")
check("the themes are not all one", len(seen) > 1, len(seen))

print("== each page puts them on ==")
for path in ("/overlay", "/viewer", "/cards", "/strip", "/panel", "/bar", "/screen"):
    page = SO.PAGES[path]
    check("%s takes each colour by its name from the data" % path,
          'sheet.setProperty("--" + key, colours[key])' in page and "s.colours" in page)
    check("%s is drawn with those names and no colour of its own for words or glass" % path,
          all("var(--%s)" % name in page for name in ("orange", "text", "dim"))
          and "var(--panel)" in page and "var(--edge)" in page)
for path in ("/overlay", "/viewer", "/cards", "/strip", "/panel", "/bar"):
    page = SO.PAGES[path]
    check("%s: the glass, its edge and its grid follow the theme too" % path,
          all(part in page for part in ('sheet.setProperty("--panel", wash(colours.void, alpha))',
                                        'sheet.setProperty("--edge", wash(colours.dim, 0.5))',
                                        'sheet.setProperty("--grid", wash(colours.dim, 0.1))')))
page = SO.PAGES["/screen"]
check("/screen: its cards, their edge and their grid follow the theme too",
      all(part in page for part in ('sheet.setProperty("--panel", wash(colours.dim, 0.12))',
                                    'sheet.setProperty("--edge", wash(colours.dim, 0.5))',
                                    'sheet.setProperty("--grid", wash(colours.dim, 0.1))')))

print("== the Twitch alerts page, which has its data of its own ==")
queue = SO.SA.AlertQueue()
queue.colours = {"orange": "#112233"}
page = SO.SA.respond("/alerts", queue, SO._wear)[1].decode("utf-8")
check("/alerts takes each colour by its name from the data",
      'sheet.setProperty("--" + key, colours[key])' in page and "said.colours" in page)
check("/alerts: the glass, its edge and its grid follow the theme too",
      all(part in page for part in ('sheet.setProperty("--panel", wash(colours.void, 0.78))',
                                    'sheet.setProperty("--edge", wash(colours.dim, 0.5))',
                                    'sheet.setProperty("--grid", wash(colours.dim, 0.1))')))
check("and is handed the theme's colours",
      json.loads(SO.SA.respond("/alerts.json", queue, SO._wear)[1])["colours"] == {"orange": "#112233"})

print("\nFAILURES:", len(fails))
for f in fails:
    print("  -", f)
sys.exit(1 if fails else 0)
