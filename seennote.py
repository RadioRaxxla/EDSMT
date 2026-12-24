"""Note a material you saw at a mining location, with no deposit saved (1.204).

A location keeps a list of what it offers. The game fills some of it in; the
rest you only learn by driving about with the scanner. This adds the
commodity the scanner reads now to that list, so the location says so in
My sites and the commodity filter finds it - without marking a deposit you
did not stop for.

No window code: a list and a name in, a list and a sentence out.
"""

import json
import os
import time

import survey as SV


def add(offered, name):
    """(the list with `name` on it, True when it was added). A name already
    there, in any spelling the game uses, is not added twice."""
    listed = [str(item) for item in offered or [] if str(item or "").strip()]
    tidy = SV.canonical(name)
    if not tidy:
        return listed, False
    held = {SV.fold(SV.canonical(item) or item) for item in listed}
    if SV.fold(tidy) in held:
        return listed, False
    return listed + [tidy], True


def line(name, signal, added):
    """What the app says afterwards."""
    tidy = SV.canonical(name) or str(name or "").strip()
    if added:
        return "%s noted as seen at signal %s. No deposit saved." % (tidy, signal)
    return "%s is already listed at signal %s." % (tidy, signal)


NO_READING = "The scanner is not reading a commodity just now."
NOT_LOGGED = "Log this signal first, then note what you see in it."


# -- shared with everybody (1.204) ------------------------------------------
#
# What you note goes to the community map with your CMDR name, as a find does:
# which location and which materials, no position. What is kept here is the
# whole of your list for each location, so a note taken back is taken back
# there too, and one made with no connection goes when there is one.

FILE_NAME = "seen_notes.json"
RETRY_S = 120.0
# A map too old to take notes answers "not found": asked again after this.
OLD_MAP_S = 3600.0


def _tidy(text):
    return " ".join(str(text or "").split())


def place(text):
    """A system or body name as it is compared: case and spare spacing aside.
    Never the spaces themselves: Ega 11 and Ega 1 1 are two bodies."""
    return _tidy(text).lower()


def place_key(system, planet, spot):
    return "|".join((place(system), place(planet), place(spot) or "1"))


class SeenBook:
    """The materials this commander has noted at each location."""

    def __init__(self, path=None):
        self.path = path
        self.places = {}

    def load(self):
        """Read the file. A missing or damaged one is an empty book."""
        self.places = {}
        try:
            with open(self.path or "", encoding="utf-8") as handle:
                data = json.load(handle)
            for key, entry in data["places"].items():
                self.places[key] = {
                    "system": str(entry["system"]), "planet": str(entry["planet"]),
                    "spot": str(entry["spot"]), "names": [str(n) for n in entry["names"]],
                    "sent": bool(entry.get("sent")), "again": 0.0}
        except (OSError, ValueError, TypeError, KeyError, AttributeError):
            return False
        return True

    def save(self):
        if not self.path:
            return False
        try:
            os.makedirs(os.path.dirname(self.path) or ".", exist_ok=True)
            spare = self.path + ".tmp"
            with open(spare, "w", encoding="utf-8") as handle:
                json.dump({"places": self.places}, handle, indent=1)
            os.replace(spare, self.path)
            return True
        except OSError:
            return False

    def mine(self, system, planet, spot):
        entry = self.places.get(place_key(system, planet, spot))
        return list(entry["names"]) if entry else []

    def change(self, system, planet, spot, added=(), gone=()):
        """Names on to and off your list for one location. True when it is
        different now, and so waits to be sent."""
        if not _tidy(system) or not _tidy(planet):
            return False
        names = self.mine(system, planet, spot)
        off = {SV.fold(SV.canonical(name) or name) for name in gone}
        after = [name for name in names if SV.fold(name) not in off]
        for name in added:
            after, _new = add(after, name)
        if after == names:
            return False
        self.places[place_key(system, planet, spot)] = {
            "system": _tidy(system), "planet": _tidy(planet), "spot": _tidy(spot) or "1",
            "names": after, "sent": False, "again": 0.0}
        return True

    def due(self, now=None):
        now = time.time() if now is None else now
        return [entry for entry in self.places.values()
                if not entry["sent"] and now >= entry["again"]]

    def sending(self, entry, now=None):
        entry["again"] = (time.time() if now is None else now) + RETRY_S

    def answered(self, message, now=None):
        """The map's answer to a list. True when there is something to save.
        An answer to an older list than the one held ticks nothing off."""
        try:
            data = json.loads(message)
            key, names = place_key(*data["place"]), data["names"]
        except (TypeError, ValueError, KeyError):
            return False
        entry = self.places.get(key)
        if entry is None or entry["names"] != names:
            return False
        if "error" in data and not data.get("refused"):
            if "HTTP 404" in str(data["error"]):
                entry["again"] = (time.time() if now is None else now) + OLD_MAP_S
            return False
        entry["sent"] = True
        if not names:
            del self.places[key]
        return True


def others(rows, book=None, me=""):
    """{(body, spot), both folded: [(material, how many commanders)]} from the
    map's answer for one system, leaving out what only you have noted."""
    out = {}
    for row in rows or []:
        try:
            body, spot = place(row["planet"]), place(row["spot"])
            name, count = str(row["commodity"]), int(row.get("commanders") or 1)
        except (KeyError, TypeError, ValueError):
            continue
        if count == 1 and me and place(row.get("cmdr")) == place(me):
            continue
        if count > 1 and book is not None:
            held = book.places.get(place_key(row.get("system"), row["planet"], spot))
            if held and held["sent"] and SV.fold(name) in {SV.fold(n) for n in held["names"]}:
                count -= 1
        out.setdefault((body, spot), []).append((name, count))
    return out


def others_line(found, most=6):
    """"Seen here by others: Gold (2), Silver." or "" for nothing."""
    if not found:
        return ""
    words = ["%s (%d)" % (name, count) if count > 1 else name for name, count in found[:most]]
    if len(found) > most:
        words.append("%d more" % (len(found) - most))
    return "Seen here by others: %s." % ", ".join(words)


def elsewhere_line(by_spot, logged=(), most=3):
    """One line for the locations on a body only other commanders have noted
    something at, or ""."""
    held = {place(number) for number in logged}
    spots = sorted((spot for spot in by_spot if spot not in held),
                   key=lambda spot: (not spot.isdigit(), int(spot) if spot.isdigit() else 0, spot))
    words = ["signal %s %s" % (spot, ", ".join(name for name, _n in by_spot[spot][:3]))
             for spot in spots[:most]]
    if len(spots) > most:
        words.append("%d more" % (len(spots) - most))
    return "Seen by others: %s." % "; ".join(words) if words else ""
