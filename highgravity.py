"""When the high-gravity warning has something to warn about (1.202).

The warning is for a landing. It was shown for any body the game named with a
position beside it, so a commander flying to a station or a construction site
in orbit of a heavy world - a gas giant among them - got the red triangle in
the middle of the screen.

It is due only for a body that can be landed on, and only when the commander
is on the way down to it or on it: in orbital cruise (the game's ApproachBody),
in the glide, low over the ground, or landed, in the SRV or on foot there.

Pure: it is handed the reader's state and what the scan said of the body.
"""

# A ship this low over the ground is at the surface, not at a station in orbit.
LOW_M = 30000.0


def can_land(landable=None, planet_class=""):
    """False only when it is known that nobody lands there: the scan said so,
    or - with no word from a scan - the body's class is a giant."""
    if landable is True or landable is False:
        return landable
    return "giant" not in str(planet_class or "").lower()


def landing(state, landable=None, planet_class=""):
    """True when the commander is on the way down to the body the reader
    names, or on it, and it is a body that can be landed on."""
    body = str(getattr(state, "body", "") or "")
    if not body or not can_land(landable, planet_class):
        return False
    if getattr(state, "gliding", False):
        return True
    orbital = tuple(getattr(state, "orbital_body", None) or ("", ""))
    if len(orbital) == 2 and str(orbital[1] or "").lower() == body.lower():
        return True
    if not getattr(state, "has_position", False):
        return False
    if getattr(state, "landed", False) or getattr(state, "in_srv", False) \
            or getattr(state, "on_foot", False):
        return True
    height = getattr(state, "altitude", None)
    try:
        return height is not None and 0 <= float(height) <= LOW_M
    except (TypeError, ValueError):
        return False
