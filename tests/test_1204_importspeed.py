"""1.204: a large import does not hold the window up, and drops nothing.

Every find used to be compared with the whole file and the whole record
written again for each one. Counted here, not timed, so a slow computer
does not fail it.

    python tests/test_1204_importspeed.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-importspeed-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

import importers as IMP   # noqa: E402
import survey as SV       # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


HEAD = "System,Body,Commodity,Marker Latitude,Marker Longitude,Rig Count,Planet Radius Km"
rows = [HEAD]
for body in range(10):
    for n in range(30):
        rows.append("Sol,Sol %d,Painite,%.4f,%.4f,3,1000" % (body, n - 15, n * 2.0))
source = IMP.read_text("\n".join(rows))
check("the file is read", source.rows == 300 and not source.error, source.error)

writes = []
real_write, real_same = SV._write, IMP._same_find
compared = [0]


def counted_write(path, *args, **kwargs):
    writes.append(os.path.basename(path))
    return real_write(path, *args, **kwargs)


def counted_same(*args, **kwargs):
    compared[0] += 1
    return real_same(*args, **kwargs)


SV._write, IMP._same_find = counted_write, counted_same
try:
    os.makedirs(os.path.join(TMP, "data"))
    store = SV.Survey(os.path.join(TMP, "data"))
    plan = IMP.make_plan(source, store, 100.0)
    check("the same spot on another body is another find", len(plan.new) == 300,
          (len(plan.new), len(plan.known)))
    check("a find is compared with its own body's only", compared[0] <= 10 * 30 * 30, compared[0])
    result = IMP.apply(plan, store, TMP, 100.0)
    check("all of them are added", result["ok"] and result["taken"] == 300, result)
    check("each file is written once, not once a find",
          writes.count("deposits.csv") == 1 and writes.count("locations.csv") <= 1, writes[:6])
    check("and they are on disk", len(SV.Survey(os.path.join(TMP, "data")).deposits) == 300)
    again = IMP.make_plan(source, store, 100.0)
    check("importing it again adds nothing", not again.new and len(again.known) == 300)
    twice = IMP.make_plan(IMP.read_text("\n".join(rows[:2] + rows[1:2])),
                          SV.Survey(os.path.join(TMP, "empty")), 100.0)
    check("the same row twice in one file is one find", len(twice.new) == 1 and len(twice.known) == 1)

    print("\n-- a write put off is never lost --")
    book = SV.Survey(os.path.join(TMP, "half"))
    try:
        with book.one_write():
            book.add_deposit(system="Sol", body="Sol 1", commodity="Painite", lat=1, lon=1)
            raise ValueError("stopped half way")
    except ValueError:
        pass
    check("what was added before a failure is kept",
          len(SV.Survey(os.path.join(TMP, "half")).deposits) == 1)
    writes.clear()
    book.add_deposit(system="Sol", body="Sol 1", commodity="Gold", lat=2, lon=2)
    check("afterwards a find is written at once, as before", writes == ["deposits.csv"], writes)

    print("\n-- the other ways many finds come in --")
    import edsmt as APP   # noqa: E402
    os.makedirs(os.path.join(TMP, "lines"))
    book = SV.Survey(os.path.join(TMP, "lines"))
    lines = [APP.share_line({"system": "Sol", "body": "Sol 1", "location": "1", "commodity": "Painite",
                             "lat": n, "lon": n * 2, "rigs": "3"}) for n in range(20)]
    writes.clear()
    took = APP.take_share_lines(book, "\n".join(lines))
    check("twenty pasted lines are one write", took["taken"] == 20
          and writes.count("deposits.csv") == 1, (took, len(writes)))
    source_text = open(os.path.join(REPO, "edsmt.py"), encoding="utf-8").read()
    for name in ("bring_back_own", "take_own_sweep"):
        at = source_text.index("    def %s(self" % name)
        body = source_text[at:source_text.index("\n    def ", at + 10)]
        check("%s writes once" % name, "with SV.one_write(" in body)
finally:
    SV._write, IMP._same_find = real_write, real_same

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
