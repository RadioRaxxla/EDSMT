"""Report a problem / Suggest an idea (1.204).

One press makes the support bundle, puts a filled-in report on the
clipboard and opens the Discord, so every report comes with the bundle and
the facts needed to act on it. Pure logic: the window wires it up.
"""
import os
import platform

KINDS = {
    "problem": {"button": "Report a problem",
                "channel": "bug-reports",
                "title": "Problem report",
                "asks": ("What happened:", "What you expected:",
                         "What you were doing just before (steps, if you can):")},
    "idea": {"button": "Suggest an idea",
             "channel": "ideas",
             "title": "Idea",
             "asks": ("The idea:", "What it would help with:")},
}


def system_line(system=None, release=None, distro=None):
    """The system in one line: 'Windows 11', 'Linux (Fedora Linux 41)'."""
    system = system or platform.system() or "unknown"
    release = platform.release() if release is None else release
    if system == "Linux":
        if distro is None:
            try:
                distro = platform.freedesktop_os_release().get("PRETTY_NAME", "")
            except (OSError, AttributeError):
                distro = ""
        return "Linux (%s)" % distro if distro else "Linux %s" % release
    return ("%s %s" % (system, release)).strip()


def report_text(kind, version, build, bundle_path, system=None):
    """The report to paste, with the blanks to fill and the facts filled in."""
    spec = KINDS[kind]
    lines = ["**EDSMT %s**" % spec["title"], ""]
    for ask in spec["asks"]:
        lines += [ask, "", ""]
    lines += ["Version: %s (%s)" % (version, build or "unknown build"),
              "System: %s" % (system or system_line())]
    if bundle_path:
        lines.append("Support bundle attached: %s" % os.path.basename(bundle_path))
    else:
        lines.append("Support bundle: could not be made - please say so")
    return "\n".join(lines).rstrip() + "\n"


def status_words(kind, bundle_path):
    """What the status line says after the press."""
    spec = KINDS[kind]
    if not bundle_path:
        return ("Report copied. The support bundle could not be made - paste "
                "the report in #%s on the Discord and say so." % spec["channel"])
    return ("Report copied and the support bundle's folder opened. Nothing "
            "has been sent: paste the report in #%s on the Discord and "
            "attach %s."
            % (spec["channel"], os.path.basename(bundle_path)))
