"""1.204: the tracker itself is checked past row 139.

test_backlog.py ties each requirement up to 139 to the code. The tracker is
not in this tree, so this reads it from the file named by EDSMT_TRACKER and
checks that every row is read, the ones past 139 among them, and that each
has a state that means something. With EDSMT_TRACKER unset it says the
tracker is skipped and passes; the reader is still checked on made-up rows.

A row is one line "ROW <id> | <state> | <version>", then its "ASK:" line and
its "NOTES:" line. Only ids and states are ever printed.

    python tests/test_1204_tracker.py
"""
import os
import re
import sys

SWITCH = "EDSMT_TRACKER"
STATES = ("ASKED", "PART", "BUILT", "LIVE", "HIS", "RULE")
LAST_IN_BACKLOG = 139
HEAD = re.compile(r"^ROW (\S+) \| ([^|]*?) \| ([^|]*?)\s*$")

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


def parse(text):
    """(rows, unread): a dict for each row, and the line numbers of lines that
    start like a row and cannot be read as one."""
    rows, unread = [], []
    for number, line in enumerate(text.splitlines(), 1):
        if line.startswith("ROW "):
            match = HEAD.match(line)
            if match:
                rows.append({"id": match.group(1), "state": match.group(2), "ask": ""})
            else:
                unread.append(number)
        elif line.startswith("ASK:") and rows:
            rows[-1]["ask"] = line[4:].strip()
    return rows, unread


def number_of(row_id):
    """The leading number of a row's id ("140", "140a"), or 0 for none."""
    match = re.match(r"\d+", row_id)
    return int(match.group()) if match else 0


def faults(text):
    """What is wrong with a tracker, as (what, which) pairs; none when sound."""
    rows, unread = parse(text)
    found = []
    if unread:
        found.append(("lines that are not read as rows", unread))
    if not any(number_of(r["id"]) > LAST_IN_BACKLOG for r in rows):
        found.append(("no row past %d was read" % LAST_IN_BACKLOG, len(rows)))
    bad = [r["id"] for r in rows if r["state"] not in STATES]
    if bad:
        found.append(("rows with no known state", bad))
    ids = [r["id"] for r in rows]
    twice = sorted({i for i in ids if ids.count(i) > 1})
    if twice:
        found.append(("ids used twice", twice))
    empty = [r["id"] for r in rows if not r["ask"]]
    if empty:
        found.append(("rows that ask nothing", empty))
    return found


print("== the reader, on made-up rows ==")
GOOD = "".join("ROW %s | %s | v-\nASK: something\nNOTES: more\n\n" % (100 + 10 * i, state)
               for i, state in enumerate(STATES))
rows, unread = parse(GOOD)
check("six rows, one of each state, past 139 among them",
      [r["state"] for r in rows] == list(STATES) and not unread and faults(GOOD) == [], (rows, unread))


def caught(text, what):
    return any(found.startswith(what) for found, _which in faults(text))


check("a state that is not one of the six is caught",
      caught(GOOD + "ROW 200 | DONE | v-\nASK: x\n", "rows with no known state"))
check("a row with no state is caught", caught(GOOD + "ROW 200\nASK: x\n", "lines that are not read"))
check("an id used twice is caught", caught(GOOD + "ROW 150 | BUILT | v-\nASK: x\n", "ids used twice"))
check("a row that asks nothing is caught", caught(GOOD + "ROW 200 | BUILT | v-\n", "rows that ask"))
check("a tracker that stops at 139 is caught", caught("ROW 139 | BUILT | v-\nASK: x\n", "no row past"))

print("== the tracker ==")
path = os.environ.get(SWITCH)
if not path:
    print("  SKIPPED  the tracker is not in this tree (set %s to its file)" % SWITCH)
elif not os.path.isfile(path):
    check("the file %s names is there" % SWITCH, False, "no such file")
else:
    with open(path, "r", encoding="utf-8") as handle:
        text = handle.read()
    found = faults(text)
    check("every row is read, past %d too, each with an ask and a state" % LAST_IN_BACKLOG,
          not found, found)
    print("        %d rows read" % len(parse(text)[0]))

print()
print("FAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
