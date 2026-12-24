"""1.204: a time budget is enforced where the machine's speed is known, and
only printed on a shared machine; the exact checks are enforced everywhere."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import budgets  # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else "   <-- %s" % (extra,)))
    if not cond:
        fails.append(label)


print("== which machine ==")
check("a shared runner is a shared machine", budgets.shared_machine({"GITHUB_ACTIONS": "true"}))
check("a computer of one's own is not", not budgets.shared_machine({}))
check("nor is one where the name is set to something else", not budgets.shared_machine({"GITHUB_ACTIONS": "false"}))

print("== within a budget ==")
check("under it is within", budgets.within(2.0, 3.0))
check("on it is within", budgets.within(3.0, 3.0))
check("over it is not", not budgets.within(3.01, 3.0))
check("a step that was never timed is not", not budgets.within(None, 3.0))

print("== the speed check uses them ==")
here = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(here, "perf_1204_speed.py"), encoding="utf-8") as handle:
    text = handle.read()
check("it asks which machine it is on", "budgets.shared_machine(os.environ)" in text)
check("and judges a timing with the same rule", "budgets.within(took, seconds)" in text)
check("the exact checks are not behind that question", text.count("SHARED") <= 4, text.count("SHARED"))

print("FAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
