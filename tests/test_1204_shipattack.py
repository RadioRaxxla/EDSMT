"""1.204: the ship left by the Rhino under fire. The app warns every
commander once, not again inside a minute, and never for fire on you, on a
fighter, or on a ship that is already away or with the Rhino home."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import voicecues as VC  # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else "   <-- %s" % (extra,)))
    if not cond:
        fails.append(label)


def ev(name, **kw):
    out = {"timestamp": "2026-12-16T02:00:00Z", "event": name}
    out.update(kw)
    return out


SHIP = ev("UnderAttack", Target="Mothership")
HULL = ev("HullDamage", Health=0.8, PlayerPilot=False, Fighter=False)

check("UnderAttack on the Mothership is the ship", VC.ship_hit(SHIP))
check("UnderAttack on You is not", not VC.ship_hit(ev("UnderAttack", Target="You")))
check("UnderAttack on a Fighter is not", not VC.ship_hit(ev("UnderAttack", Target="Fighter")))
check("HullDamage, not piloted and not a fighter, is the ship", VC.ship_hit(HULL))
check("HullDamage while piloting is not", not VC.ship_hit(ev("HullDamage", PlayerPilot=True, Fighter=False)))
check("HullDamage to a fighter is not", not VC.ship_hit(ev("HullDamage", PlayerPilot=False, Fighter=True)))
check("HullDamage without the fields is not", not VC.ship_hit(ev("HullDamage", Health=0.5)))
check("the reader passes both events on", {"UnderAttack", "HullDamage"} <= VC.EVENTS)


def out_on_rhino():
    c = VC.Cues(seed=1)
    c.see(ev("Touchdown", PlayerControlled=True), 0)
    c.see(ev("LaunchSRV", SRVType="mev_rhino", PlayerControlled=True), 10)
    return c


c = out_on_rhino()
c.see(SHIP, 100)
check("ship waiting, Rhino out, ship hit: warned", c.attack_warning(100))
check("not twice for the same hit", not c.attack_warning(101))
c.see(HULL, 120)
check("hit again inside a minute: not again", not c.attack_warning(120))
c.see(SHIP, 170)
check("hit again a minute later: warned again", c.attack_warning(170))
check("the reminder is not said a second time behind it", "hint_dismiss_ship" not in c.pending, c.pending)

c = out_on_rhino()
c.see(ev("Liftoff", PlayerControlled=False), 50)
c.see(SHIP, 100)
check("ship already dismissed: nothing", not c.attack_warning(100))

c = VC.Cues(seed=1)
c.see(ev("Touchdown", PlayerControlled=True), 0)
c.see(SHIP, 100)
check("in the ship, Rhino not out: nothing", not c.attack_warning(100))

c = out_on_rhino()
c.see(ev("UnderAttack", Target="You"), 100)
check("the Rhino itself shot at: not this warning", not c.attack_warning(100))

c = out_on_rhino()
c.see(SHIP, 100)
c.see(ev("DockSRV", PlayerControlled=True), 101)
check("Rhino home before the warning: nothing", not c.attack_warning(102))

print()
if fails:
    print("FAILED: %d" % len(fails))
    raise SystemExit(1)
print("Everything passed.")
