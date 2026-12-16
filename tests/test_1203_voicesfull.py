"""1.203: the Ship computer, the Flight controller and Radio Raxxla on-air as
full as Celestia.

Asked on 9 Dec 2026: "We need Celestia and the others to be full like
celestia". Each of the three now has, in its supporter pack, later takes of
its lines, Chatty takes, Short answers, and its own reminders, reactions and
asides. Until 1.203 the app knew the words and the Chatty takes of
Celestia's alone, and gave the reminders, reactions and asides to her alone.

Here: every voice's Chatty takes are picked with Chatty; What did it say?
shows the words of the take that played; Short gives a voice's short answer;
a recorded voice says its own reminders, reactions and asides with the packs;
the Windows voice reads none of them; and a voice that will not say the Rhino
is full in its own words never has the plain line held back for it (in 1.202
a Celestia on Chatty without the packs heard neither).

    python tests/test_1203_voicesfull.py
"""
import os
import random
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
_DATA = tempfile.mkdtemp(prefix="edsmt-1203-voices-")
os.environ["EDSMT_BACKUP_DIR"] = os.path.join(_DATA, "backup")
os.environ["EDSMT_DOCUMENTS_DIR"] = os.path.join(_DATA, "docs")
# Never the real data folder: the app is loaded below (Windows, then Linux).
os.environ["LOCALAPPDATA"] = os.path.join(_DATA, "appdata")
os.environ["XDG_DATA_HOME"] = os.path.join(_DATA, "xdg")
import voice as VO          # noqa: E402
import voicewords as VW     # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else "   <-- %s" % (extra,)))
    if not cond:
        fails.append(label)


THREE = ("ship_computer", "flight_controller", "on_air")

print("== the words of each voice's recordings ==")
check("the three voices' words are there", sorted(VW.WORDS) == sorted(THREE), sorted(VW.WORDS))
for theme in THREE:
    words = VW.WORDS[theme]
    chatty = [f for f in words if f.startswith("chatty/")]
    short = [f for f in words if f.startswith("short/")]
    check("%s: Chatty takes, Short answers, later takes and its own lines" % theme,
          len(chatty) > 40 and len(short) > 30 and any("_2.wav" in f and "/" not in f for f in words)
          and any(f.startswith("react_") for f in words), (len(chatty), len(short)))
    unknown = [f for f in words if os.path.basename(f).split("-")[0].split(".")[0].rstrip("_0123456789")
               not in VO.LINES and f[:-4].split("/")[-1].split("-")[0] not in VO.EXTRA
               and not any(f.split("/")[-1].startswith(i + "_") for i in VO.LINES)]
    check("%s: every file is a line the app has" % theme, not unknown, unknown[:5])
    check("%s: no line he threw out" % theme,
          not [f for f in words if "lore_radio_humming" in f], "lore_radio_humming")

SC = "ship_computer"
w = VW.WORDS[SC]
print("== Chatty: a voice's own takes ==")
check("backup_done has a Normal line and two Chatty takes in the Ship computer",
      VO.take_count("backup_done", SC) == 3, VO.take_count("backup_done", SC))
check("a line with no Chatty take is one take", VO.take_count("rigs_down_none", SC) in (0, 1)
      and VO.take_count("online", "windows") == 1, VO.take_count("online", "windows"))
check("Chatty take 2 has the words recorded", VO.script("backup_done", SC, "chatty", 2) == w["chatty/backup_done-2.wav"],
      VO.script("backup_done", SC, "chatty", 2))
check("take 1 is the Basic line", VO.script("backup_done", SC, "chatty", 1) == VO.LINES["backup_done"][SC])
check("Celestia's takes as before", VO.take_count("react_mining_body", "celestia") == 5)
speaker = VO.Speaker.__new__(VO.Speaker)
speaker._last_take, speaker._random = {}, random.Random(7)
picks = {speaker.pick_take("backup_done", SC, "chatty") for _ in range(30)}
check("with Chatty the Ship computer's takes are picked", picks == {1, 2, 3}, picks)
picks = {speaker.pick_take("backup_done", SC, "normal") for _ in range(10)}
check("with Normal, take 1 only", picks == {1}, picks)

print("== Short ==")
check("a voice's short answer", VO.script("arrived", SC, "short") == w["short/arrived.wav"],
      VO.script("arrived", SC, "short"))
check("Normal is the Basic line", VO.script("arrived", SC, "normal") == VO.LINES["arrived"][SC])
check("a line with no short answer gives its Normal words", VO.script("online", SC, "short")
      == (w.get("short/online.wav") or VO.LINES["online"][SC]))

print("== What did it say? shows the take that played ==")
later = next(f for f in sorted(w) if "/" not in f and f.endswith("_2.wav"))
check("a later take: its own words", VO.take_words(os.path.join("x", later), SC) == VO._plain(w[later]),
      VO.take_words(later, SC))
check("a sealed Chatty take: its own words",
      VO.take_words(os.path.join("x", "chatty", "backup_done-2.wav.rrv"), SC) == w["chatty/backup_done-2.wav"])
check("a first recording: nothing listed (its line's words are used)", VO.take_words("backup_done.wav", SC) == "")
check("another voice's words are never used", VO.take_words("chatty/backup_done-2.wav", "flight_controller")
      == VW.WORDS["flight_controller"]["chatty/backup_done-2.wav"]
      and VW.WORDS["flight_controller"]["chatty/backup_done-2.wav"] != w["chatty/backup_done-2.wav"])

