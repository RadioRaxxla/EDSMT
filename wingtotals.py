"""What the wing mined together, for Earnings (1.204).

Each wingmate's current Rhino session - when it started, the tonnes and what
it has sold for - goes with the wing link's beat, and what the link brings
back is added to your own. The figures are for as long as EDSMT has been open
on the link: a wingmate who leaves keeps what they had mined.

Nothing about tonnes is put in a beat until the server's own answer says it
passes them on ("tonnes": true), because it refuses a beat it does not know.
Until then the line says there is no data yet. Pure logic: no window, no
network, no files.
"""
import survey as SV
import wingmates as WM

FLAG = "tonnes"              # in the server's answer: it passes tonnes on
FIELD = "mined"              # in a beat, and in each member of an answer
TONNES_MAX = 100000
CREDITS_MAX = 10 ** 12
SESSIONS_MAX = 40            # kept for one wingmate
NAMES_SHOWN = 8


def _whole(value, most):
    if isinstance(value, bool):
        return 0
    try:
        return max(0, min(most, int(value)))
    except (TypeError, ValueError, OverflowError):
        return 0


def pack(row):
    """One Rhino session as a beat carries it, or None for no session."""
    if not isinstance(row, dict) or row.get("kind") != SV.RHINO:
        return None
    started = str(row.get("started") or "")[:32]
    if not started:
        return None
    return {"s": started,
            "t": _whole(sum(SV.unpack_counts(row.get("mined")).values()), TONNES_MAX),
            "cr": _whole(SV._number(row.get("credits")), CREDITS_MAX)}


def read(value):
    """What a wingmate sent, checked, or None."""
    if not isinstance(value, dict) or not isinstance(value.get("s"), str) or not value["s"]:
        return None
    return {"s": value["s"][:32], "t": _whole(value.get("t"), TONNES_MAX),
            "cr": _whole(value.get("cr"), CREDITS_MAX)}


class Together:
    """What each of the wing has mined while the link has been up."""

    def __init__(self):
        self.passes = False          # the server says it passes tonnes on
        self.since = None            # when the link first answered
        self.mates = {}              # folded name: {"name", "sessions": {s: pack}}

    def hear(self, answer, mates, now):
        """One answer of the wing link: `answer` as the server sent it,
        `mates` the members of it that are yours to see."""
        if self.since is None:
            self.since = now
        self.passes = isinstance(answer, dict) and answer.get(FLAG) is True
        for mate in mates or []:
            got = read(mate.get(FIELD)) if isinstance(mate, dict) else None
            if got is None:
                continue
            name = " ".join(str(mate.get("name") or "").split())[:WM.NAME_MAX] or "A wingmate"
            slot = self.mates.setdefault(WM.fold(name), {"name": name, "sessions": {}})
            slot["sessions"][got["s"]] = got
            for old in sorted(slot["sessions"])[:-SESSIONS_MAX]:
                del slot["sessions"][old]

    def totals(self, rows, me=""):
        """{"tonnes", "credits", "each": [(name, tonnes, credits)]}: you
        first, then the wing by tonnes. `rows` are your own sessions; those
        still going when the link came up, or begun since, are counted."""
        mine = [0, 0]
        for row in rows or []:
            got = pack(row)
            last = SV._epoch(row.get("ended")) or SV._epoch(row.get("started")) if got else 0
            if got and self.since is not None and last >= self.since:
                mine[0] += got["t"]
                mine[1] += got["cr"]
        each = []
        for key, slot in self.mates.items():
            if key != WM.fold(me):
                got = slot["sessions"].values()
                each.append((slot["name"], sum(g["t"] for g in got), sum(g["cr"] for g in got)))
        each.sort(key=lambda e: (-e[1], WM.fold(e[0])))
        return {"tonnes": mine[0] + sum(e[1] for e in each),
                "credits": mine[1] + sum(e[2] for e in each),
                "each": [("You", mine[0], mine[1])] + each}

    def has_data(self):
        """True once a wingmate's tonnes have come in."""
        return bool(self.mates)

    def line(self, rows, linked, me=""):
        """The line on Earnings, or "" when there is no wing to add up."""
        if not self.mates:
            if not linked:
                return ""
            if self.passes:
                return "Wing together: no data yet - no wingmate has sent any tonnes."
            return "Wing together: no data yet - the wing link does not pass tonnes on yet."
        got = self.totals(rows, me)
        each = ", ".join("%s %s t" % (name, format(t, ",")) for name, t, _cr in got["each"][:NAMES_SHOWN])
        more = len(got["each"]) - NAMES_SHOWN
        return "Wing together, since the link came up: %s t, %s Cr sold (%s%s)" % (
            format(got["tonnes"], ","), format(got["credits"], ","), each,
            " and %d more" % more if more > 0 else "")
