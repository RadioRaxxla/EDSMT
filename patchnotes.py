"""The patch notes of every version, read inside the app (1.204).

The notes ship with EDSMT as one file, newest version first, each under a
"## version" heading. This picks one version's part out of it and lays it
out as plain pieces a window can draw:

    ("lead", text)     the line or two under the version's heading
    ("head", text)     a "### New" style heading
    ("point", (bold, rest))   one point: its bold opening and the rest

layout() then says how those go on screen in the notes' own look: the banner,
a strip over each section, and each point with its Beta tag taken out of the
words (notesart.py draws them).

No window code: text in, pieces out.
"""

import re

from beta import MARK

TITLE = "Patch notes"
_EMPHASIS = re.compile(r"\*([^*\s](?:[^*]*[^*\s])?)\*")
NOTHING = "The patch notes could not be read. They are on the web as well."
EMPTY = "Nothing is written for this version."


def read(path):
    """The notes file's text; "" when it cannot be read. Never raises."""
    try:
        with open(path, encoding="utf-8") as handle:
            return handle.read()
    except (OSError, UnicodeDecodeError):
        return ""


def versions(notes):
    """Every version the notes have a part for, newest first, each once."""
    found = []
    for line in str(notes or "").splitlines():
        if line.startswith("## "):
            name = line[3:].strip()
            if name and name not in found:
                found.append(name)
    return found


def _lines(notes, version):
    wanted = "## " + str(version or "").strip()
    inside, out = False, []
    for line in str(notes or "").splitlines():
        if line.startswith("## "):
            if inside:
                break
            inside = line.strip() == wanted
            continue
        if inside:
            out.append(line.rstrip())
    return out


def _plain(text):
    """Markdown's marks taken off a run of words: bold, emphasis, code and
    links."""
    text = " ".join(str(text or "").split()).replace("**", "").replace("`", "")
    text = _EMPHASIS.sub(r"\1", text)
    out, rest = "", text
    while "](" in rest and "[" in rest.split("](", 1)[0]:
        before, after = rest.split("](", 1)
        head, _, shown = before.rpartition("[")
        _target, closed, tail = after.partition(")")
        if not closed:
            break
        out += head + shown
        rest = tail
    return out + rest


def _point(text):
    text = " ".join(str(text or "").split())
    if text.startswith("**") and "**" in text[2:]:
        bold, rest = text[2:].split("**", 1)
        return _plain(bold).strip(), _plain(rest).strip()
    return "", _plain(text)


def pieces(notes, version):
    """One version's notes as the pieces described above, in order. An
    unknown version, or one with nothing under it, is an empty list."""
    out, kind, held = [], "", []

    def close():
        if held:
            text = " ".join(held)
            out.append(("point", _point(text)) if kind == "point" else ("lead", _plain(text)))
        del held[:]

    for line in _lines(notes, version):
        bare = line.strip()
        if not bare or bare == "---":
            close()
            kind = ""
        elif bare.startswith("### "):
            close()
            kind = ""
            out.append(("head", _plain(bare[4:])))
        elif bare.startswith("- "):
            close()
            kind = "point"
            held.append(bare[2:])
        else:
            if not kind:
                kind = "lead"
            held.append(bare)
    close()
    return out


_BETA = re.compile(r"\s*\(%s\)" % MARK, re.IGNORECASE)
EXPLAINS = "Features marked " + MARK
_PARTED = re.compile(r"\s+[\u2014\u2013-]\s+")
FIXED = "fixed"
_ENDED = re.compile(r"[.!?][\"')\]]*$")
_STOP = re.compile(r"[.!?][\"')\]]*\s+(?=\S)")
OLDER = 4              # stations on the dial before the version read
LINE_MOST = 100        # a longer opening line stays out of the banner


def untagged(text):
    """(the words without their "(Beta)", whether there was one)."""
    text = str(text or "")
    bare = _BETA.sub("", text)
    return bare.strip(), bare != text


def whole_lead(bold, rest):
    """A point's bold opening made up to its whole first sentence, and what is
    left: ("The lid stays shut", "however hard you push.") is one sentence, so
    all of it is the opening. A colon ends no sentence. No word is changed."""
    if not bold or not rest:
        return bold, rest
    if _ENDED.search(bold) and not rest[0].islower():
        return bold, rest
    whole = bold + ("" if rest[0] in ",.;:!?)" else " ") + rest
    for stop in _STOP.finditer(whole, len(bold)):
        if not whole[stop.end()].islower():
            return whole[:stop.end()].rstrip(), whole[stop.end():]
    return whole, ""


def section(heading):
    """A heading as (title, detail): "New \u2014 a welcome window" is "New" and
    "a welcome window"."""
    parts = _PARTED.split(str(heading or "").strip(), maxsplit=1)
    return parts[0], parts[1] if len(parts) > 1 else ""


def stations(names, version):
    """The banner's dial: (names, which one the needle is on). Older versions
    to the left, the next newer to the right; a place with no version to name
    is "", so the needle always stands in the same place."""
    names = list(names or ())
    at = names.index(version) if version in names else -1
    if at < 0:
        return ("",) * OLDER + (str(version), ""), OLDER
    older = names[at + 1:at + 1 + OLDER]
    older = [""] * (OLDER - len(older)) + older[::-1]
    return tuple(older + [version, names[at - 1] if at > 0 else ""]), OLDER


def layout(found, names=(), version=""):
    """pieces() as what the window draws, in order:

        ("banner", {version, line, stops, at})
        ("strip", {title, detail, stops, at})
        ("lead", {text, tag})         tag: this is the line that explains the tag
        ("point", {title, text, tag, fixed})

    Every word of every piece is in exactly one of them; "(Beta)" is only the
    flag. Nothing found, nothing to draw."""
    found = list(found or ())
    if not found:
        return []
    line = ""
    if found[0][0] == "lead" and len(found[0][1]) <= LINE_MOST:
        line = found.pop(0)[1]
    stops, at = stations(names, version)
    out = [("banner", {"version": str(version), "line": line, "stops": stops, "at": at})]
    kinds = []
    for kind, value in found:
        if kind == "head" and section(value)[0].upper() not in kinds:
            kinds.append(section(value)[0].upper())
    title = ""
    for kind, value in found:
        if kind == "head":
            title, detail = section(value)
            out.append(("strip", {"title": title, "detail": detail, "stops": tuple(kinds),
                                  "at": kinds.index(title.upper())}))
        elif kind == "point":
            (bold, one), (rest, two) = untagged(value[0]), untagged(value[1])
            bold, rest = whole_lead(bold, rest)
            out.append(("point", {"title": bold, "text": rest, "tag": one or two,
                                  "fixed": title.lower() == FIXED}))
        else:
            out.append(("lead", {"text": value, "tag": value.startswith(EXPLAINS)}))
    return out


def as_text(found):
    """pieces() as plain text, for copying and for the tests."""
    lines = []
    for kind, value in found or ():
        if kind == "head":
            lines.extend(["", value.upper()])
        elif kind == "point":
            bold, rest = value
            lines.append("\u2022  " + " ".join(p for p in (bold, rest) if p))
        else:
            lines.append(value)
    return "\n".join(lines).strip()
