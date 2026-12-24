"""Every English string EDSMT shows, read from the source.

The language tables (lang/<code>.json) are keyed by these strings. Run it
to see what a table is missing:

    python3.12 tools/langharvest.py            # counts per language
    python3.12 tools/langharvest.py de         # the German gaps, one a line
    python3.12 tools/langharvest.py --list     # every harvested string
    python3.12 tools/langharvest.py --prune    # drop what the app no longer says

It reads the code without running it. A string counts as shown when it is
handed to a widget (text=, values=, label=, title=, placeholder_text=), to
a window title, a tooltip, a section heading, a message box or a status
line - directly, or through a name, a loop or a module constant that holds
it. Text built with % or format() becomes its template ("Rig %s picked
up"); an f-string becomes a {} template. Commodity names are left out: they
stay as the game shows them.
"""
import ast
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
if REPO not in sys.path:
    sys.path.insert(0, REPO)

import lang  # noqa: E402

SOURCES = ("edsmt.py", "overlay.py", "guidance.py", "welcome.py", "warp.py")
# Modules that word things for the windows and the overlay: any phrase in
# them may end up on screen, so every one is taken, except where it is
# plainly for something else (below).
WORDED = ("edsmt.py", "overlay.py", "guidance.py", "welcome.py", "warp.py",
          "bestmine.py", "board.py", "bodybook.py", "catchup.py", "chattags.py",
          "coverage.py", "crowd.py", "dropspots.py", "eddnsend.py", "farguide.py",
          "filltimer.py", "finder.py", "findground.py", "folderstats.py", "galaxy.py", "guidance.py",
          "hologram.py", "importers.py", "inputmix.py", "journalrows.py", "mapcolour.py",
          "mapkey.py", "mapremoval.py", "markerfilter.py", "materials.py", "monthbook.py",
          "outage.py", "ownfinds.py", "ownmarks.py", "packs.py", "pairing.py", "perks.py",
          "planring.py", "planview.py", "powerplay.py", "ppsearch.py", "presale.py",
          "rawstock.py", "recheck.py", "records.py", "regrowth.py", "relaunch.py", "reportflow.py",
          "rigcharge.py", "rigcount.py", "routefind.py", "voiceorders.py",
          "rhinototals.py", "rigfill.py", "rigkeys.py", "rigloads.py", "rigplan.py", "sellplan.py", "sharerules.py",
          "sessionrecover.py", "shiphold.py", "shipstops.py", "shipview.py", "sitebook.py", "sitemarks.py",
          "sitetree.py", "sitewalk.py", "sonar.py", "squadshare.py", "startbackup.py",
          "statuslines.py", "streamer.py", "survey.py", "syssecurity.py", "edsmsend.py", "tabstrip.py", "tidyfinds.py",
          "tonnesleft.py", "uichrome.py", "waypoints.py", "zone.py",
          "badges.py", "centreline.py", "daysummary.py", "folderwait.py", "freemarks.py",
          "headsetnote.py", "highgravity.py", "mapleft.py", "miningrun.py", "nowstatus.py",
          "onespot.py", "posstep.py", "radioplay.py", "redirects.py", "refcard.py",
          "rigcharge.py", "riglayout.py", "rigshot.py", "searchjob.py", "seennote.py",
          "sessioncard.py", "sessionreport.py", "sitecard.py", "systemlink.py", "tableview.py",
 "textsize.py", "tonnestable.py", "twitchlink.py", "twitchevents.py", "streamalerts.py",
          "crewcredit.py", "startmark.py", "underfire.py", "voiceask.py",
          "widefind.py", "wingmates.py", "wingtotals.py",
          "siteadd.py", "miningmissions.py", "vrscope.py")
# Calls whose words go to the log, the voice, a file or a comparison.
NOT_SHOWN_BY = {"speak", "log", "_log", "write", "print", "compile", "trace", "getattr",
                "setattr", "hasattr", "open", "encode", "sub", "match", "search", "findall",
                "startswith", "endswith", "setdefault", "pop", "strftime", "strptime",
                "execute", "attributes", "event_generate", "bind", "Thread", "note", "attr",
                "replace", "split", "rsplit", "partition", "add_argument", "environ"}
