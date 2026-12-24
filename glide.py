"""Coming down to a marked place in the ship (1.204).

The angle down that would reach it, the angle being flown, whether that
comes down short of it or past it, and the time to it. Worked from where
the game says you are; the ship's pitch is not something the game gives.

Plain logic: no window.
"""
import math

import survey as SV

LOOK_S = 6.0        # readings older than this are not how you fly now
LEAST_S = 1.5       # too close together to tell an angle from
ON_DEG = 2.0        # this near the angle needed is on course
LEVEL_DEG = 0.5
TOWARDS = 0.7       # share of your speed that must be closing on the place


def need_deg(ground_m, height_m, radius_m):
    """The steady angle down, from the horizon under you, that reaches a
    place `ground_m` away across the surface from `height_m` up."""
    if not radius_m or ground_m is None or height_m is None or height_m <= 0:
        return None
    return math.degrees(math.atan2(math.log1p(float(height_m) / radius_m),
                                   float(ground_m) / radius_m))


class Track:
    """The last few readings of one flight."""

    def __init__(self):
        self.key = None
        self.samples = []       # (time, lat, lon, height)

    def feed(self, key, now, lat, lon, height, radius_m):
        if key != self.key:
            self.key, self.samples = key, []
        if not radius_m or height is None or lat is None or lon is None:
            self.samples = []
            return
        here = (float(lat), float(lon), float(height))
        if self.samples:
            if now - self.samples[-1][0] > LOOK_S:
                self.samples = []
            elif self.samples[-1][1:] == here:
                return              # the same reading again
        self.samples.append((float(now),) + here)
        while now - self.samples[0][0] > LOOK_S:
            self.samples.pop(0)

    def motion(self, now):
        """(older reading, newest), or None when nothing can be told."""
        if len(self.samples) < 2 or now - self.samples[-1][0] > LOOK_S:
            return None
        first, last = self.samples[0], self.samples[-1]
        return (first, last) if last[0] - first[0] >= LEAST_S else None


def solve(track, now, lat, lon, radius_m):
    """{"range_m", "need_deg", "flown_deg", "verdict", "eta_s"} for the
    place at (lat, lon), or None without a radius or a height. `verdict` is
    "short", "past", "on", "level", "climbing" or None."""
    if not radius_m or not track.samples:
        return None
    _t, my_lat, my_lon, height = track.samples[-1]
    away = SV.surface_range_m(my_lat, my_lon, lat, lon, radius_m)
    need = need_deg(away, height, radius_m)
    if need is None:
        return None
    out = {"range_m": away, "need_deg": need, "flown_deg": None, "verdict": None,
           "eta_s": None}
    moved = track.motion(now)
    if not moved:
        return out
    (t0, lat0, lon0, h0), (t1, lat1, lon1, h1) = moved
    over = SV.surface_range_m(lat0, lon0, lat1, lon1, radius_m)
    down = math.log((radius_m + h0) / (radius_m + h1))
    if not over and not down:
        return out
    flown = math.degrees(math.atan2(down, over / radius_m))
    out["flown_deg"] = flown
    closing = SV.surface_range_m(lat0, lon0, lat, lon, radius_m) - away
    if closing <= 0 or closing < TOWARDS * over:
        return out              # not heading for it
    speed = closing / (t1 - t0)
    if speed >= 1.0:
        out["eta_s"] = away / speed
    if flown < -LEVEL_DEG:
        out["verdict"] = "climbing"
    elif flown <= LEVEL_DEG:
        out["verdict"] = "level"
    elif flown > need + ON_DEG:
        out["verdict"] = "short"
    elif flown < need - ON_DEG:
        out["verdict"] = "past"
    else:
        out["verdict"] = "on"
    return out


def _far(metres):
    if metres >= 10000:
        return "{:,.0f} km".format(metres / 1000.0)
    if metres >= 1000:
        return "%.1f km" % (metres / 1000.0)
    return "%.0f m" % metres


def words(label, got):
    """"M1 SHORT need 7 deg now 18 deg 29 km 2:34". What matters most comes
    first: the boxes over the game cut a long line off at the end."""
    verdict = got.get("verdict")
    bits = [label]
    if verdict:
        bits.append({"short": "SHORT", "past": "PAST", "on": "ON COURSE",
                     "level": "LEVEL", "climbing": "CLIMBING"}[verdict])
    bits.append("need %.0f\u00b0" % got["need_deg"])
    if got.get("flown_deg") is not None and verdict not in ("level", "climbing"):
        bits.append("now %.0f\u00b0" % got["flown_deg"])
    bits.append(_far(got["range_m"]))
    eta = got.get("eta_s")
    if eta is not None and eta < 3600:
        bits.append("%d:%02d" % divmod(int(round(eta)), 60))
    return " ".join(bits)
