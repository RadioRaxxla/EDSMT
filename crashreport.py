"""A crash report a commander may choose to send.

It holds the kind of fault, the lines of EDSMT it went through and the
versions - no message text, no folder names, no commander, system or key.
It is offered once for a fault, in the box that says EDSMT has stopped, and
nothing goes unless the answer is yes. No toolkit in here.
"""

import hashlib
import os
import platform
import traceback
import zipfile

import supportbundle as SB

ASKED_FILE = "crash-asked.txt"
ZIP_NAME = "EDSMT-crash.zip"
KEPT = 50


def report_text(exc, version, build=""):
    """The report for an exception: its type and frames, never its message."""
    lines = ["EDSMT %s %s" % (version, build),
             "%s %s, Python %s" % (platform.system(), platform.release(),
                                   platform.python_version()),
             "", "Fault: %s" % type(exc).__name__]
    for frame in traceback.extract_tb(exc.__traceback__):
        name = os.path.basename(frame.filename.replace("\\", "/"))
        lines.append("  %s, line %s, in %s" % (name, frame.lineno, frame.name))
        if frame.line:
            lines.append("    %s" % frame.line.strip())
    return SB.scrub("\n".join(lines) + "\n")


def signature(text):
    """One fault is one signature, whichever run it happened in."""
    body = text.split("Fault: ", 1)[-1]
    return hashlib.sha1(body.encode("utf-8")).hexdigest()[:16]


def should_ask(data_dir, sig):
    """True the first time for this fault, and remembers it was asked. False
    when it cannot be remembered, so nobody is asked twice."""
    path = os.path.join(data_dir, ASKED_FILE)
    try:
        with open(path, "r", encoding="utf-8") as handle:
            seen = handle.read().split()
    except FileNotFoundError:
        seen = []
    except (OSError, ValueError):
        return False
    if sig in seen:
        return False
    try:
        os.makedirs(data_dir, exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("\n".join((seen + [sig])[-KEPT:]) + "\n")
    except OSError:
        return False
    return True


def offer(data_dir, exc, version, build, ask, send):
    """Ask about this crash if it has not been asked about, and send the
    report on a yes. True if it went. Never raises."""
    try:
        text = report_text(exc, version, build)
        if not should_ask(data_dir, signature(text)) or not ask():
            return False
        path = os.path.join(data_dir, ZIP_NAME)
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as bundle:
            bundle.writestr("crash.txt", text)
        return bool(send(path))
    except Exception:
        return False
