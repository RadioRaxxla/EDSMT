"""1.204: the patch notes window has the look every Radio Raxxla app's patch
notes share: the banner with the version on a radio dial, a strip over each
section with the needle on it, and the Beta tag beside what is untried.

Whether things fit is read from the widgets' own pixels, at each of the five
text sizes, so no font is assumed.

    xvfb-run -a -s "-screen 0 1920x1200x24" python3.12 tests/test_1204_noteslook.py
"""
import json
import os
import re
import struct
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
sys.path.insert(0, HERE)
TMP = tempfile.mkdtemp(prefix="edsmt-noteslook-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["XDG_DATA_HOME"] = os.path.join(TMP, "xdg")
os.environ["HOME"] = TMP

from waitlib import settled, wait_until   # noqa: E402

import patchnotes as PTN   # noqa: E402
import notesart as NA      # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else "   <-- %s" % (extra,)))
    if not cond:
        fails.append(label)


FONTS, IMAGES = os.path.join(REPO, "fonts"), os.path.join(REPO, "images")

print("\n-- what goes where --")
NOTES = """## 9.2

Two things, both small.

Features marked **Beta** are new.

### New \u2014 a box, and its lid

- **A new box.** (Beta) It holds things.
- **A shelf.** It holds boxes.

### Fixed

- The lid closes (Beta) now.

## 9.1

Words.
"""
names = PTN.versions(NOTES)
laid = PTN.layout(PTN.pieces(NOTES, "9.2"), names, "9.2")
kinds = [kind for kind, _v in laid]
check("the banner is first, then the lines, the strips and their points",
      kinds == ["banner", "lead", "strip", "point", "point", "strip", "point"], kinds)
check("the banner has the version and the opening line",
      laid[0][1]["version"] == "9.2" and laid[0][1]["line"] == "Two things, both small.", laid[0])
check("a heading is a title and what follows its dash",
      (laid[2][1]["title"], laid[2][1]["detail"]) == ("New", "a box, and its lid"), laid[2])
check("one with no dash is all title", (laid[5][1]["title"], laid[5][1]["detail"]) == ("Fixed", ""), laid[5])
check("each strip's needle is on its own section",
      all(v["stops"][v["at"]] == v["title"].upper() for k, v in laid if k == "strip"))
check("(Beta) is a tag, and gone from the words",
      laid[3][1] == {"title": "A new box.", "text": "It holds things.", "tag": True, "fixed": False}, laid[3])
check("wherever in the line it was",
      laid[6][1] == {"title": "", "text": "The lid closes now.", "tag": True, "fixed": True}, laid[6])
check("a line without it has none", laid[4][1]["tag"] is False)
check("the line that explains the tag has the tag", laid[1][1]["tag"] is True)
check("the dial: older to the left, newer to the right, the needle always in one place",
      PTN.stations(["5", "4", "3", "2", "1", "0"], "4") == (("0", "1", "2", "3", "4", "5"), 4)
      and PTN.stations(["5", "4"], "5") == (("", "", "", "4", "5", ""), 4),
      (PTN.stations(["5", "4", "3", "2", "1", "0"], "4"), PTN.stations(["5", "4"], "5")))
for told, want in (
        (("The lid says how to open it:", "press the key, or turn it. It then opens."),
         ("The lid says how to open it: press the key, or turn it.", "It then opens.")),
        (("The lid stays shut", "however hard you push."), ("The lid stays shut however hard you push.", "")),
        (("The lid", "of 1.204 (e.g. the red one) shuts. Done."), ("The lid of 1.204 (e.g. the red one) shuts.", "Done.")),
        (("The lid", ", Settings, shuts. Done."), ("The lid, Settings, shuts.", "Done.")),
        (("A new lid.", "It shuts."), ("A new lid.", "It shuts.")),
        (("", "no opening here. None."), ("", "no opening here. None."))):
    check("the bold part is a whole sentence: %s" % want[0][:44], PTN.whole_lead(*told) == want, PTN.whole_lead(*told))
check("a very long opening line stays with the words",
      PTN.layout([("lead", "x" * 300)], (), "9")[0][1]["line"] == ""
      and PTN.layout([("lead", "x" * 300)], (), "9")[1][1]["text"] == "x" * 300)
check("nothing found, nothing drawn", PTN.layout([], names, "8") == [] and PTN.layout(None) == [])

print("\n-- the notes shipped with the app --")
shipped = PTN.read(os.path.join(REPO, "CHANGELOG.md"))
listed = PTN.versions(shipped)
raw = shipped.split("\n## 1.204\n", 1)[1].split("\n## ", 1)[0]
laid = PTN.layout(PTN.pieces(shipped, "1.204"), listed, "1.204")
points = [v for k, v in laid if k == "point"]
in_file = len(re.findall(r"(?m)^- ", raw))
check("every point of 1.204 is there (%d)" % in_file, len(points) == in_file > 100, len(points))
heads = re.findall(r"(?m)^### (.+)$", raw)
check("every section is a strip, in order", [v["title"] for k, v in laid if k == "strip"] == heads, heads)
in_file_beta = len(re.findall(r"\(Beta\)", raw))
check("as many tags as the file has (Beta) (%d)" % in_file_beta,
      sum(v["tag"] for v in points) == in_file_beta > 10, sum(v["tag"] for v in points))
lost = []
for version in listed:
    found = PTN.pieces(shipped, version)
    before = " ".join(" ".join(v) if isinstance(v, tuple) else v for _k, v in found)
    after = []
    for kind, value in PTN.layout(found, listed, version):
        after.append(value["line"] if kind == "banner" else " ".join(
            value.get(key, "") for key in ("title", "detail", "text")))
    # The dash between a strip's title and its detail is the only thing left out.
    one, two = ([w for w in words.split() if w not in ("\u2014", "\u2013", "-")]
                for words in (PTN.untagged(before)[0], " ".join(after)))
    if "".join(one) != "".join(two):
        lost.append(version)
check("no word of any version is dropped or said twice", not lost, lost)

small = [(version, v["title"][-40:], v["text"][:40]) for version in listed
         for k, v in PTN.layout(PTN.pieces(shipped, version), listed, version)
         if k == "point" and v["title"] and v["text"][:1].islower()]
check("no version has a point cut in the middle of a sentence", not small, small[:4])

print("\n-- the look --")
check("the colours are the shared design's",
      [NA.hex_of(c) for c in (NA.GROUND, NA.ORANGE, NA.AMBER, NA.PALE, NA.STATION, NA.NOTCH)]
      == ["#050505", "#ff7a18", "#ffb56a", "#ffdcb4", "#c46e28", "#c45a10"])
check("it can be drawn here", NA.ready(FONTS) and not NA.ready(TMP))


def ink(image, colour):
    """The box round everything in a colour."""
    from PIL import Image, ImageChops
    flat = Image.new("RGB", image.size, colour)
    far = ImageChops.difference(image, flat).convert("L").point(lambda v: 255 if v < 3 else 0)
    return far.getbbox()


banner = laid[0][1]
for width, text in ((662, 1.0), (390, 1.0), (1330, 2.0), (2600, 2.0)):
    unit = NA.unit(width, text, 295 * text)
    args = (width, unit, FONTS)
    image = NA.banner(*args, IMAGES, "EDSMT", banner["version"], banner["stops"], banner["at"], banner["line"])
    check("a banner %d wide is the size its room was made" % width,
          image.size == NA.banner_size(*args, banner["line"]), image.size)
    box = ink(image, NA.ORANGE)
    check("and its orange stays inside it", box and box[0] > 0 and box[1] > 0 and box[2] < width - 1, box)
    check("the dial's words are never under %d pixels a size" % NA.LEAST_TYPE,
          unit * NA.DIAL_TYPE >= NA.LEAST_TYPE * text - 0.01, unit)
bare = NA.banner(662, 0.4, FONTS, TMP, "EDSMT", "1.204", banner["stops"], banner["at"], banner["line"])
check("with no picture files at all there is still a banner", ink(bare, NA.ORANGE) is not None)

tones = NA.theme_look("#000000", "#ff0000", "#00ff00", "#ffffff", "#0000ff", "#0000aa")
for width, text in ((662, 1.0), (390, 1.0), (1330, 2.0)):
    unit = NA.unit(width, text, 295 * text)
    top = NA.banner(width, unit, FONTS, TMP, "EDSMT", "1.204", banner["stops"], banner["at"], banner["line"], tones)
    column = top.crop((0, 0, int(500 * unit), int(400 * unit)))
    used = [any(p[0] > 90 and p[1] < 60 for p in column.crop((0, y, column.width, y + 1)).getdata())
            for y in range(column.height)]
    runs = [y for y in range(1, len(used)) if used[y] != used[y - 1]]
    room = runs[2] - runs[1]          # under "PATCH NOTES", above the number
    check("%d wide: the number stands clear of the words over it" % width, room >= 48 * unit, (room, runs))
    head = NA.strip(width, unit, FONTS, TMP, "New", "", ("NEW", "CHANGED", "FIXED"), 0, tones)
    column = head.crop((0, 0, int(400 * unit), head.height))
    used = [any(p[0] > 90 and p[1] < 60 for p in column.crop((0, y, column.width, y + 1)).getdata())
            for y in range(column.height)]
    runs = [y for y in range(1, len(used)) if used[y] != used[y - 1]]
    room = runs[2] - runs[1]
    check("%d wide: and the needle clear of the heading" % width, room >= 26 * unit, (room, runs))
long_head = "Voice Mode, spoken directions, the proximity sonar and a VoiceAttack profile"
one = NA.strip_size(390, 0.334, FONTS)
two = NA.strip_size(390, 0.334, FONTS, long_head)
check("a strip grows for a long heading", two[1] > one[1], (one, two))
drawn = NA.strip(390, 0.334, FONTS, IMAGES, "New", long_head, ("NEW", "FIXED"), 0)
check("and is the size its room was made", drawn.size == two)


def needle(at):
    """Where the needle is on a plain strip: the pale column at the foot."""
    plain = NA.theme_look("#000000", "#ff0000", "#00ff00", "#ffffff", "#0000ff", "#0000aa")
    image = NA.strip(800, 0.5, FONTS, TMP, "New", "", ("NEW", "CHANGED", "FIXED"), at, plain)
    row = [image.getpixel((x, image.height - 2)) for x in range(image.width)]
    return row.index((255, 255, 255))


places = [needle(i) for i in range(3)]
check("the needle moves along the dial with the section", places == sorted(places) and len(set(places)) == 3, places)
mark = NA.beta_mark(30, FONTS)
check("the Beta tag is a dark letter on orange",
      mark.getpixel((1, 1)) == NA.ORANGE and ink(mark, NA.GROUND) is not None, mark.getpixel((1, 1)))
check("a finished picture is kept, not drawn again",
      NA.strip(390, 0.334, FONTS, IMAGES, "New", long_head, ("NEW", "FIXED"), 0) is drawn)

print("\n-- the pictures it uses --")
for name in (NA.RHINO, NA.BADGE):
    with open(os.path.join(IMAGES, name), "rb") as handle:
        data = handle.read()
    at, chunks = 8, set()
    while at < len(data):
        size, = struct.unpack(">I", data[at:at + 4])
        chunks.add(data[at + 4:at + 8].decode("latin-1"))
        at += 12 + size
    check("%s holds its picture and nothing else" % name, chunks <= {"IHDR", "PLTE", "tRNS", "IDAT", "IEND"}, chunks)
    for spec in ("EDSMT.spec", "EDSMT-onefile.spec"):
        with open(os.path.join(REPO, "build", spec), encoding="utf-8") as handle:
            words = handle.read()
        check("%s goes with %s, and so does the drawing" % (name, spec), name in words and '"notesart"' in words)

print("\n-- the window --")
import customtkinter as ctk   # noqa: E402
import edsmt as A             # noqa: E402

journals = os.path.join(TMP, "journals")
os.makedirs(journals, exist_ok=True)
os.makedirs(os.path.dirname(A.SETTINGS_FILE), exist_ok=True)
with open(A.SETTINGS_FILE, "w", encoding="utf-8") as handle:
    json.dump({"asked_to_share": True, "tour_done": True, "welcome_seen_version": A.APP_VERSION,
               "journal_dir": journals}, handle)
app = A.EDSMT()
app.updates.check = lambda *a, **k: None
troubles = []
app.trouble = lambda where, exc=None, *a, **k: troubles.append((where, repr(exc)))


def ready(win):
    settled(app, 4)
    ok = wait_until(win.drawn, lambda: settled(app, 1), 15, "the pictures")
    settled(app, 3)
    return ok


def controls(widget):
    for child in widget.winfo_children():
        if isinstance(child, (ctk.CTkButton, ctk.CTkComboBox, ctk.CTkLabel)):
            yield child
        elif not isinstance(child, ctk.CTkTextbox):
            yield from controls(child)


def misfits(win):
    """What is not whole and inside the box, line by line down the notes."""
    text, found = win.box._textbox, []
    room = text.winfo_width()
    if text.xview() != (0.0, 1.0):
        found.append(("wider than the box", text.xview()))
    pictures = 0
    for name, (kind, value, _words) in win._art.items():
        text.see(name)
        text.yview(name)
        box = text.bbox(name)
        wide = app.tk.call("image", "width", text.image_cget(name, "image"))
        high = app.tk.call("image", "height", text.image_cget(name, "image"))
        pictures += 1
        if not box or box[0] < 0 or box[0] + wide > room or box[2] < wide or (
                kind != "banner" and box[3] < min(high, text.winfo_height() - box[1])):
            found.append((kind, box, (wide, high), room))
    last = int(text.index("end-1c").split(".")[0])
    for line in range(1, last):
        text.yview("%d.0" % line)
        info = text.dlineinfo("%d.0" % line)
        if info is None or info[0] < 0 or info[0] + info[2] > room:
            found.append((line, info, room))
    if pictures != len(win._art):
        found.append("pictures")
    return found


try:
    settled(app, 6)
    win = app.open_patch_notes("1.204")
    check("the pictures arrive", ready(win) and not troubles, troubles)
    kinds = [kind for kind, _v, _w in win._art.values()]
    check("one banner, on top", kinds.count("banner") == 1 and win.box._textbox.index("art0") == "1.0")
    check("a strip a section", kinds.count("strip") == len(heads), kinds.count("strip"))
    check("a tag for each Beta, and one on the line that explains it",
          kinds.count("tag") == in_file_beta + 1, kinds.count("tag"))
    check("a mark before every point", kinds.count("notch") + kinds.count("fixed") == in_file)
    shown = win.text_shown()
    check("no (Beta) is left in the words", "(Beta)" not in shown)
    flat = " ".join(shown.split())
    missing = [v for v in points if v["title"] not in flat or v["text"] not in flat]
    check("every line of 1.204 is in the window", not missing, missing[:2])
    text = win.box._textbox
    under = {str(text.tag_cget(tag, "spacing3")) for tag in ("alone", "body")}
    check("a point of one sentence has the same space under it as the others",
          len(under) == 1 and under != {"0"} and len(text.tag_ranges("alone")) > 0, under)
    check("nothing can be typed into it", str(win.box._textbox.cget("state")) == "disabled")
    check("the scroll bar is one of the calmed ones", getattr(ctk.CTkScrollbar, "_edsmt_calm", False) is True)
    first = win._photos["art0"]
    settled(app, 6)
    check("at rest nothing is drawn again", win._photos["art0"] is first and win.drawn())
    win.destroy()
    settled(app, 3)

    for key, name, factor in A.TX.SIZES:
        app.apply_text_size(key)
        settled(app, 6)
        win = app.open_patch_notes("1.204")
        ready(win)
        wrong = misfits(win)
        check("%s: every strip, tag and line is whole and inside the window" % name, not wrong, wrong[:4])
        cut = [str(getattr(c, "_text", "") or type(c).__name__) for c in controls(win)
               if c.winfo_width() < c.winfo_reqwidth() or c.winfo_height() < c.winfo_reqheight()
               or c.winfo_rootx() + c.winfo_width() > win.winfo_rootx() + win.winfo_width()]
        check("%s: and every button" % name, not cut, cut)
        if key in ("small", "double"):
            A.tk.Wm.wm_geometry(win, "%dx%d" % A.tk.Wm.wm_minsize(win))
            settled(app, 6)
            ready(win)
            wrong = misfits(win)
            check("%s: in the smallest window too" % name, not wrong, wrong[:4])
        win.destroy()
        settled(app, 3)

    app.apply_text_size("small")
    settled(app, 6)
    win = app.open_patch_notes("1.204")
    ready(win)
    was = win._photos["art0"].width()
    app.apply_text_size("large")
    ready(win)
    wait_until(lambda: win._photos["art0"].width() > was, lambda: settled(app, 1), 10, "the larger banner")
    ready(win)
    check("a text size changed while it is open is worn", win._photos["art0"].width() > was and not misfits(win))
    app.apply_text_size("small")
    settled(app, 6)
    older = next(v for v in listed if any(PTN.section(h)[1] for k, h in PTN.pieces(shipped, v) if k == "head"))
    win.show(older)
    ready(win)
    check("an older version wears it too (%s)" % older,
          win._art["art0"][1]["version"] == older and not misfits(win), misfits(win)[:3])
    win.destroy()
    settled(app, 3)

    for theme in ("contrast", "colourblind"):
        app.theme_worn = theme
        win = app.open_patch_notes("1.204")
        ready(win)
        check("%s: the theme's own colours, no picture behind the words" % theme,
              win.look.pictures is False and NA.hex_of(win.look.orange) == A.ORANGE.lower()
              and str(win.box.cget("fg_color")).lower() == A.VOID.lower(), win.look)
        win.destroy()
        settled(app, 3)
    app.theme_worn = "cockpit"

    real, NA.strip = NA.strip, lambda *a, **k: 1 / 0
    win = app.open_patch_notes("1.204")
    settled(app, 6)
    wait_until(lambda: not win.looks and win.drawn(), lambda: settled(app, 1), 10, "the plain notes")
    NA.strip = real
    shown = " ".join(win.text_shown().split())
    check("a picture that cannot be drawn leaves the same notes in plain words",
          not win._art and all(v["title"] in shown and v["text"] in shown for v in points)
          and all(h.upper() in shown for h in heads) and len(troubles) == 1, troubles)
    check("with the word Beta where the tag was", shown.count("Beta") >= in_file_beta, shown.count("Beta"))
    win.destroy()
    settled(app, 3)
finally:
    try:
        app.destroy()
    except Exception:
        pass

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
