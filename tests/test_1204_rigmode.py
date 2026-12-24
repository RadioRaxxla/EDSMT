"""1.204 (row 817): firing the Rhino's weapon does not put a rig down.

The rule: a long press of fire counts as a rig only with the HUD in
Analysis mode; in Combat mode it is the weapon. It applies to: the long
press of Primary fire and of Secondary fire (the turret), on mouse and
keyboard alike, whichever the commander chose.
"""
import os
import queue
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import inputmix as IM  # noqa: E402

FAILURES = []
SRV, ANALYSIS = 1 << 26, 1 << 27


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else "  %r" % (detail,)))
    if not ok:
        FAILURES.append(name)


check("in the SRV, Combat mode: not a rig", IM.rig_mode(SRV) is False)
check("in the SRV, Analysis mode: a rig", IM.rig_mode(SRV | ANALYSIS) is True)
check("Status.json not read yet: counts as before", IM.rig_mode(0) is True)
check("looking at a panel or a map (GuiFocus not 0): not a rig", IM.rig_mode(SRV | ANALYSIS, 2) is False)
check("in the cockpit (GuiFocus 0): a rig", IM.rig_mode(SRV | ANALYSIS, 0) is True)
check("a GuiFocus that is not a number changes nothing", IM.rig_mode(SRV | ANALYSIS, "x") is True)
import journal as _J  # noqa: E402
with open(_J.__file__, encoding="utf-8") as _fh:
    check("the watcher reads GuiFocus from Status.json", 'data.get("GuiFocus")' in _fh.read())
with open(IM.__file__, encoding="utf-8") as _fh:
    check("and the long press asks it", '"gui_focus", 0' in _fh.read())


class Keys:
    def __init__(self):
        self.events = queue.Queue()


class Game:
    in_rhino = True
    in_srv = True


class Watcher:
    def __init__(self, flags):
        self.flags = flags


class Reader:
    down = False

    def any_down(self, _inputs):
        return self.down

    def forget(self):
        pass


class Front:
    def elite_in_front(self):
        return True

    def available(self):
        return True


class App:
    def __init__(self, flags):
        self.settings = {"long_press_rig": True, "long_press_button": "secondary",
                         "long_press_seconds": "2"}
        self.game, self.hotkeys, self.watcher = Game(), Keys(), Watcher(flags)
        self.troubles = []

    def after(self, _ms, _fn=None, *rest):
        return "timer"

    def trouble(self, what, exc):
        self.troubles.append((what, repr(exc)))


def hold_with(flags, hold=2.6):
    app = App(flags)
    st = IM.state(app)
    st.reader, st.mouse = Reader(), Front()
    clock = [500.0]
    st.clock = lambda: clock[0]
    st.binds, st.binds_at = {}, clock[0] + 10 ** 6
    IM.mouse_tick(app)
    st.reader.down = True
    for _ in range(int(round(hold * 20)) + 1):
        clock[0] += 0.05
        IM.mouse_tick(app)
    st.reader.down = False
    clock[0] += 0.05
    IM.mouse_tick(app)
    out = []
    while not app.hotkeys.events.empty():
        out.append(app.hotkeys.events.get())
    return out, app.troubles


check("turret fire held in Combat mode places no rig", hold_with(SRV) == ([], []), hold_with(SRV))
check("held in Analysis mode places one", hold_with(SRV | ANALYSIS) == (["rigs"], []),
      hold_with(SRV | ANALYSIS))

print("FAILURES: %d" % len(FAILURES))
if FAILURES:
    sys.exit(1)
print("Everything passed.")
