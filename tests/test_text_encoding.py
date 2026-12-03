"""A text file is opened with its encoding named.

A build stopped on 3 December 2026 because a check read a source file with
open(path).read(). With no encoding named, Python reads a text file in the
system's own code page - cp1252 on Windows - and the first byte that page
has no letter for stops it with UnicodeDecodeError. The same line passes on
Linux, where the default is UTF-8, so the fault only ever shows on the
commander's own PC.

The rule: every open() of a text file, in the app, the build scripts and the
tests, names its encoding. A file opened in binary ("rb", "wb") has none to
name. This reads every Python file in the project and fails on any that
breaks the rule, so the next one is caught here and not by a build.

    python tests/test_text_encoding.py
"""
import ast
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
# Not this project's own code: other people's libraries in a virtual
# environment (any folder whose name starts with a dot), and what a build
# leaves behind.
SKIP_FOLDERS = {"__pycache__", "dist", "old", "node_modules", "upload", "work",
                "site-packages", "venv"}
# open() as these modules have it takes an encoding too.
OWNERS = {"io", "codecs", "builtins"}


def unnamed_in(source, name="<text>"):
    """The line numbers in `source` where a text file is opened and no
    encoding is named."""
    try:
        tree = ast.parse(source, name)
    except SyntaxError:
        return []
    lines = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        if isinstance(func, ast.Name):
            called = func.id
        elif isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name) and func.value.id in OWNERS:
            called = func.attr
        else:
            continue
        if called != "open":
            continue
        keywords = {kw.arg for kw in node.keywords}
        if "encoding" in keywords or None in keywords or len(node.args) >= 4:
            continue
        mode = node.args[1] if len(node.args) >= 2 else None
        for kw in node.keywords:
            if kw.arg == "mode":
                mode = kw.value
        if mode is not None and not (isinstance(mode, ast.Constant) and isinstance(mode.value, str)):
            continue    # a mode worked out as it runs: it cannot be read here
        if mode is not None and "b" in mode.value:
            continue
        lines.append(node.lineno)
    return sorted(lines)


def unnamed(root):
    """["path:line", ...] under `root`."""
    found = []
    for folder, folders, files in os.walk(root):
        folders[:] = sorted(f for f in folders if f not in SKIP_FOLDERS and not f.startswith("."))
        for name in sorted(files):
            if not name.endswith(".py"):
                continue
            path = os.path.join(folder, name)
            with open(path, encoding="utf-8", errors="replace") as handle:
                source = handle.read()
            found.extend("%s:%d" % (os.path.relpath(path, root).replace(os.sep, "/"), line)
                         for line in unnamed_in(source, path))
    return found


def main():
    fails = []

    def check(label, cond, extra=""):
        print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
        if not cond:
            fails.append(label)

    print("== the reader knows a text open from a binary one ==")
    bad = (
        'open(path).read()',
        'open(path, "r")',
        'open(path, "w").close()',
        'with open(os.path.join(a, b), "a") as fh:\n    pass',
        'json.load(open(path))',
        'open(path, mode="w")',
        'io.open(path)',
        'x = [open(\n    path,\n    "w")]',
    )
    good = (
        'open(path, encoding="utf-8").read()',
        'open(path, "w", encoding="utf-8", newline="")',
        'open(path, "rb").read()',
        'open(path, "wb")',
        'open(path, mode="ab")',
        'open(path, "r", -1, "utf-8")',
        'open(path, **how)',
        'open(path, mode)',
        'webbrowser.open(url)',
        'self.open(path)',
        'os.open(path, os.O_RDONLY)',
        'tarfile.open(path)',
        'opener.open(request)',
    )
    for source in bad:
        check("caught: %s" % " ".join(source.split()), unnamed_in(source) != [], source)
    for source in good:
        check("left alone: %s" % source, unnamed_in(source) == [], unnamed_in(source))
    check("it says which line", unnamed_in('a = 1\nb = open(p).read()\n') == [2])
    check("a file that is not Python does not stop it", unnamed_in("def (:") == [])

    print("== other people's code is not this project's ==")
    import tempfile
    probe = tempfile.mkdtemp(prefix="edsmt-textopen-")
    for folder, name in ((".venv/Lib/site-packages/lib", "theirs.py"), (".venv-build/Lib", "theirs.py"),
                         ("dist/EDSMT/_internal", "theirs.py"), ("pkg", "ours.py")):
        os.makedirs(os.path.join(probe, *folder.split("/")), exist_ok=True)
        with open(os.path.join(probe, *folder.split("/"), name), "w", encoding="utf-8") as handle:
            handle.write("x = open(p).read()\n")
    check("a virtual environment and a build's output are not read, the project's own folders are",
          unnamed(probe) == ["pkg/ours.py:1"], unnamed(probe))

    print("== this project ==")
    found = unnamed(REPO)
    check("every text file opened here names its encoding", not found,
          "%d: %s" % (len(found), ", ".join(found[:12])))

    print("\n%d failure(s)" % len(fails) if fails else "\nFAILURES: 0")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
