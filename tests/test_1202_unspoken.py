"""1.202: three Basic lines that were recorded and never said.

none_in_range, deploy_clear and bodies_ranked were recorded in all four
voices and no moment in the app said them. Each is now said once, at the
moment the app already puts in words:

  none_in_range  - nothing known within reach of the body you are on (the
                   dim line, once for each body)
  deploy_clear   - out of glide and under 30 m in the ship, once for each
                   descent
  bodies_ranked  - Where to land has its list, once for each window

They go through the one speaking path, so Voice Mode off, the Short and
Chatty choice and a voice with no recording all apply as for the others.

    xvfb-run -a -s "-screen 0 1920x1200x24" python3.12 tests/test_1202_unspoken.py
"""
import faulthandler
import io
import os
import sys
import tempfile

faulthandler.dump_traceback_later(300, exit=True)
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-unspoken1203-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["XDG_DATA_HOME"] = os.path.join(TMP, "xdg")
os.environ["HOME"] = TMP

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else "   <-- %s" % (extra,)))
    if not cond:
        fails.append(label)


try:
    import edsmt as A
    import voice as VO
except Exception as exc:   # noqa: BLE001
    print("  FAIL  the app did not load: %s" % exc)
    sys.exit(1)


class Thing:
    def __init__(self, **kw):
        self.__dict__.update(kw)


def new_app():
    app = A.EDSMT.__new__(A.EDSMT)
    app.settings = dict(A.DEFAULT_SETTINGS)
    app.heard, app.lines = [], []
    app.speak = lambda line_id, **kw: app.heard.append(line_id) or True
    app.say = lambda text, *a, **kw: app.lines.append(text)
    app.here = lambda: ("Ega", "Ega 1")
    app.community = None
    app.shared = {}
    return app


print("== the lines exist in every voice ==")
for line in ("none_in_range", "deploy_clear", "bodies_ranked"):
    for theme in VO.THEME_KEYS if hasattr(VO, "THEME_KEYS") else ():
        check("%s has words in %s" % (line, theme), bool(VO.line_text(line, theme)), theme)

print("== none_in_range: nothing within reach ==")
app = new_app()
state = Thing(altitude=None, mining_signals=lambda: 0)
check("said with the dim line", app.zone_quiet(state, "Ega", "Ega 1") is True
      and app.heard == ["none_in_range"] and len(app.lines) == 1, (app.heard, app.lines))
app.zone_quiet(state, "Ega", "Ega 1")
check("not said twice for one body", app.heard == ["none_in_range"], app.heard)
app.zone_quiet(state, "Ega", "Ega 2")
check("said again on another body", app.heard == ["none_in_range"] * 2, app.heard)

print("== deploy_clear: low enough in the ship ==")


def game(altitude, gliding=False, in_srv=False):
    return Thing(altitude=altitude, gliding=gliding, in_srv=in_srv)


app = new_app()
app.follow_deploy(game(12.0))
check("the app started on the ground: nothing said", app.heard == [], app.heard)
app.follow_deploy(game(4000.0, gliding=True))
app.follow_deploy(game(900.0, gliding=True))
check("still gliding or high: nothing said", app.heard == [], app.heard)
app.follow_deploy(game(25.0, gliding=False))
check("out of glide and under 30 m: said", app.heard == ["deploy_clear"], app.heard)
for height in (20.0, 10.0, 0.0):
    app.follow_deploy(game(height))
check("not said again while you stay low", app.heard == ["deploy_clear"], app.heard)
app.follow_deploy(game(200.0))
app.follow_deploy(game(15.0))
check("said again after climbing away and coming down", app.heard == ["deploy_clear"] * 2, app.heard)
app = new_app()
app.follow_deploy(game(500.0, gliding=True))
app.follow_deploy(game(10.0, in_srv=True))
check("already in the Rhino: nothing said", app.heard == [], app.heard)
app.follow_deploy(game(10.0))
check("and the descent is not carried over", app.heard == [], app.heard)
app.follow_deploy(game(None))
check("no altitude: nothing said", app.heard == [], app.heard)

print("== bodies_ranked: Where to land has its list ==")
app = new_app()
shown = []
table = Thing(show=lambda *a, **kw: shown.append(a), show_empty=lambda text: shown.append(text))
rows = [{"tier": 0, "short": "Ega 1", "note": "x"}]
app.land_signature = lambda system: ("sig",)
app.land_rows = lambda system, landable_only=True: list(rows)
window = Thing(table=table, app=app, _system=lambda: "Ega", _shown_for=None,
               show_all=Thing(get=lambda: False), _best=lambda *a: None,
               _carrying=lambda: [], _summarise=lambda system: None,
               _sorted=lambda r: r, _own=lambda r, system="": r, _land_row=None, _buttons=None,
               _sort_column=0, _sort_reverse=False, sort_by=None,
               _advice=lambda system: "none", say=lambda *a, **kw: None)
A.LandWindow._paint(window)
check("the list drawn: said", app.heard == ["bodies_ranked"] and len(shown) == 1, (app.heard, shown))
A.LandWindow._paint(window)
A.LandWindow._paint(window)
check("redrawn as the system is scanned: not said again", app.heard == ["bodies_ranked"], app.heard)
app = new_app()
app.land_signature = lambda system: ("sig",)
app.land_rows = lambda system, landable_only=True: []
window.app = app
window._ranked_said = False
A.LandWindow._paint(window)
check("an empty list is not ranked: nothing said", app.heard == [], app.heard)

print("== wired ==")
with io.open(os.path.join(REPO, "edsmt.py"), encoding="utf-8") as handle:
    code = handle.read()
check("the app follows the descent", "self.follow_deploy(state)" in code)
check("this file is in the list", "test_1202_unspoken.py" in io.open(
    os.path.join(REPO, "tests", "run_all.py"), encoding="utf-8").read())

print()
print("FAILURES: %d" % len(fails))
for label in fails:
    print("  - " + label)
sys.exit(1 if fails else 0)
