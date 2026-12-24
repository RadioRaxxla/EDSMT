"""1.204 (row 681): the map picture of a site circles the top patches, and follows the map's switch for them.

    python tests/test_1204_sitepicgolden.py
"""
import os
import sys
import tempfile
import types

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="edsmt-sitepic-")

import edsmt as A  # noqa: E402

FAILURES = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else "  %r" % (detail,)))
    if not ok:
        FAILURES.append(name)


def run(settings):
    seen = {}
    real_inputs, real_render, real_status = A.STR.picture_inputs, A.MI.render_map, A.MI.pillow_status
    A.STR.picture_inputs = lambda *a, **k: {"rows": [], "signal": "1", "anchor": (0.0, 0.0), "survey": None}
    A.MI.pillow_status = lambda: (True, "")

    def spy(rows, **kw):
        seen.update(kw)
        raise RuntimeError("stop here")
    A.MI.render_map = spy
    me = types.SimpleNamespace(settings=settings, store=None, golden_radius=lambda: 1250,
                               say=lambda *a, **k: None, trouble=lambda *a, **k: None)
    try:
        A.EDSMT.site_picture(me, "Ega", "Ega A 1", "1")
    finally:
        A.STR.picture_inputs, A.MI.render_map, A.MI.pillow_status = real_inputs, real_render, real_status
    return seen


check("on by default: the site picture asks for the top patches", run({}).get("golden") is True)
check("the map's patch width goes to it", run({}).get("golden_m") == 1250)
check("switch off: no top patches in the site picture", run({"map_golden": False}).get("golden") is False)

print("FAILURES: %d" % len(FAILURES))
sys.exit(1 if FAILURES else 0)
