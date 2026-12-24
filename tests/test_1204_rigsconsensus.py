"""1.204: the rigs figure most commanders give, where the map sends it.

The answers here are made up: a map that sends rigs_consensus, rigs_agreeing
and rigs_readings with a find, one that sends nothing, and ones that send
nonsense.

    python tests/test_1204_rigsconsensus.py
"""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-consensus-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP
os.environ["EDSMT_BACKUP_DIR"] = os.path.join(TMP, "backup")
os.environ["EDSMT_DOCUMENTS_DIR"] = os.path.join(TMP, "documents")

import onespot as ONE       # noqa: E402
import edsmt as APP         # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


def answer(**extra):
    """One find as the map sends it."""
    item = {"id": 1, "system": "Ega", "planet": "Ega 1", "spot": "1", "type": "Platinum",
            "rigs": 3, "lat": 12.5, "lon": -45.5, "uploader": "Someone",
            "created": "2026-12-01T10:00:00+00:00"}
    item.update(extra)
    return item


def taken(*items):
    """The answer filed by the app's own reader, as the rows it keeps."""
    app = APP.EDSMT.__new__(APP.EDSMT)
    app.settings, app.shared = {}, {}
    app.bring_back_own = lambda *args: None

    class Marks:
        def take_rows(self, rows):
            pass
    app.site_marks = lambda: Marks()
    app.refresh_deposits = app.redraw = lambda *args, **kwargs: None
    app.take_shared(True, json.dumps({"system": "Ega", "body": "Ega 1",
                                      "deposits": list(items)}))
    return app.shared[("ega", "ega 1")]["rows"]


def shown(rows, cmdr="Jameson"):
    out = ONE.one_target_each([{"deposit": row, "range_m": 10.0} for row in rows], cmdr)
    return [row["deposit"] for row in out]


plain = taken(answer())
check("without the fields the row is as before",
      shown(plain)[0]["rigs"] == "3" and "rigs_consensus" not in plain[0], shown(plain))

sent = taken(answer(rigs_consensus=5, rigs_agreeing=3, rigs_readings=4))
got = shown(sent)[0]
check("the figure most commanders give is shown",
      (got["rigs"], got["rigs_agreed"], got["rigs_readings"]) == ("5", 3, 4), got)
check("the row as received is left alone", sent[0]["rigs"] == "3", sent[0])

for label, extra in (
        ("one commander is not a consensus",
         {"rigs_consensus": 5, "rigs_agreeing": 1, "rigs_readings": 1}),
        ("more agreeing than reported is ignored",
         {"rigs_consensus": 5, "rigs_agreeing": 4, "rigs_readings": 2}),
        ("nothing for a figure is ignored",
         {"rigs_consensus": 0, "rigs_agreeing": 3, "rigs_readings": 3}),
        ("words for numbers are ignored",
         {"rigs_consensus": "lots", "rigs_agreeing": 3, "rigs_readings": 3}),
        ("empty fields are ignored",
         {"rigs_consensus": None, "rigs_agreeing": None, "rigs_readings": None}),
        ("a field missing is ignored", {"rigs_consensus": 5, "rigs_agreeing": 3})):
    check(label, shown(taken(answer(**extra)))[0]["rigs"] == "3")

mine = taken(answer(uploader="Jameson", rigs=6, rigs_consensus=5, rigs_agreeing=3,
                    rigs_readings=4))
check("your own count is never overruled", shown(mine)[0]["rigs"] == "6", shown(mine))
own = {"system": "Ega", "body": "Ega 1", "commodity": "Platinum", "rigs": "2",
       "lat": "12.5", "lon": "-45.5", "id": "7"}
both = shown([own] + sent)
check("nor by a find of the same spot from the map",
      len(both) == 1 and both[0]["rigs"] == "2", both)

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
