"""Taking a deleted find off the community map, and keeping at it (1.202).

Deleting a find of your own takes every copy of that spot under your CMDR name
off the community map. When the map cannot be reached the request is kept in a
small file in the data folder and sent again later - after a restart too - so a
deleted find is never left on the map to be brought back.

A kept request may carry `reshare`: a find to put on the map again once the
copies are off it. That is how Tidy my finds leaves exactly one copy.

Plain logic and one small file: no window, no network.
"""
import datetime as dt
import json
import os
import re
import time

import ownfinds as OF
import survey as SV

FILE_NAME = "map-removals.json"
MOST = 300
# The map answered, and the answer will not change by asking again. The code
# is looked for anywhere in what was said: the app's own caller words a
# refusal with the host first ("... refused it (HTTP 403): ..."), and a check
# on the start of the text never matched, so a refused delete was asked again
# every two minutes for as long as the app ran (found 2 Dec 2026).
REFUSED_SAID = re.compile(r"\bHTTP (?:401|403|422)\b")


def is_refused(message):
    """True when the map said no and will say no again."""
    return bool(REFUSED_SAID.search(str(message or "")))
# The map takes a set number of a commander's own deletes a day and says so in
# these words; the hour's allowance (also HTTP 429) is a different answer.
CAP_MARK = "own deletes a day"
CAP_TIME = re.compile(r"after (\d{4})-(\d{2})-(\d{2}) (\d{2}):(\d{2}) UTC")


def is_capped(message):
    """True when the map said the day's allowance of own deletes is used."""
    text = str(message or "")
    return "HTTP 429" in text and CAP_MARK in text


def next_midnight(now):
    """The next UTC midnight after `now` (seconds since the epoch)."""
    day = dt.datetime.fromtimestamp(now, dt.timezone.utc).replace(
        hour=0, minute=0, second=0, microsecond=0)
    return (day + dt.timedelta(days=1)).timestamp()


def capped_until(message, now=None):
    """When the map may be asked again: the time it gave, else the next UTC
    midnight."""
    now = time.time() if now is None else now
    found = CAP_TIME.search(str(message or ""))
    if found:
        try:
            when = dt.datetime(*(int(part) for part in found.groups()),
                               tzinfo=dt.timezone.utc).timestamp()
        except ValueError:
            when = 0.0
        if when > now:
            return when
    return next_midnight(now)


def spot_key(entry):
    return (SV.fold((entry or {}).get("system")), SV.fold((entry or {}).get("body")),
            SV.fold(SV.canonical((entry or {}).get("commodity")) or (entry or {}).get("commodity")))


def entry_for(deposit, reshare=None):
    """The request for one deposit: where it was, for the map to match."""
    try:
        lat, lon = float(deposit["lat"]), float(deposit["lon"])
    except (KeyError, TypeError, ValueError):
        return None
    out = {"system": str(deposit.get("system") or ""), "body": str(deposit.get("body") or ""),
           "commodity": str(deposit.get("commodity") or ""),
           "lat": "%.6f" % lat, "lon": "%.6f" % lon}
    if not (out["system"] and out["body"] and out["commodity"]):
        return None
    if reshare:
        out["reshare"] = dict(reshare)
    return out


def edit_entry(was, now, reshare=None):
    """The request for the old copy of a find of yours that was edited: only
    when its commodity changed, or it moved beyond the map's one-spot
    distance. An edit of rigs, amount or density, or a nudge within the one
    spot, takes nothing off. The edited find (`reshare`) is the one to keep.
    None when nothing is to be taken off."""
    entry = entry_for(was)
    if entry is None or not now:
        return None
    probe = {"system": (now or {}).get("system"), "body": (now or {}).get("body"),
             "commodity": (now or {}).get("commodity"),
             "lat": (now or {}).get("lat"), "lon": (now or {}).get("lon")}
    if spot_key(entry) == spot_key(probe) and OF.one_spot(entry, probe):
        return None
    if reshare:
        entry["reshare"] = dict(reshare)
    entry["edit"] = True
    return entry


