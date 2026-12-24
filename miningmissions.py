"""Mining missions: the tonnes still to mine (1.204).

The journal says what a mission asks for when it is taken, what has been
handed in at each delivery, and at every login which missions are still
running. This keeps those three together, a mission at a time, and answers
what is left to dig: what was asked for, less what is delivered, less what
is aboard now.

A mission lasts days and a journal an evening, so the book is kept in
mining_missions.json and the recent older journals are read once. No window
code; nothing here is sent anywhere.
"""
import json
import os
import re
import threading
import time

import catchup as CU
import survey as SV

FILE = "mining_missions.json"
EVENTS = {"MissionAccepted", "MissionCompleted", "MissionFailed", "MissionAbandoned",
          "MissionRedirected", "CargoDepot", "Missions"}
ENDED = {"MissionCompleted", "MissionFailed", "MissionAbandoned"}
MINING = re.compile(r"^\$?mission_mining", re.I)
# Older journals than this hold no mission that can still be running.
LOOK_BACK_DAYS = 45
KEEP_DAYS = 60
_WANTED = (b'"Mission', b'"CargoDepot"', b'"Commander"', b'"LoadGame"')


def _whole(value):
    try:
        return max(0, int(float(value)))
    except (TypeError, ValueError, OverflowError):
        return 0


def _text(value):
    return str(value or "").strip()


def _blank():
    return {"cmdr": "", "commodity": "", "count": 0, "delivered": 0, "at": "",
            "taken": "", "expires": "", "system": "", "station": "", "wing": False,
            "ended": "", "mining": False}


class Book:
    """Every mining mission seen, by its number. Reading the same journal
    twice changes nothing."""

    def __init__(self, folder=None):
        self.path = os.path.join(folder, FILE) if folder else ""
        self.missions, self.rosters, self.files = {}, {}, {}
        self.version, self.dirty = 0, False
        self._lock = threading.RLock()
        self._load()

    def _load(self):
        try:
            with open(self.path, "r", encoding="utf-8") as handle:
                data = json.load(handle)
        except (OSError, ValueError):
            return
        if not isinstance(data, dict):
            return
        for number, row in (data.get("missions") or {}).items():
            if isinstance(row, dict):
                self.missions[str(number)] = dict(_blank(), **{
                    k: v for k, v in row.items() if k in _blank()})
        for cmdr, roster in (data.get("rosters") or {}).items():
            if isinstance(roster, dict) and isinstance(roster.get("ids"), list):
                self.rosters[str(cmdr)] = {"at": _text(roster.get("at")),
                                           "ids": [str(n) for n in roster["ids"]]}
        if isinstance(data.get("files"), dict):
            self.files = dict(data["files"])

    def save(self, now=None):
        if not self.path:
            return False
        limit = (time.time() if now is None else now) - KEEP_DAYS * 86400
        with self._lock:
            for number, row in list(self.missions.items()):
                newest = max(SV._epoch(row[k]) or 0 for k in ("taken", "at", "ended", "expires"))
                if newest < limit:
                    del self.missions[number]
            data = json.dumps({"missions": self.missions, "rosters": self.rosters,
                               "files": self.files})
            self.dirty = False
        temp = "%s.%d.tmp" % (self.path, threading.get_ident())
        try:
            os.makedirs(os.path.dirname(self.path) or ".", exist_ok=True)
            with open(temp, "w", encoding="utf-8") as handle:
                handle.write(data)
            os.replace(temp, self.path)
            return True
        except OSError:
            return False

    def _changed(self):
        self.version += 1
        self.dirty = True

    def see(self, event, cmdr=""):
        """One journal event. True when it changed what is known."""
        name, when = event.get("event"), _text(event.get("timestamp"))
        with self._lock:
            if name == "Missions":
                return self._roster(event, _text(cmdr), when)
            number = _text(event.get("MissionID"))
            if not number:
                return False
            if name == "MissionAccepted":
                if not MINING.search(_text(event.get("Name"))):
                    return False
                row = {"mining": True, "cmdr": _text(cmdr), "taken": when,
                       "commodity": SV.english_name(event.get("Commodity"),
                                                    event.get("Commodity_Localised")),
                       "count": _whole(event.get("Count")),
                       "expires": _text(event.get("Expiry")),
                       "system": _text(event.get("DestinationSystem")),
                       "station": _text(event.get("DestinationStation")),
                       "wing": bool(event.get("Wing"))}
                return self._merge(number, row)
            # One whose taking has not been read yet is kept too: the journal
            # it was taken in may be read later, or not be here at all.
            if name in ENDED:
                return self._merge(number, {"ended": when or "yes"})
            if name == "MissionRedirected":
                return self._merge(number, {"system": _text(event.get("NewDestinationSystem")),
                                            "station": _text(event.get("NewDestinationStation"))})
            if name == "CargoDepot":
                return self._merge(number, {"delivered": _whole(event.get("ItemsDelivered")),
                                            "count": _whole(event.get("TotalItemsToDeliver")),
                                            "commodity": SV.english_name(event.get("CargoType"),
                                                                         event.get("CargoType_Localised")),
                                            "cmdr": _text(cmdr), "at": when})
        return False

    def _roster(self, event, cmdr, when):
        """The missions still running, as the game lists them at login."""
        if self.rosters.get(cmdr, {}).get("at", "") >= when:
            return False
        ids = [str(row.get("MissionID")) for part in ("Active", "Complete")
               for row in event.get(part) or []
               if isinstance(row, dict) and MINING.search(_text(row.get("Name")))]
        self.rosters[cmdr] = {"at": when, "ids": ids}
        self._changed()
        return True

    def _merge(self, number, news):
        row = self.missions.get(number) or _blank()
        was = dict(row)
        # The newest delivery counts, in whatever order journals are read.
        if "delivered" in news and news["at"] < row["at"]:
            news = {k: v for k, v in news.items() if k not in ("delivered", "at")}
        for key, value in news.items():
            if value or key == "delivered":
                row[key] = value
        if row == was and number in self.missions:
            return False
        self.missions[number] = row
        self._changed()
        return True

    def take(self, other):
        """What another book (the live reader's) knows, into this one."""
        with other._lock:
            missions = {k: dict(v) for k, v in other.missions.items()}
            rosters = {k: dict(v) for k, v in other.rosters.items()}
        before = self.version
        with self._lock:
            for number, row in missions.items():
                self._merge(number, row)
            for cmdr, roster in rosters.items():
                if self.rosters.get(cmdr, {}).get("at", "") < roster["at"]:
                    self.rosters[cmdr] = roster
                    self._changed()
        return self.version != before

    # -- the older journals -------------------------------------------------

    def learn_file(self, path):
        cmdr = ""
        for raw in CU.lines_of(path):
            if not any(word in raw for word in _WANTED):
                continue
            try:
                event = json.loads(raw.decode("utf-8", "replace"))
            except ValueError:
                continue
            if not isinstance(event, dict):
                continue
            name = event.get("event")
            if name == "Commander":
                cmdr = _text(event.get("Name")) or cmdr
            elif name == "LoadGame":
                cmdr = _text(event.get("Commander")) or cmdr
            elif name in EVENTS:
                self.see(event, cmdr)

    def learn_folder(self, folder, stop=None, now=None):
        """The recent journals not read for missions yet, oldest first."""
        limit = (time.time() if now is None else now) - LOOK_BACK_DAYS * 86400
        found = []
        try:
            for name in os.listdir(folder):
                if CU.JOURNAL_NAME.match(name):
                    stat = os.stat(os.path.join(folder, name))
                    if stat.st_mtime >= limit:
                        found.append((stat.st_mtime, name, stat.st_size))
        except OSError:
            return
        for _when, name, size in sorted(found):
            if stop is not None and stop.is_set():
                break
            if self.files.get(name) == size:
                continue
            try:
                self.learn_file(os.path.join(folder, name))
            except OSError:
                continue
            with self._lock:
                self.files[name] = size
        with self._lock:
            kept = {name for _when, name, _size in found}
            self.files = {n: s for n, s in self.files.items() if n in kept}
        self.save(now)

    # -- what is left ---------------------------------------------------------

    def running(self, cmdr, now=None):
        """(the missions still running, how many more the game lists whose
        details are not in any journal here)."""
        now = time.time() if now is None else now
        cmdr = _text(cmdr)
        with self._lock:
            roster = self.rosters.get(cmdr)
            rows = {k: dict(v) for k, v in self.missions.items()}
        out = []
        for number, row in rows.items():
            if row["ended"] or (row["cmdr"] and cmdr and row["cmdr"] != cmdr):
                continue
            if (SV._epoch(row["expires"]) or now + 1) <= now:
                continue
            if roster and max(row["taken"], row["at"]) <= roster["at"] and number not in roster["ids"]:
                continue
            listed = roster is not None and number in roster["ids"]
            if row["commodity"] and row["count"] and (row["mining"] or listed):
                out.append(row)
        unknown = [n for n in (roster or {}).get("ids", ())
                   if not (rows.get(n) or {}).get("count") and not (rows.get(n) or {}).get("ended")]
        return sorted(out, key=lambda r: (r["expires"] or "9", r["taken"])), len(unknown)


