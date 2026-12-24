"""1.204: what the map says before the first drive on a body.

Other commanders' finds are on the map from the start. Where none of the
finds on a body are the commander's own, the map says how many are theirs
and that the commander's own will join them. With one of the commander's
own on the body, or nothing there at all, it says nothing.

    python tests/test_1204_firstdrive.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-firstdrive-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

import planview as PV    # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


def row(n, shared, bearing=0.0):
    return {"range_m": 100.0 * n, "bearing": bearing,
            "deposit": {"id": "d%d" % n, "commodity": "Platinum", "shared": shared,
                        "cmdr": "Someone" if shared else "Me", "rigs": "2"}}


print("\n-- the line --")
three = PV.first_drive_line([row(1, True), row(2, True), row(3, True)])
check("three finds of other commanders are counted", three.startswith("3 finds here from other commanders"), three)
check("it says they are on the shared map", "on the shared map" in three, three)
check("and that none are the commander's own yet", "None are yours yet" in three, three)
one = PV.first_drive_line([row(1, True)])
check("one find is one find", one.startswith("1 find here from other commanders"), one)
check("one of the commander's own on the body and it says nothing",
      PV.first_drive_line([row(1, True), row(2, False)]) == "")
check("only the commander's own: nothing", PV.first_drive_line([row(1, False)]) == "")
check("an empty map: nothing", PV.first_drive_line([]) == "" and PV.first_drive_line(None) == "")
check("a row with no deposit counts as the commander's own", PV.first_drive_line([{}]) == "")

print("\n-- on the map --")
import tkinter as tk          # noqa: E402
import edsmt as A             # noqa: E402

root = tk.Tk()
root.geometry("900x700")
view = A.PlanView(root)
view.pack(fill="both", expand=True)
root.update()


def shown(rows):
    view.show(rows, caption="test")
    view.redraw()
    root.update()
    return [view.itemcget(i, "text") for i in view.find_withtag("firstdrive")]


got = shown([row(1, True, 10.0), row(2, True, 200.0)])
check("the map prints the line when every find is another commander's",
      len(got) == 1 and got[0].startswith("2 finds here"), got)
check("and not once one is the commander's own",
      shown([row(1, True, 10.0), row(2, False, 200.0)]) == [])
check("nor on an empty map", shown([]) == [])
root.destroy()

print("\nFAILURES: %d" % len(fails))
for label in fails:
    print("  - " + label)
sys.exit(1 if fails else 0)
