"""When a time budget is enforced.

A budget is a guard on a machine whose speed is known. On a shared machine
(GitHub's runners) the clock says more about the neighbours than about the
app, so there a timing is printed and not judged; the exact checks beside the
timings are judged everywhere.
"""


def shared_machine(environ):
    """True on a machine whose timings mean nothing."""
    return environ.get("GITHUB_ACTIONS") == "true"


def within(took, seconds):
    """True when a step was timed and took no longer than its budget."""
    return took is not None and took <= seconds
