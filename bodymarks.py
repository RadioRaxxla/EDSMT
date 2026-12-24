"""Your star and note on a body, and the bodies you have mined (1.204).

For Where to land. Kept on this PC beside the starred sites (sitebook.json),
never shared. A body is compared by its system and its name with case and
spare spacing aside, and never by the spaces themselves: Ega 11 and Ega 1 1
are two bodies.

Pure: no window, no files.
"""
import survey as SV
from seennote import place

NOTE_MAX = 200


def key(system, body):
    return "%s|%s" % (place(system), place(SV.short_body(system, body)))


def tidy(note):
    """A note as it is kept: one line, not endless."""
    return " ".join(str(note or "").split())[:NOTE_MAX].strip()


def clean(kept):
    """What was read from the file, with anything unreadable left out."""
    out = {}
    for name, mark in (kept.items() if isinstance(kept, dict) else ()):
        if not isinstance(mark, dict):
            continue
        star, note = mark.get("star") is True, tidy(mark.get("note"))
        if star or note:
            out[str(name)] = {"star": star, "note": note}
    return out


def change(kept, name, star=None, note=None):
    """The marks with one body's star or note changed. A body with neither
    is not kept."""
    out = clean(kept)
    mark = dict(out.get(name) or {"star": False, "note": ""})
    if star is not None:
        mark["star"] = bool(star)
    if note is not None:
        mark["note"] = tidy(note)
    out[name] = mark
    return clean(out)


def _took(counts):
    return sum(SV.unpack_counts(counts).values()) > 0


def mined(deposits, sessions):
    """The keys of the bodies you took tonnes from: a deposit with tonnes of
    yours on it, or a session that mined there."""
    out = set()
    for row in deposits or ():
        if row.get("body") and (_took(row.get("mined")) or str(row.get("cycles") or "").strip()):
            out.add(key(row.get("system"), row.get("body")))
    for row in sessions or ():
        if row.get("body") and (_took(row.get("mined")) or _took(row.get("transferred"))):
            out.add(key(row.get("system"), row.get("body")))
    return out


def marked(rows, kept, system=""):
    """The rows with your star and note on them, the rest untouched."""
    out = []
    for row in rows:
        mark = kept.get(key(row.get("system") or system, row.get("body")))
        out.append(dict(row, starred=mark["star"], own_note=mark["note"]) if mark else row)
    return out


def narrow(rows, system="", starred=False, mined_at=None):
    """Only the starred, only where you have mined, or both. `mined_at` is
    None when that is not asked for."""
    return [row for row in rows
            if (not starred or row.get("starred"))
            and (mined_at is None or key(row.get("system") or system, row.get("body")) in mined_at)]


def bare(row):
    """The row as it is copied: without your own star and note."""
    return {name: value for name, value in row.items() if name not in ("starred", "own_note")}
