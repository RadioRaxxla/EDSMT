"""1.204 (row 604): a check on a window waits for what is on its way.

A build stopped twice on checks that pass alone: they looked at a table four
turns of the event loop after the answer, and a busy computer needs more. The
wait is in one place now, tests/waitlib.py. This holds it there: no test may
count turns by itself, and the shared wait is shown doing what it says.

    python tests/test_1204_waits.py
"""
import ast
import glob
import os
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else "   <-- %s" % (extra,)))
    if not cond:
        fails.append(label)


def counts_turns(source):
    """Lines of functions that only turn the event loop a set number of times."""
    out = []
    for fn in ast.walk(ast.parse(source)):
        if not isinstance(fn, ast.FunctionDef) or len(fn.body) > 3:
            continue
        for loop in fn.body:
            if not isinstance(loop, ast.For) or not isinstance(loop.iter, ast.Call):
                continue
            if getattr(loop.iter.func, "id", "") != "range":
                continue
            called = [n.func for n in ast.walk(loop) if isinstance(n, ast.Call)]
            names = {f.attr if isinstance(f, ast.Attribute) else getattr(f, "id", "") for f in called}
            if "update" in names and names <= {"update", "update_idletasks", "range", "sleep"}:
                out.append(fn.lineno)
    return out


print("== no test counts turns by itself ==")
check("a counted wait is seen", counts_turns(
    "def pump(n=4):\n    for _ in range(n):\n        app.update()\n") == [1])
check("a wait on a result is not", counts_turns(
    "def pump(n=4):\n    wait_until(lambda: rows(), app.update)\n") == [])
found = []
for path in sorted(glob.glob(os.path.join(HERE, "*.py"))):
    if os.path.basename(path) == "waitlib.py":
        continue
    with open(path, encoding="utf-8") as handle:
        found += ["%s:%d" % (os.path.basename(path), n) for n in counts_turns(handle.read())]
check("every test uses the shared wait (tests/waitlib.py)", not found, found)

print("== the shared wait ==")
try:
    import tkinter
    root = tkinter.Tk()
except Exception as exc:                       # no display
    print("  SKIP  no display here: %s" % exc)
    root = None
if root is not None:
    import waitlib as W
    seen = []
    root.after(150, lambda: seen.append("timer"))
    W.settled(root, 1)
    check("a short timer already running has fired", seen == ["timer"], seen)

    box = []

    def worker():
        time.sleep(0.2)
        box.append("answer")

    def look():
        if box:
            seen.append(box.pop())
        else:
            root.after(50, look)

    threading.Thread(target=worker, daemon=True).start()
    root.after(50, look)
    W.settled(root, 1)
    check("a thread's answer has been picked up by the window", seen[-1] == "answer", seen)

    child = tkinter.Toplevel(root)
    child.after(300, lambda: seen.append("never"))
    child.destroy()
    began = time.time()
    W.settled(root, 1)
    check("a window that has gone is not waited for to the deadline", time.time() - began < 2.0,
          time.time() - began)

    root.after(3000, lambda: seen.append("late"))
    began = time.time()
    W.settled(root, 1)
    check("a long timer is the feature's own wait, and is left alone",
          "late" not in seen and time.time() - began < 1.0, time.time() - began)

    stop = threading.Event()
    threading.Thread(target=stop.wait, daemon=True).start()
    W.settled(root, 1)
    began = time.time()
    W.settled(root, 1)
    check("a thread that never ends is waited for once, not every time", time.time() - began < 0.5,
          time.time() - began)
    stop.set()

    again = []

    def ticking():
        again.append(1)
        root.after(50, ticking)

    ticking()
    began = time.time()
    W.settled(root, 1)
    check("a timer that starts itself again does not hold it up", time.time() - began < 1.0,
          time.time() - began)
    root.destroy()

print()
print("Everything passed." if not fails else "%d failure(s): %s" % (len(fails), "; ".join(fails)))
sys.exit(1 if fails else 0)
