"""1.204: one look for the stream pages and every card, the finds posts too.

Asked for: the stream overlay, the viewer card, the session card, the finds
posts and the webhooks all in the design of the picture card. cardlook.py
holds that design once - colours, type, glass - and this holds each of them
to it: the session card, every page the app serves, the session report page,
the stripe of every post to a Discord channel, and a find's own picture card
that now goes with its post.

Every commander, system and figure here is made up.

    python tests/test_1204_cardlook.py
"""
import io
import json
import os
import re
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-cardlook-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

import cardlook as CL          # noqa: E402
import edonline as EDO         # noqa: E402
import sessioncard as SC       # noqa: E402
import sessionpage as SPG      # noqa: E402
import sitecard as SCD         # noqa: E402
import overlay as OV
import streamout as SO         # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


try:
    import findcard as FC
except ImportError as problem:
    FC = None
    check("a find has a card of its own (findcard.py)", False, problem)

print("== the look, held once ==")
check("the colours are plain red, green and blue", all(
    isinstance(c, tuple) and len(c) == 3 and all(0 <= part <= 255 for part in c)
    for c in (CL.INK, CL.PANEL, CL.EDGE, CL.GRID, CL.AMBER, CL.GOLD, CL.TEXT, CL.MUTED, CL.FAINT)))
check("the type is the four files that ship, each there", all(
    os.path.isfile(os.path.join(REPO, "fonts", name)) for name in CL.FONT_FILES.values())
    and len(CL.FONT_FILES) == 4)
check("it loads with no toolkit and no imaging library",
      not re.search(r"^(import|from)\s+(tkinter|customtkinter|PIL|edsmt)", open(
          os.path.join(REPO, "cardlook.py"), encoding="utf-8").read(), re.M))

print("== the session card ==")
check("its colours are the look's own, not a copy",
      (SC.INK, SC.PANEL, SC.EDGE, SC.GRID, SC.AMBER, SC.GOLD, SC.TEXT, SC.MUTED, SC.FAINT)
      == (CL.INK, CL.PANEL, CL.EDGE, CL.GRID, CL.AMBER, CL.GOLD, CL.TEXT, CL.MUTED, CL.FAINT))
check("and its type the same files", set(SC._FACES.values()) == set(CL.FONT_FILES.values()))

check("its panels, rule and type writer are the look's own strokes",
      all(callable(getattr(CL, name, None)) for name in ("glass", "panel", "brackets", "rule", "writer", "foot"))
      and not hasattr(SC, "_glass") and not hasattr(SC, "_brackets"))

print("== every page the app serves ==")
for path, page in sorted(SO.PAGES.items()):
    check("%s wears it: the type, the glass, the thin edge" % path,
          CL.CSS in page and CL.GLASS in page and "font-family: var(--words)" in page
          and "/*LOOK*/" not in page and "/*GLASS*/" not in page)
alerts = SO.SA.respond("/alerts", None, SO._wear)[1].decode("utf-8")
check("the Twitch alerts page wears it too",
      CL.CSS in alerts and CL.GLASS in alerts and "font-family: var(--words)" in alerts
      and "/*LOOK*/" not in alerts and "/*GLASS*/" not in alerts)
check("before the app gives a theme, every page starts in the app's own standard one",
      all(SO._ROOT in page for page in list(SO.PAGES.values()) + [alerts])
      and SO.COLOURS["orange"] == OV.PALETTES["cockpit"]["ORANGE"].lower())

print("== the session report page ==")
report = SPG.report_html({"cmdr": "Bea Quarry", "system": "Made Up 1", "body": "Made Up 1 A 2",
                          "tonnes_total": 186, "tonnes": [("Platinum", 96)], "time_mined": "1 h 12 min"}, "1.204")
check("it is set in the look's type, figures in the look's figures",
      CL.WORDS_STACK in report and CL.FIGURES_STACK in report)
check("on the card's ink with its amber bar and thin edge",
      CL.hex_of(CL.INK) in report and CL.hex_of(CL.AMBER) in report and CL.hex_of(CL.EDGE) in report)
check("and still fetches nothing: one file, no script",
      not re.search(r"https?:|@import|url\(|<link|<script|<img|@font-face", report, re.I))

print("== the posts to a Discord channel ==")
find = {"commodity": "Platinum", "rigs": "4", "amount": "High", "density": "Medium",
        "system": "Made Up 1", "body": "Made Up 1 A 2", "location": "Geological signal 3",
        "lat": 12.3456, "lon": -45.6789, "cmdr": "Someone Else"}
check("every post's stripe is the card's amber",
      EDO.DISCORD_COLOUR == CL.EMBED_COLOUR == (240 << 16 | 160 << 8 | 48)
      and EDO.discord_find_message(find, "Bea Quarry")["embeds"][0]["color"] == CL.EMBED_COLOUR
      and EDO.discord_session_message({"system": "Made Up 1"}, "Bea Quarry")["embeds"][0]["color"] == CL.EMBED_COLOUR
      and EDO.discord_message("Test")["embeds"][0]["color"] == CL.EMBED_COLOUR)

