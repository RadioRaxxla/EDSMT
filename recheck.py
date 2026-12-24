"""Keeping the map right: asking, remembering, and listing what is due a
check (1.10042).

  * driving onto a deposit you have marked asks once "Still there? UPDATE or
    DEPOSIT DEPLETED"; leaving without answering is one line, and the deposit goes
    on a "visited, not updated" list that waits for the next start;
  * Find's "Due a check": deposits nobody has confirmed for a while, and
    worked-out ones that may be back, nearest first.

From 1.2 the same for other commanders' finds the app has fetched: asked
once when you drive onto one with none of yours under you, your answer going
to the community map, and listed in Due a check saying whose each is.

From 1.202 the question is for coming back to a site, not for working it:
Stay keeps the deposits dealt with on this visit, and none of them is asked
about again until you have left the body (never by distance).

Pure: it is handed the deposits, the clock and where you are. It opens no
window and asks nobody for anything.
"""
import datetime as _dt
import time as _time

import regrowth as RG
import survey as SV

ASK = "Still there? UPDATE or DEPOSIT DEPLETED"
# Not asked again for a deposit you answered this recently (driving back and
# forth across one).
RECENT_S = 600.0
# A week: the same time the community map counts a check on an old site by.
CONFIRM_DAYS = 7
KEY = "visited_not_updated"
# Another commander's find somebody reported this recently is not asked about.
THEIRS_FRESH_S = 86400.0
# A rig counts as on the deposit nearest it, if that one is within this (the
# same reach as standing on a deposit).
RIG_ON_M = 100.0
# With nothing to say you left the body, tonnes off a deposit this recently
# are this visit's: a relog or a new start of the app is not leaving (1.202).
WORKED_S = 6 * 3600.0


# The start-up list (1.202). An unanswered visit is kept this long; after
# that the deposit is a matter for Due a check, not a question at a start.
KEEP_DAYS = 14
# In the settings: the deposits the list has already shown at a start. They
# stay on the list; they are not brought up again.
SHOWN_KEY = "visited_shown"


def ask_words(update_key):
    """The status line when the question is asked: what answers it."""
    return ("Still there? Press UPDATE (%s) if it still has rock, or Deposit depleted if "
            "it is mined out. Mining from it or putting a rig on it answers by itself."
            % (update_key or "UPDATE"))


def list_note(update_key):
    """What the Visited, not updated list says at its top."""
    return ("You drove onto these deposits and left without answering \"Still there?\". "
            "Answer here, one click each: Still there if it still has rock, Deposit depleted "
            "if it is mined out, Skip to leave it as it is. Show opens it in My sites so you "
            "can tell which one it is. While you play, the answer is UPDATE (%s) or Deposit "
            "depleted while you are on the deposit; mining from it or putting a rig on it "
            "answers by itself. Close is fine too: these stay under Help > Visited, not "
            "updated and are not put up at a start again, and a deposit leaves this list "
            "after %d days." % (update_key or "UPDATE", KEEP_DAYS))


def left_line(commodity):
    """The one line when you drive off without answering."""
    return ("Left the %s deposit without UPDATE or DEPOSIT DEPLETED - it is on your "
            "list to check at the next start." % (commodity or "deposit"))


def _seconds(text):
    """A stored date or the map's ISO stamp (with +00:00) as seconds, or None."""
    text = str(text or "").strip()
    if not text:
        return None
    try:
        when = _dt.datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return RG.when_of(text)
    if when.tzinfo is None:
        when = when.replace(tzinfo=_dt.timezone.utc)
    return when.timestamp()


def theirs_line(row):
    """The words when you drive onto another commander's find."""
    return ("%s's %s deposit: still there? UPDATE or DEPOSIT DEPLETED - your answer goes on the "
            "community map for everyone." % ((row or {}).get("cmdr") or "Another commander",
                                             (row or {}).get("commodity") or "unnamed"))


def seen_lately(row, now):
    """True when anybody reported another commander's find within THEIRS_FRESH_S."""
    at = _seconds((row or {}).get("when"))
    return bool(at) and 0 <= now - at < THEIRS_FRESH_S