# Module constants shown on screen that no call in the window code names.
# Modules read for whole sentences only: the rest of them is file and key names.
SENTENCED = ("gamebinds.py", "gametheme.py", "x11keys.py", "supportbundle.py")
# Lines the code puts together from pieces, as they read on screen.
PHRASES = ("Rig %s down on %s (%d of %d). %s", "in %s  %d/%d t", "in %dh %02dm",
           "Mining location %s", "%d location", "%d locations", "%d system", "%d systems",
           "NEXT < %s", "NEXT > %s", "bearing %03.0f",
           "%d t free", "%d load left", "%d loads left", "%d location(s)", "%d find(s)",
           "%d depleted", "No market you have read buys it yet",
           "Where to sell has the prices known nearby.",
           "partly at the galactic average", "no market price known",
           "Turning it on also turns trace mode on, so the bundle holds what the game "
           "wrote while you mined; turning it off puts trace mode back as you had it.",
           "Never sent: %s.", "+%d more", "In the Rhino now: %s t", "Mined in %s.",
           "(tables)")
EXTRA = (("tabstrip.py", "TABS"), ("voice.py", "DETAIL_LOCKED"),
         ("supportbundle.py", "MEMBER_WORDS"), ("supportbundle.py", "NEVER_WORDS"))
# One small word on a button, which looks like a field name in the source.
WORDS = ("body", "card", "delete", "deposits", "edit", "for", "picture", "remove",
         "restore", "station", "system", "verify", "within")
WORD_OPTIONS = {"text", "values", "label", "title", "message", "detail",
                "placeholder_text"}
# Calls whose every plain argument is shown.
SHOWN_BY = {"title", "wm_title", "hud_header", "tip", "Tooltip", "say", "flash",
            "_section", "_switch", "_entry", "_choice", "_colour", "_binding",
            "showinfo", "showerror", "showwarning", "askyesno", "askokcancel",
            "askyesnocancel", "askquestion", "CTkInputDialog"}
# Names, and each language's own name, are never translated.
NEVER = {"EDSMT", "Radio Raxxla"} | set(lang.NAMES.values())
_IDENT = re.compile(r"^[a-z0-9_.\-]+$")
_SQL = re.compile(r"\b(SELECT|INSERT|UPDATE \w+ SET|DELETE FROM|WHERE|CREATE TABLE|PRAGMA)\b|</")
_KEYS = re.compile(r"^[A-Z0-9]+(\+[A-Z0-9]+)+$")
_SKIP = re.compile(r"https?://|www\.|\.(py|json|csv|png|txt|log|exe|wav|ogg)\b|^#[0-9A-Fa-f]{3,8}$"
                   r"|^<[^>]+>$|\\|^[A-Z]:/")


def read_names(root=REPO):
    """lang/names.json: what the harvest finds that is not to be translated
    - names, codes, file and field names."""
    try:
        with open(os.path.join(root, "lang", "names.json"), "r", encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, ValueError):
        return []


def prose(text):
    """Words a person reads, as opposed to a key, a path or a colour."""
    if not isinstance(text, str):
        return False
    core = text.strip()
    if not core or core in NEVER:
        return False
    core = re.sub(r"(?<=\w)\((s|es|y|ies)\)", "", core)       # "rig(s)" is not a call
    plain = lang._FIELD.sub("", core)
    if len(re.findall(r"[^\W\d_]", plain)) < 2:
        return False
    if len(re.findall(r"(?<![\w.])[A-Za-z][a-z']*(?![\w(=])", plain)) >= 6 and not _SQL.search(core):
        return True           # a sentence, whatever file it mentions
    if _IDENT.match(core) or _KEYS.match(core) or _SKIP.search(core):
        return False
    if re.search(r"[<>]\w|</|\w\(|_\w|^[-./]\w|\w=|%[YmdHMS][-/:]", core):
        return False          # markup, code, field names, date patterns
    if re.fullmatch(r"[A-Z][A-Za-z0-9]*", core) and not re.fullmatch(r"[A-Z][a-z]+", core):
        return core.isupper() and len(core) > 3    # CamelCase names, short codes
    return True


class Module:
    def __init__(self, path):
        self.path = path
        with open(path, "r", encoding="utf-8") as handle:
            self.tree = ast.parse(handle.read(), filename=path)
        self.parents = {}
        for node in ast.walk(self.tree):
            for child in ast.iter_child_nodes(node):
                self.parents[child] = node
        self.top = {}
        for node in self.tree.body:
            for target, value in _assigns(node):
                if isinstance(target, ast.Name):
                    self.top.setdefault(target.id, []).append(value)
        self.functions = {}
        for node in ast.walk(self.tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                self.functions.setdefault(node.name, []).append(node)
        self.aliases = {}
        for node in self.tree.body:
            if isinstance(node, ast.Import):
                for alias in node.names:
                    self.aliases[alias.asname or alias.name] = alias.name

    def binds(self, scope):
        """{name: [(target, value, is_loop)]} for everything bound in a function."""
        cache = self._binds = getattr(self, "_binds", {})
        if scope not in cache:
            names = {}
            for node in ast.walk(scope):
                pairs = [(t, v, False) for t, v in _assigns(node)]
                if isinstance(node, (ast.For, ast.comprehension)):
                    pairs.append((node.target, node.iter, True))
                for target, value, loop in pairs:
                    for leaf in ast.walk(target):
                        if isinstance(leaf, ast.Name):
                            names.setdefault(leaf.id, []).append((target, value, loop))
            cache[scope] = names
        return cache[scope]

    def scope(self, node):
        while node is not None and not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef,
                                                         ast.Lambda)):
            node = self.parents.get(node)
        return node