def lines(rows, aboard):
    """A line a material: {"commodity", "missions", "asked", "delivered",
    "aboard", "left", "expires", "where"}. `aboard` is {commodity: tonnes}.
    Missions for one material share what is aboard; the one running out
    first says when and where."""
    held = {}
    for name, count in dict(aboard or {}).items():
        key = SV.fold(SV.canonical(name))
        held[key] = held.get(key, 0) + _whole(count)
    found = {}
    for row in rows:
        key = SV.fold(row["commodity"])
        line = found.setdefault(key, {
            "commodity": row["commodity"], "missions": 0, "asked": 0, "delivered": 0,
            "due": 0, "aboard": held.get(key, 0), "expires": row["expires"], "where": []})
        line["missions"] += 1
        line["asked"] += row["count"]
        line["delivered"] += min(row["delivered"], row["count"])
        line["due"] += max(0, row["count"] - row["delivered"])
        where = ", ".join(part for part in (row["station"], row["system"]) if part)
        if where and where not in line["where"]:
            line["where"].append(where)
    for line in found.values():
        line["left"] = max(0, line["due"] - line["aboard"])
    return sorted(found.values(), key=lambda r: (-r["left"], r["expires"] or "9"))


def left_words(line):
    if not line["due"]:
        return "all delivered"
    if not line["left"]:
        return "none - hand in %d t" % line["due"]
    return "%d t" % line["left"]


def time_left(expires, now=None):
    """"2d 4h", "3h 20m", "12m", or "-" when it is not known."""
    ends = SV._epoch(expires)
    if not ends:
        return "-"
    minutes = max(0, int((ends - (time.time() if now is None else now)) // 60))
    if minutes >= 1440:
        return "%dd %dh" % (minutes // 1440, minutes % 1440 // 60)
    if minutes >= 60:
        return "%dh %dm" % (minutes // 60, minutes % 60)
    return "%dm" % minutes


def unknown_words(count):
    """Missions the game lists that no journal here has the details of."""
    if not count:
        return ""
    return ("%d more mining mission%s running, taken before the journals on this PC begin."
            % (count, " is" if count == 1 else "s are"))