def shared_checkable(row, now=None):
    """Another commander's find, as the app files it from the map, in the
    shape due_rows() reads: when anybody last reported it as "recorded", and
    for a worked-out one when it was worked out as "depleted_at". A copy;
    None for anything that is not a shared find."""
    if not isinstance(row, dict) or not row.get("shared"):
        return None
    now = _time.time() if now is None else now
    out = dict(row)
    seen = _seconds(row.get("when"))
    out["recorded"] = RG.stamp(seen) if seen else ""
    for key in ("checked_at", "mined_at", "depleted_at"):
        out.pop(key, None)
    days = row.get("worked_out_days")
    if RG.depleted(row) and days not in (None, ""):
        try:
            out["depleted_at"] = RG.stamp(now - float(days) * RG.DAY)
        except (TypeError, ValueError):
            pass
    return out


def due_order(rows):
    """Due rows, from due_rows() or more than one call of it, nearest first."""
    return sorted(rows, key=lambda r: (r["place"], r["metres"] is None, r["metres"] or 0.0,
                                       -r["days"], str(r["deposit"].get("commodity") or "").lower()))


def stripped_target(own, on_map, other):
    """Which deposit one press of "this deposit is worked out" acts on (1.204).

    `own` is (deposit, metres) for one of yours under you, or None. `on_map`
    and `other` are asked only when needed, each giving the same pair or None:
    one of yours the map holds and your records do not, then another
    commander's find. Returns (kind, deposit): "own" to mark it worked out,
    "theirs" to tell the map, "done" when it is already worked out, and
    ("none", None) when nothing is under you.
    """
    found, kind = own, "own"
    if found is None:
        found = on_map()
    if found is None:
        found, kind = other(), "theirs"
    if found is None:
        return ("none", None)
    deposit = found[0]
    if SV.is_depleted(deposit.get("amount")):
        return ("done", deposit)
    return (kind, deposit)


def recently_checked(deposit, now):
    """True when you answered for this deposit within RECENT_S."""
    at = RG.when_of((deposit or {}).get("checked_at"))
    return bool(at) and 0 <= now - at < RECENT_S


def checked_changes(now=None):
    """What a check writes onto a deposit: when you last confirmed it."""
    import time
    return {"checked_at": RG.stamp(time.time() if now is None else now)}


def mined_this_visit(deposit, left_at, now):
    """True when tonnes last came off this deposit after the game last said
    you left a body (left_at, seconds; None when it has not said so), and
    within WORKED_S of now. Read from the time the deposit itself keeps, so
    a new start of the app does not forget it (1.202). Pure."""
    at = RG.when_of((deposit or {}).get("mined_at"))
    if not at or not 0 <= now - at < WORKED_S:
        return False
    return left_at is None or at > left_at


class Stay:
    """The deposits dealt with on this visit to a body (1.202).

    "Still there?" is for coming back. A deposit asked about, marked,
    updated, answered or mined from on this visit is kept here and not
    asked about again until you have left the body: another body, another
    system, or the game saying you have left the planet (a count of the
    journal's LeaveBody, supercruise and jump events). Distance never ends a
    visit: the ship may be parked kilometres from the rigs. Driving round the
    site, docking the Rhino and logging out where you stand are not leaving.
    Kept in memory only: a new start of the app is a new visit."""

    def __init__(self):
        self._held = {}
        self._worked = set()
        self._left_said = set()
        # Lines said once on this visit (1.202): key -> (system, body).
        self._said = {}
        self._exits = None

    def note(self, deposit):
        """A deposit dealt with now."""
        ident = str((deposit or {}).get("id") or "")
        if not ident:
            return
        self._held[ident] = (SV.fold(deposit.get("system")), SV.fold(deposit.get("body")))

    def has(self, deposit_id):
        return str(deposit_id or "") in self._held

    def ids(self):
        return list(self._held)

    def work(self, deposit):
        """Tonnes came off this deposit. True the first time on this visit
        (and the deposit is then dealt with), False after."""
        ident = str((deposit or {}).get("id") or "")
        if not ident:
            return False
        self.note(deposit)
        if ident in self._worked:
            return False
        self._worked.add(ident)
        return True

    def worked(self, deposit_id):
        return str(deposit_id or "") in self._worked

    def say_left(self, deposit_id):
        """True the first time on this visit that the deposit may be spoken
        of as left without an answer."""
        ident = str(deposit_id or "")
        if not ident or ident in self._left_said:
            return False
        self._left_said.add(ident)
        return True

    def said(self, key):
        """True when the line of that key has been said on this visit."""
        return str(key) in self._said

    def mark_said(self, key, system="", body=""):
        """Note that the line of that key has been said on this visit, here."""
        self._said[str(key)] = (SV.fold(system), SV.fold(body))

    def moved(self, system, body, exits=None):
        """Where you are now, and how many times the game has said you left
        a body (exits, a count that only goes up). Every deposit you have
        left is forgotten; how many were. A blank system or body says
        nothing."""
        system, body = SV.fold(system), SV.fold(body)
        gone = []
        for ident, (its_system, its_body) in self._held.items():
            if system and its_system and system != its_system:
                gone.append(ident)
            elif system and body and its_body and body != its_body:
                gone.append(ident)
        everything = False
        if exits is not None:
            everything = self._exits is not None and exits != self._exits
            self._exits = exits
        if everything:
            gone = list(self._held)
        for key, (its_system, its_body) in list(self._said.items()):
            if everything or (system and its_system and system != its_system) \
                    or (system and body and its_body and body != its_body):
                del self._said[key]
        for ident in gone:
            del self._held[ident]
            self._worked.discard(ident)
            self._left_said.discard(ident)
        if everything:
            self._worked.clear()
            self._left_said.clear()
        return len(gone)