def _assigns(node):
    if isinstance(node, ast.Assign):
        for target in node.targets:
            yield target, node.value
    elif isinstance(node, (ast.AnnAssign, ast.AugAssign)) and node.value is not None:
        yield node.target, node.value


class Harvest:
    def __init__(self, root=REPO):
        self.root = root
        self.modules = {}
        self.found = {}
        self.commodities = set()
        self.seen = set()
        self.names = set(read_names(root))

    def module(self, name):
        path = os.path.join(self.root, name if name.endswith(".py") else name + ".py")
        if path not in self.modules:
            self.modules[path] = Module(path) if os.path.exists(path) else None
        return self.modules[path]

    def add(self, text, where):
        text = text.strip()      # the lookup sees to the space round a phrase
        if prose(text) and text not in self.commodities and text not in self.names:
            self.found.setdefault(text, where)

    # -- expressions --

    def collect(self, mod, expr, depth=0):
        if expr is None or depth > 6:
            return
        where = "%s:%s" % (os.path.basename(mod.path), getattr(expr, "lineno", 0))
        if isinstance(expr, ast.Constant):
            if isinstance(expr.value, str):
                self.add(expr.value, where)
        elif isinstance(expr, ast.JoinedStr):
            parts = []
            for value in expr.values:
                if isinstance(value, ast.Constant):
                    parts.append(str(value.value).replace("{", "{{").replace("}", "}}"))
                else:
                    parts.append("{}")
                    self.collect(mod, value.value, depth + 1)
            self.add("".join(parts), where)
        elif isinstance(expr, ast.BinOp) and isinstance(expr.op, ast.Mod):
            if isinstance(expr.left, ast.Constant) and isinstance(expr.left.value, str):
                self.add(expr.left.value, where)
                items = expr.right.elts if isinstance(expr.right, ast.Tuple) else [expr.right]
                for item in items:
                    self.collect(mod, item, depth + 1)
            else:
                self.collect(mod, expr.left, depth + 1)
        elif isinstance(expr, ast.BinOp) and isinstance(expr.op, ast.Add):
            pieces = _flatten_add(expr)
            if any(isinstance(p, ast.Constant) and isinstance(p.value, str) for p in pieces):
                template = []
                for piece in pieces:
                    if isinstance(piece, ast.Constant) and isinstance(piece.value, str):
                        template.append(piece.value)
                    else:
                        template.append("{}")
                        self.collect(mod, piece, depth + 1)
                joined = "".join(template)
                if all(isinstance(p, ast.Constant) for p in pieces) or not any(
                        lang.is_template(p.value) for p in pieces if isinstance(p, ast.Constant)):
                    self.add(joined, where)
            else:
                for piece in pieces:
                    self.collect(mod, piece, depth + 1)
        elif isinstance(expr, ast.Call):
            func = expr.func
            if (isinstance(func, ast.Attribute) and func.attr == "format"
                    and isinstance(func.value, ast.Constant) and isinstance(func.value.value, str)):
                self.add(func.value.value, where)
                for arg in expr.args:
                    self.collect(mod, arg, depth + 1)
            elif isinstance(func, ast.Attribute) and func.attr in ("get", "upper", "strip",
                                                                  "capitalize", "title"):
                self.collect(mod, func.value, depth + 1)
                if func.attr == "get" and len(expr.args) > 1:
                    self.collect(mod, expr.args[1], depth + 1)
            elif isinstance(func, ast.Name) and func.id in ("str", "tip", "list", "tuple"):
                for arg in expr.args[:1]:
                    self.collect(mod, arg, depth + 1)
            elif isinstance(func, ast.Attribute) and func.attr == "join":
                for arg in expr.args[:1]:
                    self.collect(mod, arg, depth + 1)
            else:
                self.returned(mod, func, depth)
        elif isinstance(expr, ast.IfExp):
            self.collect(mod, expr.body, depth + 1)
            self.collect(mod, expr.orelse, depth + 1)
        elif isinstance(expr, ast.BoolOp):
            for value in expr.values:
                self.collect(mod, value, depth + 1)
        elif isinstance(expr, (ast.List, ast.Tuple, ast.Set)):
            for item in expr.elts:
                self.collect(mod, item, depth + 1)
        elif isinstance(expr, ast.Dict):
            for key, value in zip(expr.keys, expr.values):
                if isinstance(key, ast.Constant) and isinstance(key.value, str) and " " in key.value:
                    self.collect(mod, key, depth + 1)
                self.collect(mod, value, depth + 1)
        elif isinstance(expr, (ast.ListComp, ast.GeneratorExp)):
            self.collect(mod, expr.elt, depth + 1)
            for gen in expr.generators:
                self.collect(mod, gen.iter, depth + 1)
        elif isinstance(expr, ast.Subscript):
            self.collect(mod, expr.value, depth + 1)
        elif isinstance(expr, ast.Name):
            self.resolve_name(mod, expr, depth)
        elif isinstance(expr, ast.Attribute) and isinstance(expr.value, ast.Name):
            target = mod.aliases.get(expr.value.id)
            if target:
                other = self.module(target)
                if other is not None:
                    for value in other.top.get(expr.attr, ()):
                        self.collect(other, value, depth + 1)

    def returned(self, mod, func, depth):
        """What a function hands back, when its answer is what is shown."""
        name = None
        if isinstance(func, ast.Name):
            name = func.id
        elif isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name):
            name = func.attr
            if func.value.id != "self":
                target = mod.aliases.get(func.value.id)
                mod = self.module(target) if target else None
        if mod is None or name is None:
            return
        for node in mod.functions.get(name, ()):
            if node in self.seen:
                continue
            self.seen.add(node)
            for part in ast.walk(node):
                if isinstance(part, ast.Return) and part.value is not None:
                    self.collect(mod, part.value, 1)

    def resolve_name(self, mod, name, depth):
        scope = mod.scope(name)
        hits = 0
        if scope is not None:
            for target, value, loop in mod.binds(scope).get(name.id, ()):
                hits += self._bind(mod, target, value, name.id, depth, loop=loop)
        if not hits:
            for value in mod.top.get(name.id, ()):
                self.collect(mod, value, depth + 1)

    def _bind(self, mod, target, value, wanted, depth, loop=False):
        if isinstance(target, ast.Name):
            if target.id != wanted:
                return 0
            if loop:
                if isinstance(value, (ast.List, ast.Tuple)):
                    for item in value.elts:
                        self.collect(mod, item, depth + 1)
                else:
                    self.collect(mod, value, depth + 1)
            else:
                self.collect(mod, value, depth + 1)
            return 1
        if isinstance(target, ast.Tuple):
            for index, part in enumerate(target.elts):
                if isinstance(part, ast.Name) and part.id == wanted:
                    rows = value.elts if (loop and isinstance(value, (ast.List, ast.Tuple))) else (
                        [value] if not loop else [])
                    if loop and not rows:
                        rows = self._rows(mod, value, depth)
                    for row in rows:
                        if isinstance(row, (ast.Tuple, ast.List)) and index < len(row.elts):
                            self.collect(mod, row.elts[index], depth + 1)
                    return 1
        return 0

    def _rows(self, mod, expr, depth):
        """The literal rows a loop walks, when its iterable is a name."""
        if isinstance(expr, ast.Name):
            for value in mod.top.get(expr.id, ()):
                if isinstance(value, (ast.List, ast.Tuple)):
                    return value.elts
        if isinstance(expr, ast.Attribute) and isinstance(expr.value, ast.Name):
            other = self.module(mod.aliases.get(expr.value.id, "")) if \
                mod.aliases.get(expr.value.id) else None
            if other is not None:
                for value in other.top.get(expr.attr, ()):
                    if isinstance(value, (ast.List, ast.Tuple)):
                        return value.elts
        return []

    def wide(self, mod):
        """Every phrase in a module, bar the ones plainly not for reading."""
        if mod is None:
            return
        for node in ast.walk(mod.tree):
            if isinstance(node, ast.JoinedStr):
                self.collect(mod, node, 6)
            if not isinstance(node, ast.Constant) or not isinstance(node.value, str) \
                    or not prose(node.value):
                continue
            parent = mod.parents[node]
            if isinstance(parent, (ast.Expr, ast.Compare, ast.JoinedStr, ast.Subscript,
                                   ast.FormattedValue)):
                continue
            if isinstance(parent, ast.Dict) and node in parent.keys:
                continue
            if isinstance(parent, (ast.Set, ast.List, ast.Tuple)) and isinstance(
                    mod.parents.get(parent), ast.Compare):
                continue
            if isinstance(parent, ast.Call) and isinstance(parent.func, ast.Attribute) \
                    and parent.func.attr == "get":
                continue
            if not self._for_reading(mod, node):
                continue
            self.add(node.value, "%s:%d" % (os.path.basename(mod.path), node.lineno))

    @staticmethod
    def _for_reading(mod, node):
        while node is not None and not isinstance(node, (ast.FunctionDef, ast.Module)):
            if isinstance(node, ast.Raise):
                return False
            if isinstance(node, ast.Call):
                func = node.func
                name = func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", "")
                if name in NOT_SHOWN_BY:
                    return False
            node = mod.parents.get(node)
        return True

    # -- the walk --

    def run(self):
        survey = self.module("survey")
        if survey is not None:
            for value in survey.top.get("KNOWN_COMMODITIES", ()):
                for node in ast.walk(value):
                    if isinstance(node, ast.Constant) and isinstance(node.value, str):
                        self.commodities.add(node.value)
        for name in SOURCES:
            mod = self.module(name)
            for node in ast.walk(mod.tree):
                if not isinstance(node, ast.Call):
                    continue
                for keyword in node.keywords:
                    if keyword.arg in WORD_OPTIONS:
                        self.collect(mod, keyword.value)
                func = node.func
                called = func.attr if isinstance(func, ast.Attribute) else (
                    func.id if isinstance(func, ast.Name) else "")
                if called in SHOWN_BY:
                    for arg in node.args:
                        self.collect(mod, arg)
        for name in WORDED:
            self.wide(self.module(name))
        for name in SENTENCED:
            before = set(self.found)
            self.wide(self.module(name))
            for text in set(self.found) - before:
                if len(re.findall(r"[A-Za-z]{2,}", lang._FIELD.sub("", text))) < 3:
                    del self.found[text]
        for text in WORDS:
            self.found.setdefault(text, "langharvest.py:WORDS")
        for text in PHRASES:
            self.add(text, "langharvest.py:PHRASES")
        for name, constant in EXTRA:
            mod = self.module(name)
            for value in mod.top.get(constant, ()):
                for each in value.values if isinstance(value, ast.Dict) else [value]:
                    self.collect(mod, each)
        return self.found