class Queue:
    """The removals still to be asked of the map, for one data folder."""

    def __init__(self, folder):
        self.path = os.path.join(folder, FILE_NAME) if folder else ""
        self.entries = self._load()
        self.inflight = None

    def _load(self):
        if not self.path:
            return []
        try:
            with open(self.path, encoding="utf-8") as handle:
                data = json.load(handle)
        except (OSError, ValueError):
            return []
        if not isinstance(data, list):
            return []
        return [e for e in data if isinstance(e, dict) and entry_for(e)][-MOST:]

    def _save(self):
        if not self.path:
            return
        try:
            if not self.entries:
                if os.path.exists(self.path):
                    os.remove(self.path)
                return
            temp = self.path + ".tmp"
            with open(temp, "w", encoding="utf-8") as handle:
                json.dump(self.entries, handle)
            os.replace(temp, self.path)
        except OSError:
            pass            # kept for this run; the next change tries again

    @property
    def count(self):
        return len(self.entries)

    def add(self, entry, now=None):
        """Keep a request. One already kept for this very spot is replaced by
        the newer (a reshare is not lost to a plain removal). True when new.
        `now` is the caller's clock, for whether the day's allowance still
        holds requests back."""
        if not entry:
            return False
        for held in self.entries:
            if spot_key(held) == spot_key(entry) and OF.one_spot(held, entry):
                if entry.get("reshare"):
                    # The find to put back goes last, so no later removal of a
                    # neighbouring copy can take it off again.
                    held["reshare"] = entry["reshare"]
                    self.entries = [e for e in self.entries if e is not held] + [held]
                    self._save()
                return False
        fresh = dict(entry)
        hold = self.held_until(time.time() if now is None else now)
        if hold:
            fresh["not_before"] = hold
        self.entries.append(fresh)
        del self.entries[:-MOST]
        self._save()
        return True

    def keep_for(self, rows):
        """Finds are being put on the map (marked, or brought in): any kept
        removal for the same spot would take the new find off with the old
        copies, so the new find becomes the one put back after it. Done for
        a removal already out on the wire as well. It is never dropped
        instead, because whether the old copies reached the map in an
        earlier run cannot be told from here. `rows` are share rows
        (system, planet, type, lat, lon). How many kept removals took one."""
        taken = 0
        for row in rows or []:
            probe = {"system": (row or {}).get("system"), "body": (row or {}).get("planet"),
                     "commodity": (row or {}).get("type"),
                     "lat": (row or {}).get("lat"), "lon": (row or {}).get("lon")}
            for held in self.entries:
                if spot_key(held) == spot_key(probe) and OF.one_spot(held, probe):
                    held["reshare"] = dict(row)
                    # Last, so no later removal of a neighbouring copy can
                    # take it off again.
                    self.entries = [e for e in self.entries if e is not held] + [held]
                    taken += 1
                    break
        if taken:
            self._save()
        return taken

    def held_until(self, now=None):
        """The time the map said to wait for (the day's allowance is used),
        or 0 when nothing is held."""
        now = time.time() if now is None else now
        latest = 0.0
        for entry in self.entries:
            try:
                latest = max(latest, float(entry.get("not_before") or 0))
            except (TypeError, ValueError):
                continue
        return latest if latest > now else 0

    def next_due(self, now=None):
        """The first request not already out on the wire and not held back,
        or None."""
        if self.inflight is not None:
            return None
        now = time.time() if now is None else now
        for entry in self.entries:
            try:
                if float(entry.get("not_before") or 0) > now:
                    continue
            except (TypeError, ValueError):
                pass
            return entry
        return None

    def start(self, entry):
        self.inflight = entry
        return entry

    def finish(self, ok, message, now=None):
        """The map answered (or did not) for the request that was out.
        Returns (entry, state): state is "done" (taken off, entry dropped),
        "refused" (the map will not, entry dropped), "capped" (the day's
        allowance is used: every kept request waits for the time the map
        gave) or "later" (kept)."""
        entry, self.inflight = self.inflight, None
        if entry is None:
            return None, "later"
        if ok:
            state = "done"
        elif is_capped(message):
            until = capped_until(message, now)
            for held in self.entries:
                held["not_before"] = until
            self._save()
            return entry, "capped"
        elif is_refused(message):
            state = "refused"
        else:
            state = "later"
        if state != "later":
            self.entries = [e for e in self.entries if e is not entry]
            self._save()
        return entry, state


def copies(message):
    """How many copies the map said it took off, from its JSON answer."""
    try:
        return max(0, int((json.loads(message) or {}).get("removed") or 0))
    except (TypeError, ValueError, AttributeError):
        return 0


def edited_line(count):
    """What is said when the map took the old copy of an edited find off."""
    if count <= 0:
        return "Corrected. Nothing of the old copy was left on the community map."
    return "Corrected, and the old copy is off the community map."


def done_line(count):
    """What is said when the map took it off."""
    if count <= 0:
        return "Deleted. Nothing of it was left on the community map."
    return "Deleted, and taken off the community map: %d cop%s" % (
        count, "y" if count == 1 else "ies")


OFFLINE_LINE = ("Deleted here. The map could not be reached; it will be taken off "
                "when it can.")
REFUSED_LINE = ("Deleted here. The community map would not take it off (%s); "
                "ask in the Radio Raxxla Discord.")
CAP_LINE = ("The map takes 20 of your own deletes a day. This one is kept and "
            "will be taken off tomorrow.")
NO_NAME_LINE = ("Deleted here. It will be taken off the community map once the "
                "game has said who is playing.")
