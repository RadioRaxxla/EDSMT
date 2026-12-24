"""The order the checks run in.

EDSMT_TESTS_FIRST names checks, by file name and separated by commas, that
run before the rest. The timed checks go first on a machine that is about to
get busy. Every check still runs, once, and the rest keep their order.

EDSMT_TESTS_AGAIN=1 is for a machine somebody is using while the checks run:
a window check fails when another program takes the screen or the keyboard
from it. A check that failed is then run once more, alone, at the end. One
that passes the second time is named in the summary; one that fails twice
fails the run. The timed checks (perf_* and *speed*) are never run again: their first
run is the one judged. Off unless asked for."""
import os


def names(value):
    """The file names in an EDSMT_TESTS_FIRST value."""
    return [n.strip() for n in (value or "").split(",") if n.strip()]


def first(checks, wanted):
    """`checks` ((label, script) pairs) with the wanted scripts moved to the
    front, in the order they were asked for. A name that matches nothing is
    ignored; nothing is dropped and nothing runs twice."""
    wanted = list(dict.fromkeys(wanted))
    rank = {name: i for i, name in enumerate(wanted)}
    front = sorted((c for c in checks if os.path.basename(c[1]) in rank),
                   key=lambda c: rank[os.path.basename(c[1])])
    rest = [c for c in checks if os.path.basename(c[1]) not in rank]
    return front + rest


def again(value):
    """Whether an EDSMT_TESTS_AGAIN value asks for the second run."""
    return str(value or "").strip().lower() in ("1", "yes", "true", "on")


def second_run(failed, run):
    """Each failed check ((label, script) pairs) once more, alone.
    run(script) gives (return code, output). Returns (still failed, passed
    the second time, [(label, output)]), each in the order given."""
    still, came_good, said = [], [], []
    for label, script in failed:
        name = os.path.basename(script)
        if name.startswith("perf_") or "speed" in name:
            # A timed check is judged on its first run only.
            still.append((label, script))
            continue
        code, out = run(script)
        said.append((label, out))
        (came_good if code == 0 else still).append((label, script))
    return still, came_good, said