def session_mined_here(run, system, body):
    """True when the Rhino session in progress (a row of the session book, or
    None) has tonnes mined and was dug up on this body. A paused session is
    still running. Pure."""
    if not isinstance(run, dict) or str(run.get("closed") or "").strip():
        return False
    if SV.fold(run.get("system")) != SV.fold(system) or SV.fold(run.get("body")) != SV.fold(body):
        return False
    return sum(SV.unpack_counts(run.get("mined")).values()) > 0


def said_this_visit(book, key, left_at, now):
    """True when the line of that key was said (book: key -> stamp, kept in
    the settings) after the game last said you left a body, and within
    WORKED_S of now: said earlier on this visit, before a new start of the
    app. Pure."""
    at = RG.when_of((book or {}).get(str(key)))
    if not at or not 0 <= now - at < WORKED_S:
        return False
    return left_at is None or at > left_at


def remember_said(book, key, now):
    """Write that the line was said now into the book, dropping what is too
    old to matter."""
    for old in [k for k, stamp in book.items()
                if not (RG.when_of(stamp) and 0 <= now - RG.when_of(stamp) < WORKED_S)]:
        del book[old]
    book[str(key)] = RG.stamp(now)


def rigged_ids(rigs, deposits, radius_m, within_m=None):
    """The ids of the deposits that have a rig on them now. A rig is on the
    deposit nearest it - of its own commodity when it names one - if that is
    within RIG_ON_M. With four deposits a few metres apart, each rig is on
    one of them. Pure; a rig or deposit with no position says nothing."""
    within = RIG_ON_M if within_m is None else within_m
    try:
        radius = float(radius_m)
    except (TypeError, ValueError):
        return set()
    if radius <= 0:
        return set()
    out = set()
    for rig in rigs or ():
        try:
            at = (float(rig["lat"]), float(rig["lon"]))
        except (KeyError, TypeError, ValueError):
            continue
        wanted = SV.fold(SV.canonical(rig.get("commodity")) or rig.get("commodity") or "")
        best = None
        for row in deposits or ():
            if wanted and SV.fold(row.get("commodity")) != wanted:
                continue
            try:
                metres = SV.surface_range_m(at[0], at[1], float(row["lat"]), float(row["lon"]), radius)
            except (KeyError, TypeError, ValueError):
                continue
            if metres <= within and (best is None or metres < best[0]):
                best = (metres, row)
        if best is not None and best[1].get("id"):
            out.add(str(best[1]["id"]))
    return out


