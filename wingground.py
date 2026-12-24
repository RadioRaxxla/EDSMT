"""The ground your wing has swept, kept on this PC (1.204).

The wing link carries what each wingmate's scanner has swept, and all of it
went when the link ended. This keeps it: one file for each body, beside your
own swept ground, so the wing's survey is there the next time you come back.

- Places only. Whose scanner it was is not kept, and nothing here is sent.
- One place for each patch of ground NEAR_M across. A wingmate driving over
  the same ground again adds nothing to it.
- The survey areas the wing had set there, as a centre and a border.

A file that cannot be read is left alone and not written over.

No UI in here.
"""
import json
import math
import os
import time

import coverage as CV
import survey as SV

VERSION = 1
SUFFIX = "-wing.json"
NEAR_M = 300.0          # one place kept for each patch this size
PLACES_MAX = 4000       # for one body, the newest kept
AREAS_MAX = 8           # survey areas on one body, the newest kept
SAME_AREA_M = 500.0     # two centres this close are one area, moved
SAVE_EVERY_S = 20.0
THIN_AT_ONCE = 250      # places looked at in one go, so no tick waits on it
SCAN_LEAST_M, SCAN_MOST_M = 100.0, 10000.0


def _scan(value):
    number = CV._positive(value) or CV.SCAN_RADIUS_M
    return round(max(SCAN_LEAST_M, min(SCAN_MOST_M, number)), 1)


def _place(item):
    """(lat, lon, scan) from a file's row, or None."""
    try:
        fix = CV._fix(item[0], item[1])
        return (fix[0], fix[1], _scan(item[2])) if fix else None
    except (IndexError, KeyError, TypeError):
        return None


def _area(item):
    """{"lat", "lon", "m"} - m None with no border - or None."""
    if not isinstance(item, dict):
        return None
    fix = CV._fix(item.get("lat"), item.get("lon"))
    return {"lat": fix[0], "lon": fix[1], "m": CV._positive(item.get("m"))} if fix else None


class BodyGround:
    """What the wing has swept on one body."""

    def __init__(self, radius_m):
        self.radius_m = float(radius_m)
        self.places = []        # (lat, lon, scan), oldest first
        self.areas = []         # {"lat", "lon", "m"}, oldest first
        self.changed = False
        self.version = 0        # goes up with every change
        self._patches = {}      # patch of ground -> the widest scan kept there
        self._thin = {}         # see shown()

    def _patch(self, lat, lon):
        step = math.degrees(NEAR_M / self.radius_m)
        row = math.floor(lat / step)
        width = max(0.01, math.cos(math.radians(row * step)))
        return row, math.floor(lon * width / step)

    def add(self, lat, lon, scan):
        """Keep one place. False when that ground is kept already."""
        patch = self._patch(lat, lon)
        if self._patches.get(patch, 0.0) >= scan:
            return False
        self._patches[patch] = scan
        self.places.append((lat, lon, scan))
        self.version += 1
        if len(self.places) > PLACES_MAX:
            # A tenth at a time, so it is not done again at every place.
            self.places = self.places[PLACES_MAX // 10:]
            self._patches, self._thin = {}, {}
            for a, b, reach in self.places:
                key = self._patch(a, b)
                self._patches[key] = max(reach, self._patches.get(key, 0.0))
        return True

    def add_area(self, area):
        """Keep a survey area: a new one, or one near its centre put right."""
        if area in self.areas:
            return False
        self.areas = [old for old in self.areas if SV.surface_range_m(
            old["lat"], old["lon"], area["lat"], area["lon"], self.radius_m) > SAME_AREA_M]
        self.areas = (self.areas + [dict(area)])[-AREAS_MAX:]
        self.version += 1
        return True

    def shown(self, scan=None):
        """The (lat, lon) places that show it all as discs `scan` wide, far
        fewer than are kept. With no scan given, {scan: places}, each place
        under the reach of the scanner that swept it. A body with a great
        many fills in over the first few calls."""
        own = {p[2] for p in self.places}
        if scan is None:
            return {reach: self._shown(reach, reach) for reach in sorted(own)}
        scan = _scan(scan)
        return self._shown(scan if own == {scan} else None, scan)

    def _shown(self, own, scan):
        paint, done, picked = self._thin.get((own, scan)) or (CV.PaintList(scan), 0, [])
        origin = self.places[0] if self.places else None
        upto = min(len(self.places), done + THIN_AT_ONCE)
        for place in self.places[done:upto]:
            if own is None or place[2] == own:
                paint.add(*CV._local_of(origin, place, self.radius_m))
                picked.append(place[:2])
        self._thin[(own, scan)] = (paint, upto, picked)
        return [picked[i] for i in paint.kept]


class WingGround:
    """Every body's kept ground, one file each, beside the swept ground of
    `book` (a coverage.CoverageBook)."""

    def __init__(self, book):
        self.book = book
        self._bodies = {}
        self._saved = 0.0

    def path_for(self, system, body):
        return os.path.splitext(self.book.path_for(system, body))[0] + SUFFIX

    def ground(self, system, body, radius_m):
        """The BodyGround for a body, read the first time it is asked for.
        None with no body or size, or when its file cannot be read."""
        if not (system and body and radius_m):
            return None
        key = (str(system), str(body))
        if key not in self._bodies:
            self._bodies[key] = self._load(key, radius_m)
        return self._bodies[key]

    def _load(self, key, radius_m):
        found = BodyGround(radius_m)
        try:
            with open(self.path_for(*key), "rb") as handle:
                data = json.loads(handle.read().decode("utf-8-sig"))
            if int(data["version"]) > VERSION:
                return None
            for place in map(_place, data["places"]):
                if place:
                    found.add(*place)
            for area in map(_area, data.get("areas") or []):
                if area:
                    found.add_area(area)
        except FileNotFoundError:
            pass
        except (OSError, ValueError, KeyError, TypeError, RecursionError):
            return None
        return found

    def hear(self, system, body, radius_m, sweep, scan_m, area=None):
        """One wingmate's beat about this body. True when it added anything."""
        found = self.ground(system, body, radius_m)
        if found is None:
            return False
        scan, before = _scan(scan_m), found.version
        for item in sweep or []:
            try:
                fix = CV._fix(item[0], item[1])
            except (IndexError, KeyError, TypeError):
                continue
            if fix:
                found.add(round(fix[0], 5), round(fix[1], 5), scan)
        area = _area(area)
        if area:
            found.add_area(area)
        if found.version != before:
            found.changed = True
        return found.version != before

    def save(self, now=None, force=False):
        """Write what has changed, at most every SAVE_EVERY_S unless forced.
        Never raises. True when everything changed was written."""
        now = time.time() if now is None else now
        due = [(key, g) for key, g in self._bodies.items() if g is not None and g.changed]
        if not due or (not force and 0 <= now - self._saved < SAVE_EVERY_S):
            return False
        self._saved, done = now, True
        for key, found in due:
            wrote = CV._write_json(self.path_for(*key), {
                "version": VERSION, "system": key[0], "body": key[1], "saved": SV.utc_now(),
                "places": [list(place) for place in found.places], "areas": found.areas})
            found.changed = not wrote
            done = done and wrote
        return done
