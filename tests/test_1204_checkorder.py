"""The timed checks can be asked to run first; every check still runs once."""
import os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import checkorder  # noqa

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


CHECKS = [("a", "test_a.py"), ("b", "test_b.py"), ("c", os.path.join("somewhere", "test_c.py")),
          ("d", "test_d.py")]

check("nothing asked for: the order is untouched", checkorder.first(CHECKS, []) == CHECKS)
got = checkorder.first(CHECKS, ["test_d.py", "test_b.py"])
check("the ones asked for come first, in the order asked",
      [c[0] for c in got] == ["d", "b", "a", "c"], got)
check("every check still there, once", sorted(got) == sorted(CHECKS), got)
got = checkorder.first(CHECKS, ["test_c.py", "test_c.py", "test_nowhere.py"])
check("a check in another folder is found by its file name; a name twice or unknown changes nothing else",
      [c[0] for c in got] == ["c", "a", "b", "d"], got)
check("names are read from a comma list, spaces and blanks ignored",
      checkorder.names(" test_a.py, ,test_b.py,") == ["test_a.py", "test_b.py"]
      and checkorder.names("") == [] and checkorder.names(None) == [])
source = open(os.path.join(HERE, "run_all.py"), encoding="utf-8").read()
check("run_all orders its checks with it, after the machine's own checks are added",
      "checkorder.first(CHECKS" in source
      and source.index("checkorder.first(CHECKS") > source.index("EDSMT_EXTRA_CHECKS")
      and source.index("checkorder.first(CHECKS") < source.index("for label, script in CHECKS"))

# A check that failed can be run once more, alone, on a machine in use.
check("the second run is off unless asked for", not checkorder.again("") and not checkorder.again(None)
      and not checkorder.again("0") and checkorder.again("1") and checkorder.again(" Yes "))
ran = []


def run(script):
    ran.append(script)
    return (0 if script == "test_b.py" else 1), "out of " + script


still, came_good, said = checkorder.second_run([("b", "test_b.py"), ("d", "test_d.py")], run)
check("each failed check runs once more, alone, in order", ran == ["test_b.py", "test_d.py"], ran)
check("one that passes the second time is named apart, never silently",
      came_good == [("b", "test_b.py")] and still == [("d", "test_d.py")], (still, came_good))
check("what the second run printed is handed back to be shown", said ==
      [("b", "out of test_b.py"), ("d", "out of test_d.py")], said)
check("nothing failed: nothing runs", checkorder.second_run([], run) == ([], [], []) and len(ran) == 2)
check("a timed check is judged on its first run: it is never run again",
      checkorder.second_run([("speed", os.path.join("x", "perf_1204_speed.py"))], run)
      == ([("speed", os.path.join("x", "perf_1204_speed.py"))], [], []) and len(ran) == 2, ran)
check("nor is any other speed check", checkorder.second_run([("s", "test_110040_speed.py"),
      ("i", "test_1204_importspeed.py")], run)[1] == [] and len(ran) == 2, ran)
tail = source[source.index("for label, script in CHECKS"):]
check("run_all runs a failed check again only when asked, and says which ones needed it",
      "checkorder.again(os.environ.get(\"EDSMT_TESTS_AGAIN\"))" in tail
      and "checkorder.second_run(" in tail and "PASSED ONLY WHEN RUN AGAIN" in tail
      and tail.index("PASSED ONLY WHEN RUN AGAIN") < tail.index("Everything passed."))

print("FAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
