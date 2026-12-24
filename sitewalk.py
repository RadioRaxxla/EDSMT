"""A site from landing to leaving (1.202): one short walk-through.

A tester found the workflow confusing: some things happen by themselves
(circles, sometimes counting a rig) and others need a press (picking up rigs,
updating deposits), and nothing said which was which. This is the list, in
the order a site is worked. Each step says what EDSMT does by itself and what
the commander presses. Plain words, no toolkit: the Help window, the welcome
window and the guide all read it from here.

Every key named is the default and can be changed in Settings > Keys, so the
words say "by default".
"""
from collections import namedtuple

TITLE = "A site from landing to leaving"
DOES = "EDSMT does"
PRESS = "You press"

Step = namedtuple("Step", "heading does press")

STEPS = (
    Step("Landing",
         "Lists the bodies you can land on, best first, and keeps the list "
         "up as you scan. When the game names the signal you targeted, it "
         "picks the same signal for you.",
         "Where to land, to see the list. Fly down and land yourself."),
    Step("At the mining location",
         "Brings the overlay up while you drive a Rhino. The guide box says "
         "which step you are on.",
         "Alt+1 by default in the middle, to log the signal and set the "
         "centre. Alt+2 by default at the edge, to set the border."),
    Step("Marking a deposit",
         "Records it with its position, and clears the rigs, amount and "
         "density boxes for the next one. Beside a deposit already on the map "
         "it says so and offers UPDATE instead.",
         "Alt+3 by default, or MARK DEPOSIT, once the commodity, rigs, "
         "amount and density boxes are filled in."),
    Step("Putting rigs down",
         "Counts a rig when you press its key, press RIG DOWN, or hold the "
         "SRV's fire button, if that is switched on in Settings > Rigs (a new "
         "install has it on). Once a rig is counted it draws it on the map, "
         "the scope and the compass, with its spacing circles round it. The "
         "first rig down starts your earnings session.",
         "The rig's key as you drop it: Alt+4 to Alt+9 by default for rigs 1 "
         "to 6. With a second Rhino, its rigs have their own keys: "
         "Shift+Alt+4 to Shift+Alt+9 by default. Or RIG DOWN for the next "
         "free one."),
    Step("While the rigs work",
         "Warns TOO CLOSE TO RIG before you drop the next one, TOO FAR FROM "
         "RIG when you drive out of range (3,500 m by default), and COLLECT "
         "RIG when you are back beside a rig that went down more than two "
         "minutes ago. That is a prompt to look at the rig, not a sign it is "
         "full: a well-charged rig takes about 6 minutes to fill and a low "
         "one about 8. Counts the tonnes refined against each rig and "
         "flashes it full at 12.",
         "Nothing. Drive and mine."),
    Step("Picking rigs up",
         "Nothing. The game records nothing when a rig is collected, so "
         "EDSMT cannot see it. A rig stays counted, and its warnings stay, "
         "until you say it is up. A Rhino can collect only its own rigs: "
         "the list puts the Rhino you are in first and says whose the "
         "others are.",
         "AltGr plus the rig's number, AltGr+4 to AltGr+9 by default. "
         "For the second Rhino's rigs, Shift+AltGr+4 to Shift+AltGr+9 by "
         "default, which asks for a second press while you are in the other "
         "Rhino. AltGr+0 for every rig of the Rhino you are in. The last one "
         "up ends the session."),
    Step("Still there, or depleted",
         "Stamps a deposit of yours as seen when you drive onto it, and "
         "asks nothing: no question, no window. It counts the tonnes "
         "mined from the journal. A rig on a deposit, or a tonne mined "
         "from it, says it is still there. Settings has a switch if you "
         "would like to be asked.",
         "UPDATE (AltGr+3 by default) if it is still there, or DEPOSIT "
         "DEPLETED if it is worked out. Both are always a press."),
    Step("Leaving the body",
         "Clears the rigs and every warning for them by itself when you "
         "leave the body.",
         "Nothing."),
)


def lines(steps=STEPS):
    """The walk-through as plain text lines, for a window, the guide and the
    tests: a numbered heading, then the two parts, then a blank line."""
    out = []
    for number, step in enumerate(steps, 1):
        out.append("%d. %s" % (number, step.heading))
        out.append("   %s: %s" % (DOES, step.does))
        out.append("   %s: %s" % (PRESS, step.press))
        out.append("")
    return out[:-1] if out else out


def text(steps=STEPS):
    return "\n".join(lines(steps))
