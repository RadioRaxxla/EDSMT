"""1.204: sessions the app missed are recovered from the older journals, once.

Synthetic journals in the shape the game writes, read by the real reader into
the real books. Never the live game folder.

    python tests/test_1204_recover.py
"""
import json
import os
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-recover-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

import sessionrecover as SR   # noqa: E402
import survey as SV           # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


def stamp(day, h, m, s=0):
    return "2026-12-%02dT%02d:%02d:%02dZ" % (day, h, m, s)


def session_lines(day, tonnes, sold=True, start_h=10):
    out = [{"timestamp": stamp(day, start_h, 0), "event": "Fileheader", "part": 1,
            "language": "English/UK", "gameversion": "4.0.0.1"},
           {"timestamp": stamp(day, start_h, 0, 1), "event": "LoadGame", "Commander": "TEST"},
           {"timestamp": stamp(day, start_h, 0, 2), "event": "Location", "StarSystem": "Ega",
            "Body": "Ega 1", "BodyType": "Planet", "Docked": False},
           {"timestamp": stamp(day, start_h, 1), "event": "LaunchSRV", "SRVType": "mev_rhino",
            "ID": 5, "PlayerControlled": True}]
    for i in range(tonnes):
        out.append({"timestamp": stamp(day, start_h, 2, i), "event": "MiningRefined", "Type": "platinum"})
    out.append({"timestamp": stamp(day, start_h, 30), "event": "DockSRV", "SRVType": "mev_rhino", "ID": 5})
    if sold:
        out.append({"timestamp": stamp(day, start_h, 40), "event": "MarketSell", "Type": "platinum",
                    "Count": tonnes, "SellPrice": 200000, "TotalSale": tonnes * 200000,
                    "AvgPricePaid": 0})
    return out


def write(folder, name, events):
    with open(os.path.join(folder, name), "w", encoding="utf-8") as fh:
        for ev in events:
            fh.write(json.dumps(ev) + "\n")


folder = os.path.join(TMP, "saved")
os.makedirs(folder)
write(folder, "Journal.2026-12-01T100000.01.log", session_lines(1, 8))
write(folder, "Journal.2026-12-02T100000.01.log", session_lines(2, 12))
write(folder, "Journal.2026-12-03T100000.01.log", [{"timestamp": stamp(3, 9, 0), "event": "Fileheader"}])

print("-- reading --")
rows = SR.recover(folder)
check("two sessions found, none from the empty journal", len(rows) == 2, [r.get("started") for r in rows])
check("their tonnes are right", sorted(sum(SV.unpack_counts(r.get("mined")).values()) for r in rows) == [8, 12],
      [r.get("mined") for r in rows])
check("and what they sold for", all(float(SV.earned(r) or 0) > 0 for r in rows), [r.get("credits") for r in rows])
check("all closed", all(str(r.get("closed") or "").strip() for r in rows))

print("-- merging --")
books_dir = os.path.join(TMP, "books")
os.makedirs(books_dir)
books = SV.Earnings(books_dir)
existing = books.start("Ega", "Ega 1", "TEST", stamp(2, 10, 1), by="refined")
existing["ended"] = stamp(2, 10, 40)
books.save()
added = SR.merge(books, rows)
check("the session already booked is not added twice", added == 1 and len(books.sessions) == 2, (added, len(books.sessions)))
check("the booked one is untouched", books.sessions[0]["id"] == existing["id"]
      and books.sessions[0]["ended"] == stamp(2, 10, 40))
check("the new one says where it came from", "older journal" in books.sessions[1].get("notes", ""))
check("merging again adds nothing", SR.merge(books, rows) == 0 and len(books.sessions) == 2)
check("it was saved", len(SV.Earnings(books_dir).sessions) == 2)

print("-- once --")
check("not done before", not SR.done(books_dir))
SR.mark(books_dir)
check("done after", SR.done(books_dir))

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