print("== its own reminders, reactions and asides ==")
check("a reaction in the Ship computer's words", VO.script("react_jump", SC) == w["react_jump.wav"],
      VO.script("react_jump", SC))
check("its Chatty takes too", VO.take_count("react_jump", SC) == 1 + sum(
    1 for f in w if f.startswith("chatty/react_jump-")))
check("the Windows voice reads none of them", VO.line_text("react_jump", "windows") == ""
      and VO.line_text("hint_deploy_srv", "windows") == "" and VO.line_text("lore_void", "windows") == "")
check("the Windows voice still reads the Basic lines", VO.line_text("online", "windows") == VO.LINES["online"]["windows"])
check("which voices say their own: every recorded one, not Windows'",
      [t for t in VO.THEME_KEYS if VO.has_extras(t)] == ["celestia", "ship_computer", "flight_controller", "on_air"])

print("== an aside is one the voice has ==")
import voicecues as VC   # noqa: E402
cues = VC.Cues()
cues._random = random.Random(3)
mine = set(VC.LORE[:3])
picked = set()
t0 = 1793860000.0
for n in range(12):
    now = t0 + n * (VC.LORE_EVERY_S + VC.LORE_IDLE_S + 1)
    cues.last_activity = now - VC.LORE_IDLE_S - 1
    line = cues.due(now, hints=False, chatty=True, has=lambda i: i in mine)
    picked.add(line)
check("only the asides the voice has recorded are picked", picked <= mine and len(picked) >= 2, picked)
cues = VC.Cues()
cues.last_activity = t0 - VC.LORE_IDLE_S - 1
check("a voice with none: nothing, and no aside slot used up",
      cues.due(t0, hints=False, chatty=True, has=lambda i: False) == "" and cues.last_own is None)

print("== the Rhino full, said once by somebody ==")
folder = tempfile.mkdtemp(prefix="edsmt-1203-full-")
try:
    check("Celestia, Chatty, her reaction on disk: she says it",
          VO.says_rhino_full("celestia", "chatty", []) is False)
    os.makedirs(os.path.join(folder, "voice", SC))
    with open(os.path.join(folder, "voice", SC, "react_hold_full.wav"), "wb") as handle:
        handle.write(b"RIFF")
    check("the Ship computer, Chatty, its reaction there: it says it itself",
          VO.says_rhino_full(SC, "chatty", [folder]) is True)
    check("Normal: the plain line", VO.says_rhino_full(SC, "normal", [folder]) is False)
    check("the reaction not there (no packs): the plain line, never nothing",
          VO.says_rhino_full("celestia", "chatty", [folder]) is False and VO.says_rhino_full(SC, "chatty", []) is False)
    check("the Windows voice: the plain line", VO.says_rhino_full("windows", "chatty", [folder]) is False)
finally:
    shutil.rmtree(folder, ignore_errors=True)

print("== in the app ==")
try:
    import edsmt as A
except Exception as exc:   # noqa: BLE001 - a missing display is reported, not raised
    A = None
    print("  SKIP  the app did not load: %s" % exc)
if A is not None:
    import inspect
    src = inspect.getsource(A.EDSMT.follow_cues)
    check("reminders, reactions and asides go to every recorded voice with the packs",
          "VO.has_extras(" in src and '!= "celestia"' not in src, src[:200])
    check("an aside is picked from those the voice has recorded", "has=" in src and "VO.recording(" in src)
    src = inspect.getsource(A.EDSMT.fill_cues)
    check("the Rhino full is held back only for a voice that will say it itself",
          "VO.says_rhino_full(" in src and "packs_allowed()" in src, src[:200])

    class Thing:
        def __init__(self, **kw):
            self.__dict__.update(kw)

    def new_app(theme, detail, allowed, folders):
        app = A.EDSMT.__new__(A.EDSMT)
        app.settings = dict(A.DEFAULT_SETTINGS)
        app.settings.update(voice_mode=True, voice_theme=theme, voice_detail=detail)
        app.heard = []
        app.speak = lambda line_id, **kw: app.heard.append(line_id) or True
        app.packs_allowed = lambda: allowed
        app.watcher = Thing(in_srv=True, srv_total=72)
        app.ship_card = lambda: None
        app.earnings = Thing(rhino=None)
        app._test_folders = folders
        return app

    folder = tempfile.mkdtemp(prefix="edsmt-1203-app-")
    real = A.voice_folders
    try:
        os.makedirs(os.path.join(folder, "voice", "celestia"))
        with open(os.path.join(folder, "voice", "celestia", "react_hold_full.wav"), "wb") as handle:
            handle.write(b"RIFF")
        A.voice_folders = lambda packs=False: [folder] if packs else []
        app = new_app("celestia", "chatty", False, [])
        check("Celestia, Chatty, no packs: the Rhino full is said (1.202 said nothing)",
              app.fill_cues(now=1000.0) == ["hold_full"], app.heard)
        app = new_app("celestia", "chatty", True, [folder])
        check("Celestia, Chatty, with her pack: her own reaction says it, not twice",
              app.fill_cues(now=1000.0) == [], app.heard)
        app = new_app("ship_computer", "chatty", True, [folder])
        check("the Ship computer, Chatty, its reaction not there: the plain line",
              app.fill_cues(now=1000.0) == ["hold_full"], app.heard)
    finally:
        A.voice_folders = real
        shutil.rmtree(folder, ignore_errors=True)

shutil.rmtree(_DATA, ignore_errors=True)
print()
print("FAILURES:", len(fails))
for f in fails:
    print("  -", f)
sys.exit(1 if fails else 0)
