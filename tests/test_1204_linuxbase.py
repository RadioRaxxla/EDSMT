"""1.204: the Linux download is built on an older base, started once as a
check, and the guide says how to install it.

    python tests/test_1204_linuxbase.py
"""
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


def read(*parts):
    with io.open(os.path.join(REPO, *parts), encoding="utf-8") as handle:
        return handle.read()


yml = read(".github", "workflows", "build.yml")
linux = yml.split("\n  linux:\n")[1].split("\n  release:\n")[0]
check("the Linux job is not on the newest Ubuntu", "ubuntu-latest" not in linux.split("steps:")[0], linux[:80])
check("it is on Ubuntu 22.04", "runs-on: ubuntu-22.04" in linux)
start = linux.find("Start the single file once")
check("the built file is started once", start > 0 and "dist/EDSMT" in linux[start:start + 700])
check("on a virtual display, with a time limit", "xvfb-run" in linux[start:start + 700] and "timeout" in linux[start:start + 700])
check("and the build stops if it did not keep running", 'test "$code" -eq 124' in linux[start:start + 800])
check("the check comes after the build and before the pack",
      linux.find("pyinstaller build/") < start < linux.find("Pack the download"))
guide = read("docs", "GUIDE.md")
check("the guide has install steps", "tar -xzf EDSMT-linux-x86_64.tar.gz" in guide and "./EDSMT" in guide)

print("\n== the guide's Linux section, line by line ==")
section = guide.split("\n## Linux\n")[1].split("\n### Cloud gaming")[0]
flat = " ".join(section.split())
name = "EDSMT-linux-x86_64"
check("the archive the guide unpacks is the one the build makes and uploads",
      "tar -C upload -czf upload/%s.tar.gz %s" % (name, name) in linux
      and "path: upload/%s.tar.gz" % name in linux and "tar -xzf %s.tar.gz" % name in section)
check("and the folder it goes into is the one in the archive", "cd %s" % name in section)
check("the release page is named by its address",
      "https://github.com/RadioRaxxla/EDSMT/releases" in section)
check("one place says how to install it, not two",
      section.count("tar -xzf") == 1 and section.count("chmod +x") == 1)
check("Tk is in the file, so nobody is sent to install it for the download",
      "libtk8.6" not in section, "libtk8.6 is still named")
check("the one library a bare system can lack is named, with its packages",
      "libxcb.so.1" in section and "`libxcb1`" in section and "`libxcb` on Arch" in flat)
run_sh = read("RUN.sh")
for package in ("python3-venv", "python3-tk", "python3-tkinter"):
    check("RUN.sh and the guide both name %s" % package, package in run_sh and package in section)
check("the Arch package is tk in both", "pacman -S tk" in run_sh and "`tk` on Arch" in flat)
check("getting the source is a command", "git clone https://github.com/RadioRaxxla/EDSMT" in section)
check("the guide says plainly that the voice and the tones are Windows only",
      "*The voice" in section and "no sound" in flat)

print("\n== RUN.sh with two Pythons, the first without tkinter ==")
if os.name == "nt":
    print("  SKIP  RUN.sh is for Linux")
else:
    import shutil
    import subprocess
    import tempfile

    def picked(with_tk):
        """Which Python RUN.sh makes the .venv with, or its words if none."""
        folder = tempfile.mkdtemp(prefix="edsmt-runsh-")
        try:
            shutil.copy(os.path.join(REPO, "RUN.sh"), folder)
            open(os.path.join(folder, "edsmt.py"), "w", encoding="utf-8").close()
            stubs = os.path.join(folder, "bin")
            os.makedirs(stubs)
            for python in ("python3", "python3.13", "python3.12", "python3.11", "python3.10", "python"):
                path = os.path.join(stubs, python)
                with open(path, "w", encoding="utf-8") as handle:
                    handle.write('#!/bin/sh\ncase "$*" in\n'
                                 '*tkinter*) exit %d ;;\n*venv*) echo "picked %s"; exit 1 ;;\nesac\n'
                                 % (0 if python in with_tk else 1, python))
                os.chmod(path, 0o755)
            done = subprocess.run(["bash", os.path.join(folder, "RUN.sh")],
                                  env={"PATH": stubs + os.pathsep + "/usr/bin" + os.pathsep + "/bin"},
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=30)
            return done.stdout.decode("utf-8", "replace")
        finally:
            shutil.rmtree(folder, ignore_errors=True)

    check("the first is used when it has tkinter", "picked python3\n" in picked(("python3", "python3.12")))
    out = picked(("python3.12",))
    check("one that has it is used when the first has not", "picked python3.12\n" in out, out[-300:])
    out = picked(())
    check("with none, it says what to install", "tkinter is not" in out and "picked" not in out, out[-300:])

print("\n== what the packed file hands to other programs ==")
sys.path.insert(0, REPO)
import relaunch as RL  # noqa: E402

packed = {"PATH": "/usr/bin", "LD_LIBRARY_PATH": "/tmp/_MEIabc"}
RL.mend_library_path(packed, unpacked="/tmp/_MEIabc", linux=True)
check("the browser and the file manager get the system's libraries, not EDSMT's",
      packed == {"PATH": "/usr/bin"}, packed)
packed = {"LD_LIBRARY_PATH": "/tmp/_MEIabc:/opt/mine", "LD_LIBRARY_PATH_ORIG": "/opt/mine"}
RL.mend_library_path(packed, unpacked="/tmp/_MEIabc", linux=True)
check("a path of the commander's own is put back", packed == {"LD_LIBRARY_PATH": "/opt/mine"}, packed)
packed = {"LD_LIBRARY_PATH": "/opt/mine"}
RL.mend_library_path(packed, unpacked="", linux=True)
check("run from the source nothing is touched", packed == {"LD_LIBRARY_PATH": "/opt/mine"}, packed)
packed = {"LD_LIBRARY_PATH": "/tmp/_MEIabc"}
RL.mend_library_path(packed, unpacked="/tmp/_MEIabc", linux=False)
check("nor anywhere but Linux", packed == {"LD_LIBRARY_PATH": "/tmp/_MEIabc"}, packed)
app = read("edsmt.py")
main = app[app.rfind('if __name__ == "__main__":'):]
check("the app does it before anything else it starts",
      0 < main.find("RL.mend_library_path()") < main.find("tidy_after_update()"))

print("\n== the pictures ==")
spec = read("build", "EDSMT-onefile.spec")
only_linux = spec.split("if LINUX:")[1].split("\n#")[0]
check("the picture library's own helper for Tk is in the Linux file, by name: it is "
      "loaded from compiled code, where the packager does not see it",
      '"PIL._tkinter_finder"' in only_linux, only_linux)
check("the start check also reads the log for a part that was left out",
      "No module named" in linux[start:start + 1600] and "app.log" in linux[start:start + 1600]
      and "crash.log" in linux[start:start + 1600])

print("\n== no question about a voice that cannot be heard ==")
import voiceask as VQ  # noqa: E402

check("where EDSMT can speak it is asked", VQ.ask_due({}, "1.204", can_speak=True))
check("where it cannot, it is not", not VQ.ask_due({}, "1.204", can_speak=False))
check("the app says whether it can, both times it asks",
      app.count("VQ.ask_due(self.settings, APP_VERSION, CAN_SPEAK)") == 2
      and app.count("VQ.ask_due(") == 2)

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