class Visits:
    """The deposits driven onto and not answered, oldest first. Kept in the
    settings it is given (a dict), so they are there at the next start."""

    def __init__(self, settings):
        self.settings = settings if isinstance(settings, dict) else {}

    def _book(self):
        book = self.settings.get(KEY)
        if not isinstance(book, dict):
            book = self.settings[KEY] = {}
        return book

    def ids(self):
        book = self._book()
        return sorted(book, key=lambda key: (str(book[key]), key))

    def add(self, deposit_id, now):
        """Note a visit. A deposit already on the list keeps its first one."""
        if deposit_id:
            self._book().setdefault(str(deposit_id), RG.stamp(now))

    def clear(self, deposit_id):
        self._book().pop(str(deposit_id), None)
        self._forget_shown(str(deposit_id))

    def _shown(self):
        shown = self.settings.get(SHOWN_KEY)
        if not isinstance(shown, list):
            shown = self.settings[SHOWN_KEY] = []
        return shown

    def _forget_shown(self, key):
        shown = self.settings.get(SHOWN_KEY)
        if isinstance(shown, list) and key in shown:
            shown.remove(key)

    def pending(self, deposits, now=None):
        """The deposits still in the store that are on the list, oldest
        visit first. One that has gone from the store is dropped. Given the
        time, a visit older than KEEP_DAYS is dropped too (1.202)."""
        have = {str(row.get("id")): row for row in deposits or []}
        book = self._book()
        for key in [k for k in book if k not in have]:
            del book[key]
            self._forget_shown(key)
        if now is not None:
            for key in list(book):
                at = RG.when_of(book[key])
                if at is not None and float(now) - at > KEEP_DAYS * 86400.0:
                    del book[key]
                    self._forget_shown(key)
        shown = self.settings.get(SHOWN_KEY)
        if isinstance(shown, list):
            shown[:] = [key for key in shown if key in book]
        return [have[key] for key in self.ids()]

    def unseen(self, deposits, now=None):
        """Of pending(), the ones no start has shown yet (1.202)."""
        rows = self.pending(deposits, now)
        shown = set(self._shown())
        return [row for row in rows if str(row.get("id")) not in shown]

    def mark_shown(self, deposit_ids):
        """The list was shown and closed: these stay on it and are not put up
        at a start again (1.202)."""
        book, shown = self._book(), self._shown()
        for key in (str(i) for i in deposit_ids or ()):
            if key in book and key not in shown:
                shown.append(key)


def last_touch(deposit):
    """When anybody last confirmed a deposit, as seconds: your last check, the
    last tonne refined at it, or when it was marked."""
    best = 0.0
    for key in ("checked_at", "mined_at", "recorded"):
        at = RG.when_of((deposit or {}).get(key))
        if at and at > best:
            best = at
    return best or None


