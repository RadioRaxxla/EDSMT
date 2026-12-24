"""1.204 (row 692): the windows are built part by part.

Settings, Find and Earnings were each made by one very long constructor. Each
is now a short list of parts with a name and a line saying what the part is.
This keeps them that way: a budget on the length of every constructor, and on
every part.

    python tests/test_1204_constructors.py
"""
import ast
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHORT = 40          # lines, the three that were cut
PART = 220          # lines, any one part of them
LONGEST = 300       # lines, any other constructor

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else "   <-- %s" % (extra,)))
    if not cond:
        fails.append(label)


def length(node):
    return node.end_lineno - node.lineno + 1


with open(os.path.join(REPO, "edsmt.py"), encoding="utf-8") as handle:
    tree = ast.parse(handle.read())
classes = {n.name: {f.name: f for f in n.body if isinstance(f, ast.FunctionDef)}
           for n in tree.body if isinstance(n, ast.ClassDef)}

for name in ("SettingsWindow", "FindWindow", "EarningsWindow"):
    methods = classes[name]
    init = methods["__init__"]
    check("%s: its constructor is short" % name, length(init) <= SHORT, length(init))
    called = [n.func.attr for n in ast.walk(init) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
              and getattr(n.func.value, "id", "") == "self" and n.func.attr.startswith(("_build_", "_init_"))]
    check("%s: it is a list of parts, each made once" % name, len(called) >= 5 and len(called) == len(set(called)),
          called)
    long = ["%s %d" % (p, length(methods[p])) for p in called if p in methods and length(methods[p]) > PART]
    check("%s: no part has grown too long" % name, not long, long)
    bare = [p for p in called if p in methods and not ast.get_docstring(methods[p])]
    check("%s: every part says what it is" % name, not bare, bare)

long = ["%s %d" % (c, length(m["__init__"])) for c, m in classes.items()
        if "__init__" in m and length(m["__init__"]) > LONGEST]
check("no other constructor has grown past %d lines" % LONGEST, not long, long)

print()
print("Everything passed." if not fails else "%d failure(s): %s" % (len(fails), "; ".join(fails)))
sys.exit(1 if fails else 0)