print("== a find's own card ==")
if FC is not None:
    facts = FC.find_facts(find, "Bea Quarry", when=1797948000)
    check("what it says: the commodity, how good, which body, whose",
          facts["commodity"] == "Platinum" and facts["rigs"] == 4 and facts["amount"] == "High"
          and facts["density"] == "Medium" and facts["body"] == "Made Up 1 A 2"
          and facts["system"] == "Made Up 1" and facts["cmdr"] == "Bea Quarry", facts)
    check("never a position on the body, and never who else found it",
          not any(k in facts for k in ("lat", "lon")) and "12.3456" not in json.dumps(facts)
          and "Someone Else" not in json.dumps(facts))
    hidden = FC.find_facts(find, "Bea Quarry", hide=lambda text: "a body" if text else text)
    check("streamer mode's rule is applied to its names",
          hidden["system"] == hidden["body"] == hidden["signal"] == "a body" and hidden["commodity"] == "Platinum")
    check("tiles for what was said, none for what was not",
          FC.tiles(facts) == [("4", "Rigs"), ("High", "Amount"), ("Medium", "Density")]
          and FC.tiles(FC.find_facts({"commodity": "Gold", "rigs": "1"})) == [("1", "Rig")]
          and FC.tiles(FC.find_facts({})) == [])
    try:
        from PIL import Image
        card, texts = FC.render_find(facts, version="1.204")
        check("drawn at one size, on the card's ink, with its amber bar across the top",
              card.size == FC.SIZE and card.getpixel((600, 2)) == CL.AMBER
              and card.getpixel((3, FC.SIZE[1] - 3)) in (CL.INK, CL.GRID), (card.size, card.getpixel((600, 2))))
        check("with the words on it", all(w in texts for w in (
            "EDSMT NEW FIND", "Platinum", "Made Up 1 A 2", "Made Up 1", "Geological signal 3", "4", "Rigs",
            "High", "Medium", "CMDR Bea Quarry", "EDSMT 1.204")), texts)
        check("in the card's own type", SC.STYLE_FONTS_FOUND is True)
        long = FC.render_find(FC.find_facts({"commodity": "X" * 90, "body": "B" * 200, "system": "S" * 200,
                                             "location": "L" * 200, "amount": "A" * 60}, "C" * 80))[1]
        check("a long name is cut short, never run off the card", all(len(t) < 120 for t in long))
        made = FC.find_png(find, "Bea Quarry", version="1.204", when=1797948000)
        name, data = made or ("", b"")
        check("as a PNG with a name of its own, small enough to post",
              re.fullmatch(r"find_platinum_\d{8}-\d{6}\.png", name) is not None
              and data[:8] == b"\x89PNG\r\n\x1a\n" and len(data) < 400000
              and Image.open(io.BytesIO(data)).size == FC.SIZE, (name, len(data)))
    except ImportError as problem:
        print("  NOTE  the drawing was not checked: %s" % problem)
    check("rubbish never raises", FC.find_png(None) is None or isinstance(FC.find_png(None), tuple))

print("== the site card ==")
when = 1797948000
site_rows = [{"id": str(i), "location": spot, "commodity": what, "rigs": str(rigs), "amount": amount,
              "cmdr": "Bea Quarry", "range_m": 150 + 90 * i, "bearing": 50 * i,
              "deposit": {"commodity": what, "rigs": str(rigs), "amount": amount, "density": "Low",
                          "lat": 10.01 + i / 300.0, "lon": -20.005, "location": spot}}
             for i, (what, rigs, amount, spot) in enumerate(
                 (("Platinum", 5, "High", "2"), ("Gold", 3, "Depleted", "2"), ("Painite", 4, "Low", "3")))]


def site(rows, spot="2", **kw):
    got = SCD.facts(rows, spot)
    return SCD.render_site(SCD.rows_for(rows, spot), spot=spot, note=SCD.note(got), when=when, **kw)


def overlaps(draw_card):
    """The pairs of words that touch on a card, and the words off its edge."""
    from PIL import ImageDraw
    seen, real = [], ImageDraw.ImageDraw.text

    def spy(self, xy, value, *a, **kw):
        if str(value).strip():
            seen.append((self.im.size, str(value), self.textbbox(xy, value, font=kw.get("font"),
                                                                anchor=kw.get("anchor"))))
        return real(self, xy, value, *a, **kw)

    ImageDraw.ImageDraw.text = spy
    try:
        card = draw_card()[0]
    finally:
        ImageDraw.ImageDraw.text = real
    mine = [(v, box) for size, v, box in seen if size == card.size]
    bad = [(a, b) for i, (a, p) in enumerate(mine) for b, q in mine[i + 1:]
           if min(p[2], q[2]) - max(p[0], q[0]) > 0 and min(p[3], q[3]) - max(p[1], q[1]) > 0]
    bad += [v for v, box in mine if box[0] < 0 or box[1] < 0 or box[2] > card.size[0] or box[3] > card.size[1]]
    return bad


if not hasattr(SCD, "render_site"):
    check("the site card is drawn in the look (sitecard.render_site)", False)