def _flatten_add(expr):
    if isinstance(expr, ast.BinOp) and isinstance(expr.op, ast.Add):
        return _flatten_add(expr.left) + _flatten_add(expr.right)
    return [expr]


def harvest(root=REPO):
    """{english: "file:line"} for every string the app shows."""
    return Harvest(root).run()


def gaps(code, root=REPO, folder=None):
    table = lang.read_table(code, folder)
    return sorted(k for k in harvest(root) if k not in table)


def write_table(code, table, found=None):
    """The table on disk, in the order the words are found in."""
    order = {key: n for n, key in enumerate(found or ())}
    with open(lang.table_path(code), "w", encoding="utf-8", newline="\n") as handle:
        json.dump({k: table[k] for k in sorted(table, key=lambda k: (order.get(k, 1 << 30), k))},
                  handle, ensure_ascii=False, indent=0)
        handle.write("\n")


def main(argv):
    found = harvest()
    if "--list" in argv:
        for key in sorted(found):
            print(json.dumps(key, ensure_ascii=False))
        return 0
    if "--prune" in argv:
        for code in lang.CODES[1:]:
            table = lang.read_table(code)
            kept = {k: v for k, v in table.items() if k in found and lang.fields_match(k, v)}
            write_table(code, kept, found)
            print("%s  %d taken out, %d kept" % (code, len(table) - len(kept), len(kept)))
        return 0
    if "--json" in argv:
        print(json.dumps(sorted(found), ensure_ascii=False, indent=1))
        return 0
    codes = [a for a in argv if a in lang.CODES and a != "en"]
    if codes:
        for key in gaps(codes[0]):
            print(json.dumps(key, ensure_ascii=False))
        return 0
    print("%d strings shown" % len(found))
    for code in lang.CODES[1:]:
        table = lang.read_table(code)
        have = sum(1 for k in found if k in table)
        print("%s  %d of %d  (%.1f%%)" % (code, have, len(found),
                                          100.0 * have / max(1, len(found))))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
