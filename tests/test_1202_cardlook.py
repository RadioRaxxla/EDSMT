"""1.202: every stat card in the app has one look.

"Please make all the cards and that unified themes." A stat card is a number
with its name over it, in a box. They are made by the one stat_card() (and
restyled by the one restyle_card() beside it) from one table of values -
STAT_CARD - so the title's and the figure's fonts, the padding, the border,
the corner radius and the colours are the same on the Earnings tab, the band
over the map, and anywhere a card is added. The table follows the theme.

The built windows are walked: Earnings, the Map band, Find, Powerplay, the
Leaderboard and the welcome window. Every box with a border and two labels
(a title over a figure) must be a stat card, and every stat card must carry
the table's values. The source is read for any other place that sets them.

    xvfb-run -a -s "-screen 0 1920x1200x24" python3.12 tests/test_1202_cardlook.py
"""
import faulthandler
import json
import os
import re
import sys
import tempfile

faulthandler.dump_traceback_later(300, exit=True)
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-cardlook1203-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["XDG_DATA_HOME"] = os.path.join(TMP, "xdg")
os.environ["HOME"] = TMP

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from waitlib import settled   # noqa: E402


fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


try:
    import edsmt as A
except Exception as exc:   # noqa: BLE001
    print("  FAIL  the app did not load: %s" % exc)
    sys.exit(1)

SRC = open(os.path.join(REPO, "edsmt.py"), encoding="utf-8").read()

print("== one table, one maker ==")
LOOK = A.STAT_CARD
check("the table has the values every card wears",
      all(k in LOOK for k in ("fg_color", "border_color", "border_width", "corner_radius", "title_font",
                              "figure_font", "pad_x")), sorted(LOOK))
check("one maker: stat_card, and restyle_card beside it", callable(A.stat_card) and callable(A.restyle_card))
body = SRC.split("def stat_card(")[1].split("class CardBand")[0]
outside = SRC.replace(body, "")
check("only the helper builds a card's frame from the table",
      len(re.findall(r'ctk\.CTkFrame\([^)]*STAT_CARD\[', SRC)) == 1)
check("no other place has a rounded, bordered frame with the table's radius and border",
      not re.findall(r'CTkFrame\([^)]*corner_radius=6[^)]*border_width=1', outside)
      and not re.findall(r'CTkFrame\([^)]*border_width=1[^)]*corner_radius=6', outside))
check("the cards' fonts are set in the helper alone (STAT_CARD's own entries)",
      SRC.count('LOOK["title_font"]') + SRC.count('look["title_font"]') == 1)
check("both windows make their cards by stat_card",
      "stat_card(self.card_row, name" in SRC and "stat_card(self.frame, name" in SRC)
check("the theme refills the table in place, so a themed app has themed cards",
      "STAT_CARD.update(_stat_card_look())" in SRC)

_HOME = tempfile.mkdtemp(prefix="edsmt-cardlook-home-", dir=TMP)
A.DATA_DIR = _HOME
A.SETTINGS_FILE = os.path.join(_HOME, "settings.json")
_J = os.path.join(_HOME, "journals")
os.makedirs(_J, exist_ok=True)
with open(A.SETTINGS_FILE, "w", encoding="utf-8") as f:
    json.dump({"asked_to_share": True, "welcome_seen_version": A.APP_VERSION, "journal_dir": _J}, f)
app = A.EDSMT()
app.settings["tools_as_tabs"] = False
app.updates.check = lambda *a, **k: None
app._cards_at = 1e12


def pump(n=6):
    settled(app, n)


def walk(widget):
    yield widget
    for child in widget.winfo_children():
        yield from walk(child)


def labels_of(frame):
    return [c for c in frame.winfo_children() if isinstance(c, A.ctk.CTkLabel)]


def cards_in(root):
    return [w for w in walk(root) if isinstance(w, A.ctk.CTkFrame) and hasattr(w, "stat_title")]


