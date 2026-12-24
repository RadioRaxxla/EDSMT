"""How finely the game writes a position, measured as it is read (1.204).

Status.json gives latitude and longitude in steps: every value is a whole
number of some small angle. The step need not be the same in the Rhino, in
the ship and on foot, and a position that comes in coarse steps is only
good to the size of one step on the ground. So nothing is assumed: the step
is worked out from the readings themselves, for each of the three, and
follows what the game is writing now.

Only the size of the step is kept. A place is never written down here.
"""
import math
from collections import deque

VEHICLES = ("srv", "ship", "foot")
MICRO = 1_000_000      # readings are compared in millionths of a degree
WINDOW = 24            # the newest different readings looked at, on each axis
MIN_VALUES = 12        # fewer than this many, and no figure is given
COARSE_M = 50.0        # a step this long on the ground, or more, is coarse


def _micro(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    if not math.isfinite(value):
        return None
    return int(round(float(value) * MICRO))


class StepMeter:
    """feed() every reading; step_deg() and step_m() say what was found."""

    def __init__(self):
        self._seen = {name: (deque(maxlen=WINDOW), deque(maxlen=WINDOW))
                      for name in VEHICLES}

    def feed(self, vehicle, lat, lon):
        """One reading in `vehicle` ("srv", "ship" or "foot"). True when it
        was a new value on either axis."""
        axes = self._seen.get(vehicle)
        if axes is None:
            return False
        new = False
        for values, raw in zip(axes, (lat, lon)):
            value = _micro(raw)
            if value is None or (values and values[-1] == value):
                continue
            values.append(value)
            new = True
        return new

    @staticmethod
    def _axis_step(values):
        if len(values) < MIN_VALUES:
            return None
        first, step = values[0], 0
        for value in values:
            step = math.gcd(step, abs(value - first))
        return step or None

    def step_deg(self, vehicle):
        """The step in degrees, or None while too little has been read. The
        coarser of the two axes when both are known."""
        axes = self._seen.get(vehicle)
        if axes is None:
            return None
        found = [s for s in (self._axis_step(values) for values in axes) if s]
        return max(found) / MICRO if found else None

    def step_m(self, vehicle, radius_m):
        """The step as a length on the ground of a body of that radius."""
        step = self.step_deg(vehicle)
        try:
            radius = float(radius_m)
        except (TypeError, ValueError):
            return None
        if step is None or radius <= 0:
            return None
        return math.radians(step) * radius

    def coarse(self, vehicle, radius_m, limit_m=COARSE_M):
        """True only when the step has been measured and is that long."""
        length = self.step_m(vehicle, radius_m)
        return bool(length is not None and length >= limit_m)
