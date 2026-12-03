"""Your own finds on the community map are yours (1.202).

Every find goes to the community map with the CMDR name that marked it. A
find there under your own name is yours whether or not this PC's records
still hold it: a new PC, a second install, a records file put back from an
older copy. Until 1.202 such a find was drawn as somebody else's - "shared
by" your own name, with no UPDATE and no Edit - and marking it again to get
it back put a second copy of it on the map.

Now a find under your name with no deposit of yours beside it is written
back into your records when the map's answer for its body arrives, once.
One you then delete, rename or move is remembered by where it was, so the
map's older copy of it is not brought back a second time.

Pure: it is handed the map's rows, your records, your name and the settings
dict. No window, no network, no file of its own.
"""
import datetime as _dt
import math as _math
import time as _time

import survey as SV

# In the settings: where finds of yours were deleted, renamed or moved.
KEY = "own_finds_let_go"
KEEP_MOST = 2000
# What a brought-back find says in its notes.
NOTE = "Brought back from the community map"
# The same commodity this close to one of yours is that one.
SAME_FIND_M = 40.0
# Anything of yours this close is the same rock under another name: a find
# renamed before 1.202 left its older name on the map.
SAME_SPOT_M = 25.0
# With no radius for the body there are no metres to measure: two positions
# are one find when they agree this closely, in degrees, on both axes.
SAME_DEGREES = 0.001
# The community map's own rule for one spot: within this many degrees on both
# axes, longitude measured on the ground and across 180 degrees. It does not
# depend on the body's radius, and it is the reach of a deleted find's let-go
# record: every copy of that spot is one, 60 m apart or not.
ONE_SPOT_DEG = 0.001


def name_key(name):
    """A CMDR name as it is compared: case, spacing and a leading "CMDR"
    aside."""
    text = " ".join(str(name or "").split()).lower()
    if text.startswith("cmdr "):
        text = text[5:].strip()
    return text


def is_mine(row, cmdr):
    """True when a map row carries your CMDR name. Never with no name: the
    game has not said who is playing yet, and nothing is anybody's."""
    me = name_key(cmdr)
    return bool(me) and name_key((row or {}).get("cmdr")) == me


def map_id(row):
    """The community map's own number for a find drawn from it ("shared-466"
    is 466), or None for anything else."""
    text = str((row or {}).get("id") or "")
    if not text.startswith("shared-") or not text[7:].isdigit():
        return None
    return int(text[7:])


def _place(row):
    try:
        return float(row["lat"]), float(row["lon"])
    except (KeyError, TypeError, ValueError):
        return None


def one_spot(a, b):
    """True when two rows are one spot by the community map's own rule
    (ONE_SPOT_DEG on both axes). False when either has no position."""
    one, two = _place(a or {}), _place(b or {})
    if one is None or two is None:
        return False
    squeeze = max(0.001, _math.cos(_math.radians(max(-89.999, min(89.999, one[0])))))
    across = abs(two[1] - one[1])
    across = min(across, 360.0 - across) * squeeze
    return abs(two[0] - one[0]) <= ONE_SPOT_DEG and across <= ONE_SPOT_DEG


def apart(a, b, radius_m=None):
    """How far apart two rows are: metres with a radius for the body, else
    None when they agree to SAME_DEGREES and infinity when they do not. None
    as well when either has no position."""
    one, two = _place(a or {}), _place(b or {})
    if one is None or two is None:
        return None
    try:
        radius = float(radius_m or 0)
    except (TypeError, ValueError):
        radius = 0.0
    if radius > 0:
        return SV.surface_range_m(one[0], one[1], two[0], two[1], radius)
    dlon = abs(one[1] - two[1])
    dlon = min(dlon, 360.0 - dlon)
    close = abs(one[0] - two[0]) <= SAME_DEGREES and dlon <= SAME_DEGREES
    return 0.0 if close else float("inf")


def beside(row, deposits, radius_m=None):
    """The deposit of yours a map row is: the same commodity within
    SAME_FIND_M, or anything of yours within SAME_SPOT_M. None when there is
    none."""
    wanted = SV.fold(SV.canonical((row or {}).get("commodity")) or (row or {}).get("commodity"))
    best = None
    for own in deposits or []:
        metres = apart(row, own, radius_m)
        if metres is None:
            continue
        same = SV.fold(SV.canonical(own.get("commodity")) or own.get("commodity")) == wanted
        if metres <= (SAME_FIND_M if same else SAME_SPOT_M) and (best is None or metres < best[1]):
            best = (own, metres)
        elif same and one_spot(row, own) and best is None:
            # The map joins these two as one spot, so this is that find.
            best = (own, SAME_FIND_M)
    return best[0] if best else None