def lookalikes(root):
    """Bordered boxes holding a title label over a figure label that are not
    stat cards: a number in a box drawn by hand."""
    out = []
    for w in walk(root):
        if not isinstance(w, A.ctk.CTkFrame) or hasattr(w, "stat_title"):
            continue
        try:
            bordered = int(w.cget("border_width")) >= 1
        except Exception:
            continue
        kids = w.winfo_children()
        if bordered and len(kids) == 2 and all(isinstance(k, A.ctk.CTkLabel) for k in kids):
            out.append(w)
    return out


def wears(card, compact=False):
    look = dict(A.STAT_CARD, **(A.STAT_CARD_COMPACT if compact else {}))
    title, figure = card.stat_title, card.stat_value
    return (card.cget("fg_color") == look["fg_color"] and card.cget("border_color") == look["border_color"]
            and int(card.cget("border_width")) == look["border_width"]
            and int(card.cget("corner_radius")) == look["corner_radius"]
            and tuple(title.cget("font")) == tuple(look["title_font"])
            and tuple(figure.cget("font")) == tuple(look["figure_font"])
            and title.cget("text_color") == look["title_colour"]
            and title.pack_info()["padx"] == look["pad_x"]
            and figure.pack_info()["padx"] == look["pad_x"])


def font_of(label):
    font = label.cget("font")
    return (font.cget("family"), font.cget("size"), font.cget("weight")) if hasattr(font, "cget") else tuple(font)


print("== the built windows ==")
seen = {}
app.geometry("1400x900+0+0")
pump(8)
seen["the Map band"] = app.map_band.frame
windows = {"Earnings": app.open_earnings}
for name, opener in (("Find", "open_find"), ("Powerplay", "open_powerplay"), ("the Leaderboard", "open_leaderboard")):
    if hasattr(app, opener):
        windows[name] = getattr(app, opener)
opened = []
for name, opener in windows.items():
    try:
        win = opener()
    except Exception as exc:   # noqa: BLE001
        check("%s opens" % name, False, exc)
        continue
    pump(6)
    seen[name] = win if win is not None else app
    opened.append(win)
try:
    seen["the welcome window"] = A.WelcomeWindow(app, screen=(1920, 1080))
    pump(6)
except Exception as exc:   # noqa: BLE001
    check("the welcome window opens", False, exc)
total = 0
for name, root in seen.items():
    mine = cards_in(root)
    total += len(mine)
    check("%s: no number in a bordered box that is not a stat card" % name, not lookalikes(root),
          [(w.winfo_class(), [k.cget("text") for k in w.winfo_children()]) for w in lookalikes(root)][:3])
    bad = [c.stat_title.cget("text") for c in mine if not wears(c, getattr(c, "stat_compact", False))]
    check("%s: its %d stat card(s) wear the table" % (name, len(mine)), not bad, bad)
check("Earnings has its eleven, the band its thirteen",
      len(cards_in(seen["Earnings"])) == 11 and len(cards_in(seen["the Map band"])) == 13,
      (len(cards_in(seen["Earnings"])), len(cards_in(seen["the Map band"]))))

print("== the same card on both ==")
earn = cards_in(seen["Earnings"])[0]
band_card = cards_in(seen["the Map band"])[0]
check("a card on Earnings and one on the band have the same border, radius and colours",
      earn.cget("border_color") == band_card.cget("border_color") and earn.cget("fg_color") == band_card.cget("fg_color")
      and earn.cget("corner_radius") == band_card.cget("corner_radius")
      and earn.cget("border_width") == band_card.cget("border_width"))
check("and the same type, while the band is in the full type",
      app.map_band.compact or font_of(earn.stat_value) == font_of(band_card.stat_value),
      (font_of(earn.stat_value), font_of(band_card.stat_value)))
band = app.map_band
band._set_compact(True)
pump(4)
check("compact is the same card in the smaller type from the same table",
      all(wears(box, True) for box, _v in band.cards.values()))
band._set_compact(False)
pump(4)
check("and back to the full look from the same table",
      all(wears(box, False) for box, _v in band.cards.values()))
for win in opened:
    try:
        win.destroy()
    except Exception:
        pass
try:
    app.destroy()
except Exception:
    pass
print("FAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
