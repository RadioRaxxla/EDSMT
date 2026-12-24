"""Working out regrowth from your own deposits (1.204): done once for a set
of deposits, not once for every find on the body on every tick, and done
again the moment a deposit changes."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import crowd as CR                # noqa: E402
import regrowth as RG             # noqa: E402

fails = []


def check(name, ok, got=""):
    print("  %s  %s%s" % ("PASS" if ok else "FAIL", name, "" if ok else "   <-- %r" % (got,)))
    if not ok:
        fails.append(name)


def row(n, notes="", amount="High"):
    return {"id": n, "system": "Sol", "body": "Earth 1", "commodity": "Gold", "amount": amount,
            "notes": notes, "depleted_at": "", "rechecks": "", "lat": "1.0", "lon": "1.0"}


BACK = "Regrown (worked out %d d ago)"
deposits = [row(n) for n in range(40)]
asked = []
real = RG.own_measure


def counted(*a, **k):
    asked.append(a[1:])
    return real(*a, **k)


RG.own_measure = counted
crowd = CR.Crowd()
crowd.own = lambda: deposits
for _ in range(50):
    crowd.regrow_days("Gold")
    crowd.regrow_days("Silver")
check("a hundred askings, worked out once for each commodity", len(asked) == 2, len(asked))
check("nothing seen back yet", crowd.regrow_days("Gold") is None)

straight = real(deposits, "Gold")
for n in range(4):
    deposits[n]["notes"] = BACK % (20 + n)
fresh = real(deposits, "Gold")
check("a changed deposit is taken in at once", crowd.own_measure("Gold") == fresh, crowd.own_measure("Gold"))
check("... and it is a new answer", fresh != straight, fresh)
deposits.append(row(99, BACK % 30))
check("so is a new one", crowd.own_measure("Gold") == real(deposits, "Gold"))
kept = crowd.own_measure("Gold")
if kept:
    kept["days"] = -1
check("a caller cannot change what is kept", crowd.own_measure("Gold") == real(deposits, "Gold"))


class Store:
    def at(self, system, body):
        return deposits


del asked[:]
days = []
RG.due_near(Store(), "Sol", "Earth 1", 1.0, 1.0, 1000000.0, regrow_days=lambda c: days.append(c))
check("finds not worked out are not asked about", days == [], len(days))
deposits[5]["amount"] = "Depleted"
RG.due_near(Store(), "Sol", "Earth 1", 1.0, 1.0, 1000000.0, regrow_days=lambda c: days.append(c))
check("the one that is worked out is", days == ["Gold"], days)

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
