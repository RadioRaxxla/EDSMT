"""Whether the mineral scanner fired between two places of a survey (1.204).

The survey paints a disc of scanner range round each place the Rhino has
been. The scanner only sweeps while its fire button is down, and it sits in
a fire group: on Primary fire or on Secondary fire, whichever the commander
gave it. With that choice made in Settings, a place is painted only when
the button was down at some moment since the place before it.

Which key, mouse button or joystick button that is comes from the game's own
binds file, which gamebinds.py reads and never writes; whether it is down is
looked at, as the long press for a rig already does. Nothing is ever pressed
for the commander, and nothing about a press is kept.

Left on "always", every place driven counts, as it did before.
"""

ALWAYS = "always"
CHOICES = (ALWAYS, "primary", "secondary")


def choice(settings):
    """"always", "primary" or "secondary" from Settings; "always" for
    anything else."""
    value = str((settings or {}).get("survey_scanner_fire") or ALWAYS).strip().lower()
    return value if value in CHOICES else ALWAYS


class FireGate:
    """Remembers that the button was down since last asked."""

    def __init__(self):
        self.fired = False

    def see(self, down):
        if down:
            self.fired = True

    def take(self):
        """Whether it was down since the last take; forgotten once told."""
        fired, self.fired = self.fired, False
        return fired

    def reset(self):
        self.fired = False
