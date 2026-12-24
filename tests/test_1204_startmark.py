"""1.204: a start, or a run, that dies without a word leaves one.

Seen once in September: the portable program closed on its first start with
no crash.log and nothing in the Windows event log. A Python error is caught
and written; a stop from underneath is not. Each run now keeps a small file
while it runs, and the next start reads any that is still there.
"""
import os
import re
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
TMP = tempfile.mkdtemp(prefix="edsmt-startmark-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
import startmark as SM

fails = 0


def check(what, ok, more=""):
    global fails
    print("  %s  %s%s" % ("PASS" if ok else "FAIL", what, "" if ok else "   <-- %s" % (more,)))
    fails += 0 if ok else 1


def old(path):
    when = time.time() - 60
    os.utime(path, (when, when))


def child(folder, body):
    code = ("import sys; sys.path.insert(0, %r)\nimport os, startmark as SM\n"
            "m = SM.StartMark(folder=%r)\nm.watch_faults()\nm.stage('loading')\n%s"
            % (ROOT, folder, body))
    done = subprocess.run([sys.executable, "-c", code], capture_output=True, timeout=60)
    for name in os.listdir(folder):
        old(os.path.join(folder, name))
    return done.returncode


with tempfile.TemporaryDirectory() as folder:
    print("A run that closes properly")
    mark = SM.StartMark(folder=folder)
    check("its file is there while it runs", os.path.isfile(mark.path))
    mark.watch_faults()
    mark.stage("loading")
    mark.close()
    check("and gone once it closes", os.listdir(folder) == [], os.listdir(folder))
    mark.stage("after")
    mark.close()
    check("closing twice, and a step after it, do no harm", os.listdir(folder) == [])

    print("A run killed before its window")
    child(folder, "m.stage('loaded, version 9.9')\nm.stage('opening the window')\nos._exit(3)")
    got = SM.leftovers(folder)
    check("one report", len(got) == 1, got)
    check("it says the window never opened", got and "stopped before its window opened" in got[0], got)
    check("every step it reached, its version among them", got and "version 9.9" in got[0]
          and got[0].rstrip().endswith("opening the window"), got)
    check("the file is gone, so it is said once", os.listdir(folder) == [] and SM.leftovers(folder) == [])
    check("the app's line names crash.log", "crash.log" in SM.line(got))

    print("A real fault underneath Python")
    code = child(folder, "m.stage(SM.OPEN)\nimport faulthandler; faulthandler._sigsegv()")
    got = SM.leftovers(folder)
    check("the program did die (%s)" % code, code != 0)
    check("reported as a fault while running", got and "on a fault while it was running" in got[0], got)
    check("with where it was", got and "Fatal Python error" in got[0] or
          got and "Windows fatal exception" in got[0], got)
    check("the app's line says a fault", "fault" in SM.line(got))

    print("Ended from outside once the window was open")
    child(folder, "m.stage(SM.OPEN)\nos._exit(1)")
    got = SM.leftovers(folder)
    check("not reported", got == [] and SM.line(got) == "", got)
    check("and its file is cleared", os.listdir(folder) == [])

    print("What is left alone")
    mark = SM.StartMark(folder=folder)
    old(mark.path)
    check("this run's own file", SM.leftovers(folder, own=mark.path) == [] and os.path.exists(mark.path))
    mark.close()
    young = SM.StartMark(folder=folder, pid=999999)
    check("another copy only just started", SM.leftovers(folder) == [] and os.path.exists(young.path))
    young.close()
    other = os.path.join(folder, "EDSMT-running-notes.txt")
    open(other, "w", encoding="utf-8").close()
    old(other)
    SM.leftovers(folder)
    check("a file that is not one of these", os.path.exists(other))
    check("a folder that is not there", SM.leftovers(os.path.join(folder, "none")) == [])
    lost = SM.StartMark(folder=os.path.join(folder, "none"))
    lost.stage("x")
    lost.watch_faults()
    lost.close()
    check("and no file at all never stops a start", lost.handle is None)

    print("Into crash.log")
    import edsmt as A
    check("importing the program begins no file", A._START is None)
    data = os.path.join(folder, "data")
    home = os.path.expanduser("~")
    check("written", A.note_ended_badly(["EDSMT stopped\n%s\n" % os.path.join(home, "x.py")], data))
    text = open(os.path.join(data, "crash.log"), encoding="utf-8").read()
    check("with the version that found it", A.APP_VERSION in text, text)
    check("and the home folder's name taken out", home not in text, text)

print("The program itself")
src = open(os.path.join(ROOT, "edsmt.py"), encoding="utf-8").read()
check("begun before the rest is loaded",
      src.index("_START = startmark.StartMark()") < src.index("import customtkinter"))
tail = src[src.index('if __name__ == "__main__":\n    if not claim'):]
check("a second copy takes its own file away", tail.index("_START.close()") < tail.index("already_running()"))
check("leftovers are read only by the one copy running",
      tail.index("claim_single_instance") < tail.index("startmark.leftovers"))
check("closed at the end and after a crash already written", tail.count("_START.close()") == 3)
for name in ("EDSMT.spec", "EDSMT-onefile.spec"):
    spec = open(os.path.join(ROOT, "build", name), encoding="utf-8").read()
    check("%s packs it" % name, re.search(r'"startmark"', spec))

print("\nFAILURES: %d" % fails)
sys.exit(1 if fails else 0)
