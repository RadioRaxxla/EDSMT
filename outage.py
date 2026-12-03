"""A service that is not answering: said once, and since when (1.202).

Inara was not answering for a day, and every send that failed put the same
line on the status bar - "accepted the request and sent nothing back ... try
again in a few minutes" - with nothing to say it had been so since 02:47.

Outage is told each failure and each good answer and hands back the line to
say, or "" to say nothing: the first failure in full, then a reminder now
and then with since when and for how long, and one line when it answers
again. Since when is kept in the settings it is given, so a restart in the
middle does not start the count again.

Pure: no window, no network, no clock of its own.
"""
import time as _time

# In the settings: {"Inara": seconds}.
KEY = "not_answering_since"
# While it stays down, said again this often.
REMIND_S = 1800.0


def span(seconds):
    """"<1m", "24m", "3h 10m", "1d 2h"."""
    try:
        seconds = max(0.0, float(seconds))
    except (TypeError, ValueError):
        return ""
    if seconds < 60:
        return "<1m"
    minutes = int(seconds // 60)
    if minutes < 60:
        return "%dm" % minutes
    hours, minutes = divmod(minutes, 60)
    if hours < 24:
        return "%dh %02dm" % (hours, minutes)
    return "%dd %dh" % divmod(hours, 24)


def clock(since, now):
    """When it began, as the commander's own clock reads: "02:47", with the
    day when that was not today ("25 Nov 02:47")."""
    then, today = _time.localtime(since), _time.localtime(now)
    if (then.tm_year, then.tm_yday) == (today.tm_year, today.tm_yday):
        return _time.strftime("%H:%M", then)
    return "%d %s" % (then.tm_mday, _time.strftime("%b %H:%M", then))


class Outage:
    """One service's failures, by name."""

    def __init__(self, name, settings=None):
        self.name = str(name)
        self.settings = settings if isinstance(settings, dict) else {}
        self._said = None      # when a line was last said, this run

    def _book(self):
        book = self.settings.get(KEY)
        if not isinstance(book, dict):
            book = self.settings[KEY] = {}
        return book

    @property
    def since(self):
        try:
            value = float(self._book().get(self.name) or 0)
        except (TypeError, ValueError):
            value = 0.0
        return value or None

    def failed(self, message, now):
        """A send that failed. The line to say, or ""."""
        since = self.since
        if since is None:
            self._book()[self.name] = float(now)
            self._said = now
            return "%s: %s" % (self.name, str(message or "").strip())
        if self._said is not None and now - self._said < REMIND_S:
            return ""
        self._said = now
        # Since when and for how long, and not whose fault (1.202): this
        # line blamed a service for five days for a fault that was EDSMT's.
        return ("%s has not answered since %s (%s)."
                % (self.name, clock(since, now), span(now - since)))

    def worked(self, now):
        """A good answer. One line when it had been down, else ""."""
        since = self.since
        if since is None:
            return ""
        self._book().pop(self.name, None)
        self._said = None
        return ("%s is answering again. It had not since %s (%s)."
                % (self.name, clock(since, now), span(now - since)))
