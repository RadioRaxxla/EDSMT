"""A signal's centre from the bearing and distance to it (1.204).

A commander who can read the bearing and distance to a mining location
signal, but is not at it, types both and the centre is worked out from where
they are now. The point itself is survey.destination; this is only what can
be typed, and the point dressed as a position the logging can use.
"""
import math
import re

import survey as SV

# Nobody reads a signal from further than this, and a slipped decimal point
# usually lands beyond it.
MOST_M = 2000000.0
_DISTANCE = re.compile(r"^\s*(\d{1,3}(?:,\d{3})+|\d+)(\.\d+)?\s*(km|m)\s*$", re.I)
NEEDS_BEARING = "The bearing is a number from 0 to 360."
NEEDS_DISTANCE = "Give the distance with km or m: 1.2 km, or 850 m."


def bearing(text):
    """Degrees from north, 0 up to 360; 360 is 0. ValueError says what is
    wanted."""
    try:
        value = float(str(text).strip())
    except ValueError:
        raise ValueError(NEEDS_BEARING)
    if not 0.0 <= value <= 360.0:       # nan fails this too
        raise ValueError(NEEDS_BEARING)
    return value % 360.0


def distance(text, radius_m):
    """Metres from "1.2 km" or "850 m". A number with no unit is refused:
    the game shows both, and a guess could be a thousand times out."""
    found = _DISTANCE.match(str(text))
    if not found:
        raise ValueError(NEEDS_DISTANCE)
    value = float(found.group(1).replace(",", "") + (found.group(2) or ""))
    if found.group(3).lower() == "km":
        value *= 1000.0
    value = round(value, 3)
    if value <= 0:
        raise ValueError(NEEDS_DISTANCE)
    most = min(MOST_M, math.pi * float(radius_m))
    if value > most:
        raise ValueError("That is further than a signal on this body can be: "
                         "%s km at most." % "{:,}".format(int(most / 1000)))
    return value


class Point:
    """The worked-out spot, with what logging a signal reads from the game."""

    # Nobody is driving there, so nothing is painted as swept, and nothing
    # the scanner named here belongs to it.
    has_position, in_srv, detected_type = True, False, ""

    def __init__(self, game, lat, lon):
        self.lat, self.lon, self.radius_m = lat, lon, game.radius_m
        self.target_signal = str(getattr(game, "target_signal", "") or "")
        self.cmdr = getattr(game, "cmdr", "") or ""
        self.body_temperature = game.body_temperature


def point(game, degrees, metres):
    """Where `metres` along `degrees` from the game's position is."""
    lat, lon = SV.destination(game.lat, game.lon, degrees, metres, game.radius_m)
    return Point(game, lat, lon)