def due_rows(deposits, now, regrow_days=None, here=None, days=CONFIRM_DAYS):
    """The deposits due a check, nearest first, each as {"deposit", "kind",
    "words", "metres", "days"}. `kind` is "back" for a worked-out deposit that
    may be back, "due" for one nobody has confirmed for `days`. A worked-out
    deposit with nothing measured is not due until RG.HOLD_DAYS. `here` is
    where you are: {"system", "body", "lat", "lon", "radius_m"}. `regrow_days`
    is the measured days, or a function of the commodity that gives them."""
    out = []
    for deposit in deposits or []:
        if RG.depleted(deposit):
            measured = regrow_days(deposit.get("commodity")) if callable(regrow_days) \
                else regrow_days
            info = RG.standing(deposit, now, measured)
            if not info["due"]:
                continue
            kind, words, age = "back" if info["state"] == "back" else "due", info["text"], \
                info.get("age_days")
        else:
            touched = last_touch(deposit)
            if touched is None or now - touched < days * RG.DAY:
                continue
            age = int((now - touched) // RG.DAY)
            kind, words = "due", "not checked for %d day%s" % (age, "" if age == 1 else "s")
        out.append({"deposit": deposit, "kind": kind, "words": words,
                    "metres": _metres(deposit, here), "days": age or 0,
                    "place": _place(deposit, here)})
    return due_order(out)


def _place(deposit, here):
    """0 on the body you are on, 1 in the system, 2 elsewhere."""
    if not here:
        return 2
    if SV.fold(deposit.get("system")) != SV.fold(here.get("system")):
        return 2
    return 0 if SV.fold(deposit.get("body")) == SV.fold(here.get("body")) else 1


def _metres(deposit, here):
    if not here or _place(deposit, here) != 0:
        return None
    try:
        return SV.surface_range_m(float(here["lat"]), float(here["lon"]),
                                  float(deposit["lat"]), float(deposit["lon"]),
                                  float(here.get("radius_m") or 0) or 1e6)
    except (KeyError, TypeError, ValueError):
        return None


def away_metres(deposit, here):
    """How far a deposit is from where you are, in metres, or None when you
    are not on its body or either position is not known. `here` is
    {"system", "body", "lat", "lon", "radius_m"}."""
    return _metres(deposit, here)


def visit_lines(deposit, centre_words="", away=None, metres_text=str):
    """The three lines that say WHICH deposit a row of the visited list is.
    Two deposits of one commodity in one location have the same name, so a
    row carries what is recorded for the deposit and where it lies:

        Iridium - 4 rigs, Amount Medium, Density High
        Signal 21: 1.24 km NE 045 from the centre, 340 m from you
        Col 285 Sector KB-W c2-14 BC 2 at 14.0130, -79.8287

    `centre_words` is its place from the location's centre as the window
    writes it ("" or "-" when not known), `away` how far it is from you now
    in metres (None when not known), `metres_text` the window's own way of
    writing a distance. Nothing is said that is not known."""
    deposit = deposit or {}
    recorded = []
    try:
        rigs = int(float(deposit.get("rigs")))
    except (TypeError, ValueError):
        rigs = 0
    if rigs > 0:
        recorded.append("%d rig%s" % (rigs, "" if rigs == 1 else "s"))
    for label, key in (("Amount", "amount"), ("Density", "density")):
        value = str(deposit.get(key) or "").strip()
        if value:
            recorded.append("%s %s" % (label, value))
    title = str(deposit.get("commodity") or "").strip() or "Deposit"
    if recorded:
        title += " - " + ", ".join(recorded)
    where = []
    centre_words = str(centre_words or "").strip()
    if centre_words == "at the centre":
        where.append(centre_words)
    elif centre_words and centre_words != "-":
        where.append(centre_words + " from the centre")
    if away is not None:
        where.append("%s from you" % metres_text(away))
    signal = "Signal %s" % (str(deposit.get("location") or "").strip() or "-")
    if where:
        signal += ": " + ", ".join(where)
    place = str(deposit.get("body") or "").strip() or str(deposit.get("system") or "").strip()
    try:
        spot = "%.4f, %.4f" % (float(deposit["lat"]), float(deposit["lon"]))
    except (KeyError, TypeError, ValueError):
        spot = ""
    return [title, signal, (place + " at " + spot) if place and spot else (place or spot)]


# -- the how-to: the same words in the guide, in Help and in the welcome ----

HOWTO_TITLE = "Keeping the map right"
HOWTO_WORDS = (
    "The map is only as good as the last person to check it. Drive the SRV onto "
    "a deposit you have marked and EDSMT stamps it as seen today on your own "
    "record. Nothing is asked: no question over the game, none in the voice and "
    "no window. UPDATE puts the Amount, Density or rigs you can see now onto "
    "it. DEPOSIT DEPLETED marks it worked out and sends the tonnes it gave, so "
    "everyone can see what a deposit like it holds. A rig put down on a "
    "deposit, or a tonne mined from it, says it is still there."
    "\n\n"
    "Other commanders' finds too. On another commander's find with none of "
    "yours under you, UPDATE says it is still there and DEPOSIT DEPLETED that "
    "it is worked out; either goes on the community map for everyone. Nothing "
    "is asked there either."
    "\n\n"
    "If you would like to be asked, Settings has a switch: Ask 'Still there?' "
    "when I drive onto an old deposit. With it on, EDSMT asks once a visit, on "
    "the overlay and aloud with Windows voice picked: never for a deposit with "
    "a rig on it or one you have mined from, and not again until the game says "
    "you have left the body. A trip to the ship to unload, however far it is "
    "parked, is not leaving. A question left alone goes on a short list under "
    "Help > Visited, not updated. No window is put up at a start, and a deposit "
    "leaves the list by itself after 14 days."
    "\n\n"
    "A worked-out mark stays until you take it off, or until the first tonne "
    "is refined there. Once enough commanders have reported how long deposits "
    "take to come back, a worked-out deposit says when it is expected back, "
    "and after that it reads \"may be back - needs a check\". Find has a Due a "
    "check search: your deposits nobody has confirmed for a while, nearest "
    "first, and other commanders' finds on the bodies you have been to, each "
    "saying whose it is."
    "\n\n"
    "Checks count on the leaderboard: 2 points for an update, 3 for mined "
    "out, 5 for finding a worked-out deposit grown back. The Site checker "
    "ribbons count them too.")
