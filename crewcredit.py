"""Crew credit (1.204): a streamer's week on stream, as counts.

A commander who streams and switches it on is credited on the weekly page
with how many mining sessions they streamed that week and how many people
joined the crew while they did - new followers, subscriptions and raids.
Counts only: never a viewer's name, never what anybody typed, never where
the commander was. Off unless switched on, and only counted while a
mining session is running and the stream is live.

This module is the plain part: keeping the week's counts and putting the
figures together. Sending them is the community client's. Nothing here
needs a window.
"""
import datetime
import json
import os
import re

TAG = "crew"
FILE = "crew_credit.json"
SETTING = "twitch_crew_credit"
# What is counted, and the kind of event each count comes from.
COUNTS = ("followers", "subs", "raids")
KINDS = {"follow": "followers", "sub": "subs", "gift": "subs", "resub": "subs", "raid": "raids"}
SEND_EVERY_S = 600.0      # figures go up at most this often
KEEP_WEEKS = 4            # older weeks are dropped from the file
# Said once when the community map has nowhere to take the figures yet.
MISSING = "Crew credit is not available on the community map yet. Nothing was sent, and EDSMT will not try again until it is restarted."
_LOGIN = re.compile(r"^[a-z0-9_]{1,25}$")


def week_of(now):
    """The week a moment falls in, Monday to Sunday by UTC: "2026-W52"."""
    day = datetime.datetime.fromtimestamp(float(now), datetime.timezone.utc)
    year, week, _weekday = day.isocalendar()
    return "%04d-W%02d" % (year, week)


def clean_login(login):
    """A channel's login as Twitch writes one, or "" for anything else."""
    login = str(login or "").strip().lower()
    return login if _LOGIN.match(login) else ""


def _whole(value):
    try:
        return max(0, int(value or 0))
    except (TypeError, ValueError, OverflowError):
        return 0


def _blank():
    row = {name: 0 for name in COUNTS}
    row["sessions"] = 0
    return row


class CrewLedger:
    """The counts for each week, kept in a small file of numbers."""

    def __init__(self, folder=None):
        self.path = os.path.join(folder, FILE) if folder else None
        self.weeks = {}
        self._session = None     # the session already counted
        self.sent = 0.0
        self.dirty = False       # something to write to the file
        self.unsent = False      # something counted since the figures last went up
        self.load()

    def load(self):
        self.weeks = {}
        if not self.path:
            return
        try:
            with open(self.path, encoding="utf-8") as handle:
                data = json.load(handle)
        except (OSError, ValueError):
            return
        weeks = data.get("weeks") if isinstance(data, dict) else None
        if not isinstance(weeks, dict):
            return
        for week, row in weeks.items():
            if isinstance(row, dict) and re.match(r"^\d{4}-W\d{2}$", str(week)):
                clean = _blank()
                for name in clean:
                    clean[name] = _whole(row.get(name))
                self.weeks[str(week)] = clean
        self._session = str(data.get("session") or "") or None

    def save(self):
        if not self.path or not self.dirty:
            return False
        keep = sorted(self.weeks)[-KEEP_WEEKS:]
        self.weeks = {week: self.weeks[week] for week in keep}
        try:
            temp = self.path + ".tmp"
            with open(temp, "w", encoding="utf-8") as handle:
                json.dump({"weeks": self.weeks, "session": self._session}, handle)
            os.replace(temp, self.path)
        except OSError:
            return False
        self.dirty = False
        return True

    def _row(self, now):
        return self.weeks.setdefault(week_of(now), _blank())

    def note_session(self, session_id, now):
        """A mining session seen while live: counted once, however often
        it is told."""
        session_id = str(session_id or "")
        if not session_id or session_id == self._session:
            return False
        self._session = session_id
        self._row(now)["sessions"] += 1
        self.dirty = self.unsent = True
        return True

    def note(self, kind, now, amount=1):
        """One event of a kind that counts. A gift of several subscriptions
        counts each. Anything else is ignored. Nothing but the number is
        kept."""
        name = KINDS.get(str(kind or ""))
        if not name:
            return False
        self._row(now)[name] += max(1, _whole(amount)) if kind == "gift" else 1
        self.dirty = self.unsent = True
        return True

    def week(self, now):
        return dict(self.weeks.get(week_of(now)) or _blank())

    def forget(self):
        """Switched off: the counts go, and the file with them."""
        self.weeks, self._session, self.dirty, self.unsent = {}, None, False, False
        if self.path:
            try:
                os.remove(self.path)
            except OSError:
                pass


