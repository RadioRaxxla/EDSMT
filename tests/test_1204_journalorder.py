"""Row 702: the newest journal is chosen by the time in its name, never by a
modification time a backup or sync tool can change."""
import os
import sys
import tempfile
import time

os.environ.setdefault("LOCALAPPDATA", tempfile.gettempdir())
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import journal as J

failures = []


def check(label, ok):
    print(("  PASS  " if ok else "  FAIL  ") + label)
    if not ok:
        failures.append(label)


with tempfile.TemporaryDirectory() as folder:
    names = ["Journal.2026-12-14T101010.01.log", "Journal.2026-12-15T181552.01.log",
             "Journal.2026-12-15T181552.02.log", "Journal.211230232713.01.log"]
    for name in names:
        with open(os.path.join(folder, name), "w", encoding="utf-8") as handle:
            handle.write("{}\n")
    old = os.path.join(folder, names[0])
    later = time.time() + 3600
    os.utime(old, (later, later))          # a sync tool touches the oldest
    order = [os.path.basename(p) for p in J._sorted_journals(folder)]
    check("the touched old journal is still not the newest", order[-1] == names[2])
    check("a part number orders within one start time",
          order.index(names[1]) < order.index(names[2]))
    check("the old name form sorts as 2021", order[0] == names[3])
    check("a name that does not parse falls back to its time",
          J.journal_key("Journal.odd.log", 5.0) == ("", 5.0))

print("FAILURES: %d" % len(failures))
sys.exit(1 if failures else 0)