else:
    try:
        from PIL import Image
        card, texts = site(site_rows, system="Made Up 1", body="Made Up 1 A 2", version="1.204")
        check("the size it has always been, on the card's ink, with its amber bar",
              card.size == (1280, 900) == SCD.SIZE and card.getpixel((600, 2)) == CL.AMBER
              and card.getpixel((3, 897)) in (CL.INK, CL.GRID), (card.size, card.getpixel((600, 2))))
        check("bracketed panels like the other cards",
              all(card.getpixel((box[0] + 8, box[1])) == CL.AMBER for box in (SCD.MAP_PANEL, SCD.LIST_PANEL)))
        joined = " | ".join(texts)
        check("every fact it had: where, which signal, when, what, each find and its position",
              all(w in joined for w in (
                  "EDSMT COMMUNITY SITE", "Made Up 1 A 2", "Made Up 1", "Signal 2", "22 Dec 2026",
                  "3 deposits \u00b7 12 rigs", "DEPOSITS", "Platinum", "1 depleted", "BEST PATCH",
                  "FINDS", "Painite 4R", "10.0100, -20.0050", "Community map: 2 finds, 8 rigs",
                  "First found by Bea Quarry.", "radioraxxla.com/EDSMT", "EDSMT 1.204")), joined)
        check("and no commander of its own on it", "CMDR" not in joined)
        inner = card.getpixel((SCD.MAP_PANEL[0] + 40, SCD.MAP_PANEL[1] + 40))
        check("the map inside keeps the map's own colours", "#%02x%02x%02x" % inner == "#10141c", inner)

        long_system = "Made Up Sector Long Name AB-C d12-345 XY"
        assert len(long_system) == 40
        many = [dict(site_rows[0], id=str(i), commodity="Made Up Mineral Number %02d" % i, cmdr="W" * 40,
                     deposit=dict(site_rows[0]["deposit"], commodity="Made Up Mineral Number %02d" % i,
                                  amount="Medium", density="Medium", lat=-89.1234, lon=-179.1234 + i / 500.0))
                for i in range(30)]
        long_site = lambda: site(many, system=long_system, body=long_system + " AB 12 a", version="1.204")
        check("a 40-character system and 30 finds: no words over words, none off the card",
              not overlaps(long_site), overlaps(long_site)[:4])
        check("what will not fit is counted, not dropped silently",
              sum(1 for t in long_site()[1] if re.fullmatch(r"\+ \d+ more", t)) == 2)
        empty = lambda: SCD.render_site([], note=SCD.note(SCD.facts([])), when=when)
        check("every field empty: still a card, nothing on top of anything",
              empty()[0].size == SCD.SIZE and "Mining map" in empty()[1] and not overlaps(empty), overlaps(empty)[:4])
        long_row = {"system": long_system, "body": long_system + " AB 12 a", "mined": "Platinum:999999",
                    "started": "2026-12-20T02:48:00Z", "ended": "2026-12-21T05:18:00Z"}
        for label, draw_card in (
                ("session, long names", lambda: SC.render_card(SC.card_facts(long_row, "C" * 40), version="1.204")),
                ("session, empty", lambda: SC.render_card(SC.card_facts({}))),
                ("find, long names", lambda: FC.render_find(FC.find_facts(
                    {"system": long_system, "body": long_system + " AB 12 a", "location": "Geological signal 12",
                     "commodity": "Platinum"}, "C" * 40), version="1.204")),
                ("find, empty", lambda: FC.render_find(FC.find_facts({})))):
            check("%s: no words over words" % label, not overlaps(draw_card), overlaps(draw_card)[:4])
    except ImportError as problem:
        print("  NOTE  the drawing was not checked: %s" % problem)

print("== the app sends it with the post ==")
src = open(os.path.join(REPO, "edsmt.py"), encoding="utf-8").read()
post = src.split("def post_discord_find", 1)[1].split("\n    def ", 1)[0]
job = src.split("def discord_send_job", 1)[1].split("\n    def send_discord", 1)[0]
check("a find's post carries its card, shown in the post",
      "self.find_card(record, cmdr)" in post and '"attachment://%s" % picture[0]' in post
      and "picture=picture" in post)
made_site = src.split("def site_card(self", 1)[1].split("\n    def ", 1)[0]
check("the app draws the site card in the look, with the badge and the map's colours",
      "SCD.render_site(" in made_site and "colour=colour_for" in made_site and "SC.load_badge(" in made_site)
check("the card is made by findcard, with the app's commodity colours and badge",
      "FC.find_png(record, cmdr, colour=colour_for, badge=badge" in src)
check("a picture that will not go must not cost the post: it is sent again without",
      "EDO.discord_post_file(" in job and 'bare["embeds"][0].pop("image", None)' in job
      and "EDO.discord_post(hook, bare)" in job)
for spec in ("EDSMT.spec", "EDSMT-onefile.spec"):
    text = open(os.path.join(REPO, "build", spec), encoding="utf-8").read()
    check("%s takes the new files into the build" % spec,
          all('"%s"' % name in text for name in ("cardlook", "sessionpage", "findcard")), spec)

print("\nFAILURES:", len(fails))
for f in fails:
    print("  -", f)
sys.exit(1 if fails else 0)