def _same_body(a, b):
    return (SV.fold(a.get("system")) == SV.fold(b.get("system"))
            and SV.fold(a.get("body")) == SV.fold(b.get("body")))


class LetGo:
    """Where finds of yours were deleted, renamed or moved - kept in the
    settings it is given, so the map's older copy stays off your records."""

    def __init__(self, settings):
        self.settings = settings if isinstance(settings, dict) else {}

    def _book(self):
        book = self.settings.get(KEY)
        if not isinstance(book, list):
            book = self.settings[KEY] = []
        return book

    def add(self, deposit):
        """Remember where this deposit was. True when it was new."""
        if _place(deposit or {}) is None:
            return False
        entry = {"system": str(deposit.get("system") or ""), "body": str(deposit.get("body") or ""),
                 "commodity": str(deposit.get("commodity") or ""),
                 "lat": "%.6f" % float(deposit["lat"]), "lon": "%.6f" % float(deposit["lon"])}
        book = self._book()
        if entry in book:
            return False
        book.append(entry)
        del book[:-KEEP_MOST]
        return True

    def has(self, row, radius_m=None):
        """True when this map row is one you let go of."""
        wanted = SV.fold(SV.canonical((row or {}).get("commodity")) or (row or {}).get("commodity"))
        for entry in self._book():
            if not isinstance(entry, dict) or not _same_body(entry, row or {}):
                continue
            if SV.fold(SV.canonical(entry.get("commodity")) or entry.get("commodity")) != wanted:
                continue
            # The map's own distance for one spot, not 40 m: a find the map
            # holds twice, 60 m apart, is let go of both times.
            if one_spot(row, entry):
                return True
            metres = apart(row, entry, radius_m)
            if metres is not None and metres <= SAME_FIND_M:
                return True
        return False


def to_bring_back(rows, deposits, cmdr, radius_m=None, let_go=None):
    """The map rows under your name that your records do not hold: no
    deposit of yours beside them, and not one you let go of. In the map's
    order; two of the map's own doubles come back as one."""
    out = []
    for row in rows or []:
        if not is_mine(row, cmdr) or _place(row) is None:
            continue
        if beside(row, deposits, radius_m) is not None:
            continue
        if beside(row, out, radius_m) is not None:
            continue
        if let_go is not None and let_go.has(row, radius_m):
            continue
        out.append(row)
    return out


def _stamp(text):
    """The map's date as the records write theirs, or ""."""
    text = str(text or "").strip()
    if not text:
        return ""
    try:
        when = _dt.datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return ""
    if when.tzinfo is None:
        when = when.replace(tzinfo=_dt.timezone.utc)
    return _time.strftime("%Y-%m-%dT%H:%M:%SZ", _time.gmtime(when.timestamp()))


def as_deposit(row, now=None):
    """A map row as the fields of a deposit in your records: what the map
    holds of it, dated when you first marked it, and a note saying where it
    came back from."""
    row = row or {}
    now = _time.time() if now is None else now
    out = {
        "system": str(row.get("system") or ""), "body": str(row.get("body") or ""),
        "location": str(row.get("location") or ""),
        "commodity": str(row.get("commodity") or ""),
        "rigs": str(row.get("rigs") or ""), "density": str(row.get("density") or ""),
        "amount": str(row.get("amount") or ""),
        "lat": "%.6f" % float(row["lat"]), "lon": "%.6f" % float(row["lon"]),
        "status": str(row.get("status") or "") or SV.STATUS_REPORTED,
        "cmdr": str(row.get("cmdr") or ""),
        "recorded": _stamp(row.get("created")) or _stamp(row.get("when")),
        "notes": SV.stamp_note("", NOTE, _time.localtime(now)),
    }
    days = row.get("worked_out_days")
    if SV.is_depleted(out["amount"]) and days not in (None, ""):
        try:
            out["depleted_at"] = _time.strftime(
                "%Y-%m-%dT%H:%M:%SZ", _time.gmtime(now - float(days) * 86400.0))
        except (TypeError, ValueError):
            pass
    return out


def brought_line(count, body):
    """The one line said when finds come back."""
    if count == 1:
        return ("1 find of yours on %s was on the community map and not in this PC's "
                "records: brought back. It is yours to update, edit and delete." % body)
    return ("%d finds of yours on %s were on the community map and not in this PC's "
            "records: brought back. They are yours to update, edit and delete." % (count, body))


def whose_line(row, cmdr, anonymous="another commander"):
    """Whose a map row is, for the detail panel."""
    if is_mine(row, cmdr):
        return "on the community map under your name"
    return "shared by %s" % ((row or {}).get("cmdr") or anonymous)
