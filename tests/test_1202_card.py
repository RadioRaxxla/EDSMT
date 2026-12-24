"""1.202: the release card says what changed.

The 1.201 card was one paragraph and a note about the downloads; the cards
before it listed what was new, changed and fixed, and read better for it.
The card is the release's short notes, so the short notes now carry those
lists themselves: the entry's opening lines, then New, Changed and Fixed
with the bold opening words of each bullet, then the link and the downloads.
The detail under each bullet stays in the patch notes.

    python tests/test_1202_card.py
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(REPO, "build"))

import release_notes as RN    # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


ENTRY = """Fixes from a tester's notes, and two clearer names. The voice you pick
is the only one you hear.

### Fixed

- **Show on the list did nothing.** It changed the panel behind the list, a
  detail that belongs in the patch notes.
- **A depleted deposit said nothing about it.** More detail, kept off the card.
- A bullet with no opening words in bold, which is detail too.

### Changed

- **One button has a new name, and so has the other, and the name is long
  enough to run on to a second line.** One is for a deposit.

### New — a first thing, a second thing

- **A first thing.** What it does.

### New — a third thing

- **A third thing** for everyone: what it does.
"""

print("== the lists are on the card ==")
short = RN.brief(ENTRY, "9.99999")
lines = short.splitlines()
check("the opening lines come first, as one line",
      lines[0] == "Fixes from a tester's notes, and two clearer names. The voice you pick is the only one you hear.",
      lines[0])
for name in ("New", "Changed", "Fixed"):
    check("%s has a line of its own, in bold" % name, ("**%s**" % name) in lines, short)
order = [lines.index("**%s**" % n) for n in ("New", "Changed", "Fixed")
         if ("**%s**" % n) in lines]
check("New, then Changed, then Fixed", len(order) == 3 and order == sorted(order), order)
check("a bullet is its bold opening words, without the full stop",
      "- Show on the list did nothing" in lines and "- A depleted deposit said nothing about it" in lines, short)
check("and not the detail after them", "panel behind" not in short and "kept off the card" not in short
      and "What it does" not in short and "for everyone" not in short, short)
check("opening words that run on to a second line are one line on the card",
      "- One button has a new name, and so has the other, and the name is long enough to run on to a second line"
      in lines, short)
check("a bullet with nothing in bold is left to the patch notes", "no opening words" not in short, short)
check("a heading that says more is filed under its first word",
      "a first thing, a second thing" not in short and "**New —" not in short, short)
new_at = lines.index("**New**") if "**New**" in lines else -1
check("and two headings of one name are one list",
      lines.count("**New**") == 1 and lines[new_at + 1:new_at + 3] == ["- A first thing", "- A third thing"],
      lines[new_at:new_at + 4])
check("no headings a card would show as hashes", "###" not in short, short)
link = "[Full patch notes](https://github.com/RadioRaxxla/EDSMT/blob/v9.99999/CHANGELOG.md)"
check("the link and the downloads follow the lists",
      link in lines and lines.index(link) > max(order or [0])
      and short.index("EDSMT-Setup.exe") > short.index(link), short)
check("one card's worth", len(short) <= RN.BRIEF_CHARS, len(short))
check("every line is a whole sentence, a list line or a name: none broken in two",
      all(not line or line.startswith(("- ", "**", "[")) or line.rstrip().endswith((".", "!", "?"))
          for line in lines), [l for l in lines if l and not l.startswith(("- ", "**", "["))
                               and not l.rstrip().endswith((".", "!", "?"))])

print("== a long list is counted, not printed ==")
MANY = "A version with a great many fixes.\n\n### Fixed\n\n" + "".join(
    "- **Fix number %d, with enough words to be a real line.** Detail.\n" % n for n in range(1, 31))
short = RN.brief(MANY, "9.99999")
shown = [line for line in short.splitlines() if line.startswith("- Fix number")]
check("some of them are listed", 1 <= len(shown) <= RN.SECTION_MOST, len(shown))
check("the rest are counted", ("- and %d more" % (30 - len(shown))) in short.splitlines(), short)
check("still one card's worth", len(short) <= RN.BRIEF_CHARS, len(short))

print("== opening lines that fill the card leave the lists to the patch notes ==")
LONG = ("This is a sentence about the release. " * 80) + "\n\n### Fixed\n\n- **A fix.** Detail.\n"
short = RN.brief(LONG, "9.99999")
check("under the limit", len(short) <= RN.BRIEF_CHARS, len(short))
check("the link is still there", "CHANGELOG.md)" in short, short[-400:])

print("== a version with nothing at the top keeps its headings, as before ==")
HEADS = "### New — thing 1\n\n- **Thing 1** at length.\n\n### New — thing 2\n\n- **Thing 2** at length.\n"
short = RN.brief(HEADS, "9.99999")
check("its headings are listed", "- New — thing 1\n" in short and "- New — thing 2\n" in short, short)

print("== this version's own card ==")
now = RN.shown(RN.built_version())
body = RN.entry(now)
made = RN.brief(body, now) if body else ""
check("this version's entry was read", bool(body), now)
names = re.findall(r"^### (\w+)", body or "", flags=re.M)
bolds = [words + mark for words, mark in re.findall(
    r"^- \*\*(.+?)[.:,]?\*\*( \(Beta\))?", re.sub(r"\n  +", " ", body or ""), flags=re.M)]
check("it has lists to show", bool(names) and bool(bolds), (names, bolds[:2]))
for name in sorted(set(names)):
    check("its card has %s" % name, ("**%s**" % name) in made.splitlines(), made)
check("and names its first change", bool(bolds) and ("- " + bolds[0]) in made.splitlines(), (bolds[:1], made))
check("in one card's worth", 0 < len(made) <= RN.BRIEF_CHARS, len(made))

print()
print("FAILURES:", len(fails))
for f in fails:
    print("  -", f)
raise SystemExit(1 if fails else 0)
