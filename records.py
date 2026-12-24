"""Your personal records, for Earnings (1.204).

The best session by credits, the most tonnes in one, and the best credits an
hour, out of every session kept on this PC. A session of under ten minutes
counts for none of them: a sale caught seconds after it began would come out
at a rate nobody could mine at.

Watch says when the session now running, or the one just ended, has passed
one of them: what the stream markers and the chat post for a record go by.

Pure: no window, no files.
"""
import journalrows as JR
import survey as SV

LEAST_S = 600.0
NAMES = ("Best session", "Most tonnes", "Best Cr/hr")


def _figures(row):
    return (SV.earned(row), JR.session_tonnes(row)[0], SV.credits_per_hour(row))


def where(row):
    """"Ega A 3, 2026-12-20": the place and the day of a session."""
    system = str(row.get("system") or "").strip()
    body = SV.short_body(system, row.get("body"))
    place = " ".join(part for part in (system, body) if part)
    return ", ".join(part for part in (place, str(row.get("started") or "")[:10]) if part)


def best(rows):
    """{name: {"value", "where"}} for the records there are. The first session
    to reach a figure keeps it. Never raises on a row it cannot read."""
    found = {}
    counted = []
    for row in rows or ():
        try:
            if SV.session_hours(row) * 3600.0 >= LEAST_S:
                counted.append((str(row.get("started") or ""), _figures(row), row))
        except (AttributeError, TypeError, ValueError):
            continue
    for _started, figures, row in sorted(counted, key=lambda item: item[0]):
        for name, value in zip(NAMES, figures):
            if value > 0 and value > found.get(name, {}).get("value", 0):
                found[name] = {"value": value, "where": where(row)}
    return found


def _told(name, value):
    """"most tonnes in a session, 312 t": a record in words. Never a place."""
    if name == "Most tonnes":
        return "most tonnes in a session, {:,} t".format(int(value))
    if name == "Best session":
        return "best session, {:,} cr".format(int(value))
    return "best credits an hour, {:,} cr".format(int(value))


class Watch:
    """The session in progress against the records before it. step() is given
    every session kept and the one to watch, over and over; it answers with
    the records passed since the last call, in words, each once a session.

    A session seen for the first time says nothing for what it has already
    passed: EDSMT was started in the middle of it, or it ended before that.
    With no record to beat there is none to announce."""

    def __init__(self):
        self.key = ""
        self.running = False
        self.said = set()
        self._before = (None, {})

    def _best_before(self, rows, key):
        """The records without this session, worked out again only when a
        session has been added or taken away."""
        others = [row for row in rows or () if str(row.get("started") or "") != key]
        mark = (key, len(others))
        if self._before[0] != mark:
            self._before = (mark, best(others))
        return self._before[1]

    def _passed(self, rows, row, running):
        before = self._best_before(rows, self.key)
        if SV.session_hours(row) * 3600.0 < LEAST_S:
            return {}
        out = {}
        for name, value in zip(NAMES, _figures(row)):
            if name == "Best Cr/hr" and running:
                continue            # it moves with every minute until the end
            if name == "Most tonnes" and running and JR.session_tonnes(row)[1] != "to ship":
                continue            # still in the Rhino: counted once it is aboard
            old = before.get(name, {}).get("value", 0)
            if old > 0 and value > old:
                out[name] = value
        return out

    def step(self, rows, row, running):
        """(records, ended): the records just passed, in words, and whether
        the session watched has just ended. Never raises."""
        try:
            key = str((row or {}).get("started") or "")
            if not key:
                return [], False
            if key != self.key:
                self.key, self.running = key, bool(running)
                self.said = set(self._passed(rows, row, running))
                return [], False
            ended = self.running and not running
            self.running = bool(running)
            new = [(name, value) for name, value in self._passed(rows, row, running).items()
                   if name not in self.said]
            self.said.update(name for name, _value in new)
            return [_told(name, value) for name, value in new], ended
        except (AttributeError, TypeError, ValueError):
            return [], False
