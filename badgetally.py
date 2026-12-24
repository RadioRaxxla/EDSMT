"""Lifetime counts from the journals, for the badges (1.204).

Old journals count. Only counts are kept, with the times you were in a wing:
no name and no place. A file is read again only when its size has changed,
so running again counts nothing twice. No toolkit, no network in here.
"""

import hashlib
import json
import os
import re

import bodybook as BB
import journal as JN
import ownfinds as OF

FILE = "badge-tally.json"
CHUNK = 1 << 20
COUNTS = ("jumps", "landings", "scans", "wing_joins", "wrecks", "ejects", "defects")
MAXES = ("rank", "pledged_s")      # the highest, not a sum
PLAIN = {"FSDJump": "jumps", "SRVDestroyed": "wrecks", "EjectCargo": "ejects",
         "PowerplayDefect": "defects"}
WANTED = re.compile(rb'"(?:Fileheader|Commander|LoadGame|Shutdown|FSDJump|Touchdown|Scan|'
                    rb'WingJoin|WingAdd|WingLeave|SRVDestroyed|EjectCargo|Powerplay|'
                    rb'PowerplayRank|PowerplayDefect)"')


def _who(name):
    """A commander as the store knows one: a short mark, never the name."""
    key = OF.name_key(name)
    return hashlib.sha256(key.encode("utf-8")).hexdigest()[:12] if key else ""


def _lines(path):
    """Whole lines only, split on b"\\n": a torn last line is held back."""
    with open(path, "rb") as handle:
        tail = b""
        while True:
            block = handle.read(CHUNK)
            if not block:
                return
            lines = (tail + block).split(b"\n")
            tail = lines.pop()
            yield from lines


def _event(raw):
    try:
        event = json.loads(raw.decode("utf-8", "replace"))
    except ValueError:
        return {}
    return event if isinstance(event, dict) else {}


def _whole(value):
    try:
        return int(value)
    except (TypeError, ValueError, OverflowError):
        return 0


def read_file(path):
    """What one journal adds: {"part", "last", "who": {mark: counts}}. The
    mark "" is what came before the file named its commander."""
    part, who, last_line, since = 1, "", b"", ""
    got, scanned, first = {}, set(), ""

    def bucket():
        return got.setdefault(who, dict({k: 0 for k in COUNTS + MAXES}, wing=[]))

    for raw in _lines(path):
        if raw.strip():
            last_line = raw
            first = first or raw
        if not WANTED.search(raw):
            continue
        event = _event(raw)
        name, when = event.get("event"), str(event.get("timestamp") or "")
        if name == "Fileheader":
            part = _whole(event.get("part")) or 1
            continue
        if name in ("LoadGame", "Shutdown", "WingLeave"):
            # Out of the wing. A leave with no join in this file began before it.
            if since or (name == "WingLeave" and part > 1):
                since = since or str(_event(first).get("timestamp") or when)
                bucket()["wing"].append([since, when])
                since = ""
        if name in JN.IDENTITY_EVENTS:
            who = _who(event.get("Commander") or event.get("Name")) or who
        elif name in PLAIN:
            bucket()[PLAIN[name]] += 1
        elif name == "Touchdown":
            if event.get("PlayerControlled") is not False:
                bucket()["landings"] += 1
        elif name == "Scan":
            # Planets and moons only, and one body once in a file.
            body = (event.get("SystemAddress"), event.get("BodyID", event.get("BodyName")))
            if event.get("PlanetClass") and body not in scanned:
                scanned.add(body)
                bucket()["scans"] += 1
        elif name in ("WingJoin", "WingAdd"):
            bucket()["wing_joins"] += name == "WingJoin"
            since = since or when
        elif name in ("Powerplay", "PowerplayRank"):
            counts = bucket()
            counts["rank"] = max(counts["rank"], _whole(event.get("Rank")))
            counts["pledged_s"] = max(counts["pledged_s"], _whole(event.get("TimePledged")))
    if since:
        bucket()["wing"].append([since, str(_event(last_line).get("timestamp") or since)])
    return {"part": part, "last": who, "who": got}


def _load(path):
    try:
        with open(path, "r", encoding="utf-8") as handle:
            files = json.load(handle)["files"]
        return dict(files)
    except (OSError, ValueError, KeyError, TypeError):
        return {}


def _save(path, files):
    temp = path + ".tmp"
    with open(temp, "w", encoding="utf-8") as handle:
        json.dump({"files": files}, handle)
    os.replace(temp, path)


def total(files, cmdr):
    """The kept files added up. Where more than one commander has played,
    only `cmdr`'s own."""
    out = dict({k: 0 for k in COUNTS + MAXES}, wing=[])
    rows, before = [], ""
    for name in sorted(files, key=lambda n: JN.journal_key(n, 0)):
        entry = files[name]
        # A later part never names the commander: it is the part before's.
        named = next((mark for mark in entry["who"] if mark), entry["last"])
        whose = before if entry["part"] > 1 else named
        for mark, counts in entry["who"].items():
            rows.append((mark or whose, counts))
        before = entry["last"] or whose
    several = len({mark for mark, _counts in rows if mark}) > 1
    for mark, counts in rows:
        if several and mark != _who(cmdr):
            continue
        for key in COUNTS:
            out[key] += counts[key]
        for key in MAXES:
            out[key] = max(out[key], counts[key])
        out["wing"].extend(counts["wing"])
    return out


def tally(folder, store, cmdr):
    """Read what is new or has grown in `folder`, keep it in `store`, and
    give the totals. Slow the first time: never on the window's thread."""
    files = _load(store)
    changed = False
    for path, name, size in BB.journal_files(folder) if folder else []:
        if (files.get(name) or {}).get("size") == size:
            continue
        try:
            files[name] = dict(read_file(path), size=size)
            changed = True
        except OSError:
            continue
    if changed:
        _save(store, files)
    return total(files, cmdr)