def counting(settings, live, mining):
    """Whether an event counts now: switched on, live, and mining."""
    return bool(isinstance(settings, dict) and settings.get(SETTING) and live and mining)


def due(ledger, now, every=SEND_EVERY_S):
    """Whether there is something new to send and it is time."""
    return bool(ledger.unsent or ledger.sent == 0.0) and now - (ledger.sent or 0.0) >= every \
        and any(ledger.week(now).values())


def build(login, ledger, now):
    """The figures to send for this week, or None when there is no channel
    to credit. Counts and the channel's login only."""
    login = clean_login(login)
    if not login:
        return None
    row = ledger.week(now)
    return {"week": week_of(now), "login": login, "sessions": row["sessions"],
            "crew": {name: row[name] for name in COUNTS}}


class Crew:
    """The switch, the counts and the sending, joined: told every few
    seconds how things stand, and of each event as it comes. `send(cmdr,
    figures)` puts the figures on their way, or None to take them down."""

    def __init__(self, folder=None, send=None):
        self.ledger = CrewLedger(folder)
        self.send = send
        self.on = None            # the switch as last seen
        self.counting = False     # switched on, live and mining
        self.missing = False      # the map has nowhere for them yet
        self._told = False
        self._clear_owed = False

    def step(self, settings, cmdr, login, live, mining, session_id, now):
        """How things stand now. "cleared" when the switch has gone off and
        the counts with it, "sent" when figures went up, else ""."""
        on = bool(isinstance(settings, dict) and settings.get(SETTING))
        was, self.on = self.on, on
        cmdr = str(cmdr or "").strip()
        if not on:
            self.counting = False
            done = ""
            if was or self.ledger.weeks:
                self.ledger.forget()
                self._clear_owed = True
                done = "cleared"
            if self._clear_owed and cmdr and self.send is not None:
                self._clear_owed = False
                if not self.missing:
                    self.send(cmdr, None)
            return done
        self._clear_owed = False
        self.counting = counting(settings, live, mining)
        if self.counting:
            self.ledger.note_session(session_id, now)
        self.ledger.save()
        if self.missing or not cmdr or self.send is None or not due(self.ledger, now):
            return ""
        figures = build(login, self.ledger, now)
        if figures is None or not self.send(cmdr, figures):
            return ""
        self.ledger.sent, self.ledger.unsent = now, False
        return "sent"

    def event(self, kind, amount, now):
        """One event from the channel. Counted only while switched on, live
        and mining; only its kind and number are looked at."""
        return bool(self.counting and self.ledger.note(kind, now, amount))

    def answer(self, ok, message):
        """What came back from sending. A line to show, once, when the map
        has no place for crew credit yet - after which nothing more is
        sent; otherwise ""."""
        if ok or "HTTP 404" not in str(message or ""):
            return ""
        self.missing = True
        if self._told:
            return ""
        self._told = True
        return MISSING


def line(figures):
    """The weekly page's line for one commander, as the app previews it."""
    if not isinstance(figures, dict) or not clean_login(figures.get("login")):
        return ""
    crew = figures.get("crew") if isinstance(figures.get("crew"), dict) else {}
    total = sum(_whole(crew.get(name)) for name in COUNTS)
    sessions = _whole(figures.get("sessions"))
    return "on stream: twitch.tv/%s - %d session%s, %d new crew" % (
        clean_login(figures.get("login")), sessions, "" if sessions == 1 else "s", total)
