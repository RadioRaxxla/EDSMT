"""The Ground filter in Find (1.204): the map's own choice, for shared finds.

What each choice hides is markerfilter's rule and is not repeated here. This
says what ground a row of Find has been marked with:

    a deposit   the Terrain you marked on the deposit of yours it is, else
                the "terrain" the community map gives with it
    a site      the Terrain of every deposit of yours at that signal, and
                nothing for a commodity there that you have not marked

A row is hidden only when everything known of it is on ground the choice
hides. One with no mark stays, as on the map, and is counted so Find can say
why it is still there.

No window code: rows and deposits in, a verdict out.
"""

import markerfilter as MF
import ownfinds as OF
import survey as SV

HIDDEN, KEPT, UNMARKED = "hidden", "kept", "unmarked"
SITE_KINDS = ("sites", "intact")


def _place(system, body):
    return SV.fold(system), SV.fold(body)


def _name(text):
    return SV.fold(SV.canonical(text) or text)


class Grounds:
    """Your deposits, looked up by the body they are on. `radius_of(system,
    body)` is a body's radius in metres, or None when it is not known."""

    def __init__(self, deposits=(), radius_of=None):
        self._radius_of = radius_of
        self._bodies = {}
        marked = set()
        for own in deposits or ():
            place = _place(own.get("system"), own.get("body"))
            self._bodies.setdefault(place, []).append(own)
            if MF.ground_name(own.get("terrain")):
                marked.add(place)
        # A body with nothing marked on it has nothing to say.
        self._bodies = {place: rows for place, rows in self._bodies.items() if place in marked}

    def terrains(self, row, kind=""):
        """The Terrain names known for a row, "" for ground not marked. Never
        empty."""
        row = row if isinstance(row, dict) else {}
        if isinstance(row.get("deposit"), dict):
            row = row["deposit"]            # Due a check: a deposit as it is kept
        theirs = MF.ground_name(row.get("terrain"))
        body = row.get("planet") or row.get("body")
        own = self._bodies.get(_place(row.get("system"), body), ())
        if kind in SITE_KINDS:
            return self._site(row, own, theirs)
        if not own:
            return [theirs]
        find = dict(row, commodity=row.get("type") or row.get("commodity"))
        radius = self._radius_of(row.get("system"), body) if self._radius_of else None
        mine = OF.beside(find, own, radius)
        return [MF.ground_name((mine or {}).get("terrain")) or theirs]

    @staticmethod
    def _site(row, own, theirs):
        spot = SV.fold(row.get("spot") or row.get("location") or "1")
        here = [d for d in own if SV.fold(d.get("location") or "1") == spot]
        out = [MF.ground_name(d.get("terrain")) or theirs for d in here]
        held = {_name(d.get("commodity")) for d in here}
        if any(_name(name) not in held for name in row.get("types") or ()):
            out.append(theirs)
        return out or [theirs]

    def verdict(self, row, choice, kind=""):
        """HIDDEN, KEPT, or UNMARKED for one that stays only because its
        ground is not marked."""
        left = [name for name in self.terrains(row, kind)
                if MF.keeps({"terrain": name}, {"ground": choice})]
        if not left:
            return HIDDEN
        return KEPT if any(left) else UNMARKED


def unmarked_line(count):
    """Why finds on unknown ground are still in the list; "" for none."""
    if not count:
        return ""
    return ("%d shown has no ground mark, so it stays." if count == 1
            else "%d shown have no ground mark, so they stay.") % count


def left_out_line(count):
    """How many the Ground choice left out, for Due a check's own line."""
    return "%d left out by Ground." % count if count else ""
