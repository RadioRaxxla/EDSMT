"""1.204: the patch notes of every version can be read inside the app.

The welcome window showed this version's headlines and a link to the web for
the rest. It now has "Earlier versions" beside it: a window with a version
picker and that version's notes, read from the file shipped with EDSMT.

    python tests/test_1204_patchnotes.py
"""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-patchnotes-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["XDG_DATA_HOME"] = os.path.join(TMP, "xdg")
os.environ["HOME"] = TMP

import patchnotes as PTN   # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from waitlib import settled   # noqa: E402


fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


NOTES = """# EDSMT - patch notes

The version is in the title bar.

---

## 9.2

Two things, both small.

### New

- **A new box.** It holds things,
  on two lines, with `code` and a [link](https://example.invalid/x).
- A point with no bold opening, *leaning* a little, 2 * 3 left alone.

### Fixed

- **The lid.** It closes.

## 9.1

Old words in a paragraph
that runs on.

## 9.0
"""

print("\n-- reading the notes --")
check("every version, newest first", PTN.versions(NOTES) == ["9.2", "9.1", "9.0"], PTN.versions(NOTES))
check("no notes, no versions", PTN.versions("") == [] and PTN.versions(None) == [])
got = PTN.pieces(NOTES, "9.2")
check("the line under the heading comes first", got[0] == ("lead", "Two things, both small."), got[:1])
check("then each heading in order", [v for k, v in got if k == "head"] == ["New", "Fixed"], got)
check("a point keeps its bold opening apart, joined over its lines, marks taken off",
      got[2] == ("point", ("A new box.", "It holds things, on two lines, with code and a link.")), got[2])
check("a point with no bold opening is all rest", got[3] == ("point", ("", "A point with no bold opening, leaning a little, 2 * 3 left alone.")), got[3])
check("one version's notes stop at the next version", got[-1] == ("point", ("The lid.", "It closes.")), got[-1])
check("a paragraph is one piece", PTN.pieces(NOTES, "9.1") == [("lead", "Old words in a paragraph that runs on.")])
check("a version with nothing under it is empty", PTN.pieces(NOTES, "9.0") == [])
check("so is one that is not there", PTN.pieces(NOTES, "8.0") == [] and PTN.pieces("", "9.2") == [])
check("9.1 is not mistaken for 9.10", PTN.pieces(NOTES.replace("## 9.1\n", "## 9.10\n"), "9.1") == [])
text = PTN.as_text(got)
check("as plain text: headings in capitals, a dot before each point",
      "NEW" in text and "\u2022  A new box. It holds things" in text and "FIXED" in text, text)
check("a file that is not there reads as nothing", PTN.read(os.path.join(TMP, "none.md")) == "")

print("\n-- the notes shipped with the app --")
shipped = PTN.read(os.path.join(REPO, "CHANGELOG.md"))
listed = PTN.versions(shipped)
check("they have this version and earlier ones", len(listed) >= 5, listed)
check("every version listed has something to read", all(PTN.pieces(shipped, v) for v in listed),
      [v for v in listed if not PTN.pieces(shipped, v)])
leftover = [p for v in listed for p in PTN.pieces(shipped, v)
            if any(mark in str(p) for mark in ("**", "](", "`"))
            or PTN._EMPHASIS.search(" ".join(p[1]) if isinstance(p[1], tuple) else p[1])]
check("no markdown marks are left in any of them", not leftover, leftover[:3])

print("\n-- the window --")
import edsmt as A   # noqa: E402

journals = os.path.join(TMP, "journals")
os.makedirs(journals, exist_ok=True)
os.makedirs(os.path.dirname(A.SETTINGS_FILE), exist_ok=True)
with open(A.SETTINGS_FILE, "w", encoding="utf-8") as handle:
    json.dump({"asked_to_share": True, "welcome_seen_version": A.APP_VERSION,
               "journal_dir": journals}, handle)
OPENED = []
A.open_link = lambda url: OPENED.append(url) or True
app = A.EDSMT()
app.updates.check = lambda *a, **k: None


def pump(times=6):
    settled(app, times)


def find(widget, text):
    for child in widget.winfo_children():
        try:
            if isinstance(child, A.ctk.CTkButton) and str(child.cget("text")) == text:
                return child
        except Exception:
            pass
        hit = find(child, text)
        if hit is not None:
            return hit
    return None


try:
    pump()
    win = app.open_patch_notes()
    pump()
    check("it opens", isinstance(win, A.PatchNotesWindow) and bool(win.winfo_exists()))
    check("on this version", win.shown == A.SHOWN_VERSION and win.picker.get() == A.SHOWN_VERSION,
          (win.shown, win.picker.get()))
    check("the picker lists every version", list(win.picker.cget("values")) == listed)
    check("the box holds this version's notes",
          win.text_shown() and PTN.pieces(shipped, A.SHOWN_VERSION)[0][1] in win.text_shown(), win.text_shown()[:120])
    check("it cannot be typed into", str(win.box._textbox.cget("state")) == "disabled")
    check("there is nothing newer than the newest", str(win.newer_button.cget("state")) == "disabled")
    win.older_button.invoke()
    pump(3)
    check("Older steps to the version before", win.shown == listed[1] and win.picker.get() == listed[1], win.shown)
    older = PTN.pieces(shipped, listed[1])
    first_point = next(v for k, v in older if k == "point")
    check("and shows its notes instead", (first_point[0] or first_point[1]) in win.text_shown()
          and PTN.pieces(shipped, listed[0])[0][1] not in win.text_shown(), win.text_shown()[:120])
    win.newer_button.invoke()
    pump(3)
    check("Newer steps back", win.shown == listed[0])
    win.picker._command(listed[-1]) if getattr(win.picker, "_command", None) else win.show(listed[-1])
    pump(3)
    check("picking the oldest shows it, with nothing older to step to",
          win.shown == listed[-1] and str(win.older_button.cget("state")) == "disabled", win.shown)
    web = find(win, "On the web")
    check("the web copy is a click away", web is not None)
    if web is not None:
        web.invoke()
        check("and opens the changelog", OPENED[-1:] == [A.WL.CHANGELOG_URL], OPENED[-1:])
    again = app.open_patch_notes()
    check("asking again brings the same window forward", again is win)
    check("it stays in front of the main window", str(win.transient()) == str(app))
    win.destroy()
    pump(3)

    welcome = A.WelcomeWindow(app)
    pump()
    earlier = find(welcome, "Earlier versions")
    check("the welcome window has Earlier versions beside Full patch notes",
          earlier is not None and find(welcome, "Full patch notes") is not None)
    if earlier is not None:
        earlier.invoke()
        pump()
        opened = app.patch_notes_window
        check("which opens the notes in the app, not the browser",
              isinstance(opened, A.PatchNotesWindow) and bool(opened.winfo_exists())
              and OPENED[-1:] == [A.WL.CHANGELOG_URL] and len(OPENED) == 1, OPENED)
        opened.destroy()
    welcome.destroy()
    pump(3)
finally:
    try:
        app.destroy()
    except Exception:
        pass

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
