"""1.204: features nobody has tried in play are marked Beta.

1.204 goes out before anyone has played with it. Each feature that has passed
its checks but has not been tried in the game carries the word Beta: on one
label in the app, on its lines in the patch notes, and in the guide under
"Beta features". This holds the three to one list, beta.py, and looks at the
windows and menus as they are built, not at the source.

    python tests/test_1204_beta.py
"""
import ast
import glob
import json
import os
import re
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-beta-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP
os.environ.setdefault("EDSMT_BACKUP_DIR", os.path.join(TMP, "backups"))
os.environ.setdefault("EDSMT_DOCUMENTS_DIR", os.path.join(TMP, "documents"))

sys.path.insert(0, HERE)
from waitlib import settled   # noqa: E402

import beta as B              # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


def read(*parts):
    with open(os.path.join(REPO, *parts), encoding="utf-8") as handle:
        return handle.read()


# Where each feature's mark is shown, and the label that carries it. None:
# the feature has no label of its own, so the patch notes and the guide
# carry the mark.
SETTINGS, HELP, MAP_MENU, FIND, EARNINGS, MAIN = "Settings", "Help", "map menu", "Find", "Earnings", "main"
SHOWN = {
    "spoken_orders": (SETTINGS, "Spoken orders"),
    "deck_buttons": (SETTINGS, "Stream Deck buttons"),
    "key_deposit_out": (SETTINGS, "The deposit under me is worked out"),
    "key_worked_out": (SETTINGS, "Report this signal as worked out"),
    "key_seen": (SETTINGS, "Note the scanned commodity as seen here (no deposit)"),
    "edsm": (SETTINGS, "EDSM"),
    "twitch": (SETTINGS, "Twitch"),
    "streaming": (SETTINGS, "Streaming"),
    "discord": (SETTINGS, "Type /edsmt link in the Radio Raxxla Discord and put the code here. "
                          "Good and Bad under a find there then count as your marks."),
    "webhook_worked": (SETTINGS, "Worked out"),
    "webhook_daily": (SETTINGS, "Daily summary"),
    "badges": (SETTINGS, "Send my badges to my member page"),
    "vr_scope": (SETTINGS, "In a headset"),
    "headset_notes": (SETTINGS, "Send what is flashed to a VR headset overlay on this PC"),
    "many_systems": (FIND, "Look"),
    "mining_run": (EARNINGS, "Mining run"),
    "mining_missions": (EARNINGS, "Mining missions"),
    "rig_recharge": (SETTINGS, "Say when a rig probably needs recharging"),
    "rig_less": (SETTINGS, "Say when your rigs on a deposit give less each time"),
    "rigs_left": None,
    "rig_gone": None,
    "regrowth": None,
    "under_fire": None,
    "ship_pips": None,
    "scanner_swept": (SETTINGS, "Count ground as swept"),
    "bearing": (MAIN, "Signal from a bearing..."),
    "rig_picture": (HELP, "Rig planner from a picture"),
    "ship_down": (MAP_MENU, "Where to set the ship down for this site"),
    "ship_stops": (HELP, "Where to land to scan a whole location"),
    "map_turn": (SETTINGS, "Turn the map with me: the way I face is at the top"),
    "map_hold": (SETTINGS, "Hold the map still on the signal: the marker moves, not the map"),
    "centre_line": (SETTINGS, "Centre line over the game, with the turn to your target"),
    "ref_card": (SETTINGS, "Box: REFERENCE - rigs in a fixed order, top patches, minerals here"),
    "step_aside": (SETTINGS, "Hide the boxes while a map or a panel is open in the game"),
    "refine_auto": (SETTINGS, "Mark the refine spot without asking (when nothing is marked there)"),
    "radio": (HELP, "Radio Raxxla - play or stop"),
    "music": (SETTINGS, "Note the game's music states - for support"),
    "wing": (SETTINGS, "Wing link"),
    "text_size": (SETTINGS, "Text size in EDSMT"),
    "languages": (SETTINGS, "Language"),
}

# The bold title of each line in the 1.204 patch notes that belongs to it.
NOTES = {
    "spoken_orders": ["Spoken orders."],
    "deck_buttons": ["Stream Deck buttons.", "A ready-made Stream Deck profile."],
    "key_deposit_out": ["One key for a worked-out deposit."],
    "key_worked_out": ['A key for "worked out", and a greeting for supporters.'],
    "key_seen": ["Note a material you saw, without saving a deposit."],
    "edsm": ["Your flight log to EDSM."],
    "twitch": ["Twitch alerts on your stream.", "Crew credit for streamers.",
               "Twitch, for streamers.", "Channel point rewards."],
    "streaming": ["Three all-in-one pages for OBS.", "The overlay itself as one OBS source.",
                  "A session goal bar for OBS.", "Stream from a second PC.",
                  "A second screen for a phone or tablet.", "The hologram on the second screen."],
    "discord": ["EDSMT answers in the Radio Raxxla Discord.",
                "Finds for Powerplay, posted before the tick."],
    "webhook_worked": ["Tell your Discord when a find is worked out."],
    "webhook_daily": ["A daily summary for your Discord."],
    "badges": ["Badges, if you switch them on."],
    "vr_scope": ["The boxes in your headset."],
    "headset_notes": ["Notes in a VR headset."],
    "many_systems": ["Find has a Many systems search.", "Where to mine along a route."],
    "mining_run": ["Mining run: profit or merits, and where to sell."],
    "mining_missions": ["Mining missions: the tonnes still to mine."],
    "rig_recharge": ["A rig that has probably filled is said to need recharging."],
    "rig_less": ["A deposit that gives less each time."],
    "rigs_left": ["Rigs left to place."],
    "rig_gone": ["One press for a destroyed rig.",
                 "The map says when the rig rings are too small to see."],
    "regrowth": ["Regrowth from your own records.", "Your regrowth records give a range."],
    "under_fire": ["A word when you return to where you were shot at."],
    "ship_pips": ["A reminder about the ship's pips."],
    "scanner_swept": ["A survey can count only the ground your scanner swept."],
    "bearing": ["A signal's centre from a bearing."],
    "rig_picture": ["Plan rigs from a picture.", "A picture plan becomes pins.",
                    "Keep-out shapes, corners and notes in the picture planner."],
    "ship_down": ["Where to set the ship down."],
    "ship_stops": ["Where to land to scan a whole location."],
    "map_turn": ["A map that turns with you."],
    "map_hold": ["Hold the map still on the signal."],
    "centre_line": ["A thin centre line over the game."],
    "ref_card": ["A reference card over the game."],
    "step_aside": ["The overlay steps aside for maps and panels."],
    "refine_auto": ["Mark the refine spot without asking."],
    "radio": ["A Radio Raxxla player."],
    "music": ["Music states, for support."],
    "wing": ["What the wing mined together.", "A wingmate's survey centre and border.",
             "The wing's swept ground is kept."],
    "text_size": ["An Accessibility tab in Settings, and bigger text everywhere.",
                  "One size for all the boxes over the game."],
    "languages": ["EDSMT in German, French, Spanish and Russian."],
}

MARKED = B.JOIN + B.MARK

print("-- the list and the mark --")
check("every entry has a key and a plain name",
      all(isinstance(key, str) and key and isinstance(name, str) and name for key, name in B.BETA))
check("no key twice, no name twice",
      len(set(B.KEYS)) == len(B.BETA) and len(set(B.NAMES.values())) == len(B.BETA))
check("the check knows where every entry is shown", list(SHOWN) == list(B.KEYS),
      sorted(set(SHOWN) ^ set(B.KEYS)))
check("and which patch notes are its own", list(NOTES) == list(B.KEYS), sorted(set(NOTES) ^ set(B.KEYS)))
check("is_beta: on the list, and not", B.is_beta("spoken_orders") and not B.is_beta("map_trail")
      and not B.is_beta("") and not B.is_beta(None))
check("the mark goes on the end", B.tag("Spoken orders") == "Spoken orders · Beta")
check("and never twice", B.tag(B.tag("Spoken orders")) == "Spoken orders · Beta"
      and B.tag("Beta") == "Beta · Beta" and B.tag(B.tag("Beta")) == "Beta · Beta")
check("no name on the list says Beta itself", not any("beta" in name.lower() for name in B.NAMES.values()))

print("-- the patch notes --")
notes = read("CHANGELOG.md")
this = notes.split("\n## 1.204\n", 1)[1].split("\n## 1.203\n", 1)[0]
intro = this.split("\n### ", 1)[0]
check("the top of 1.204 says what Beta means, and where the list is",
      "**Beta**" in intro and "not yet been tried" in " ".join(intro.split())
      and '"Beta features"' in intro and "Report a problem" in intro, intro)
bullets = re.findall(r"^- \*\*(.+?)\*\*( \(Beta\))?", this, re.M | re.S)
titles = {" ".join(title.split()): bool(mark) for title, mark in bullets}
wanted = [title for group in NOTES.values() for title in group]
check("no title is claimed twice", len(wanted) == len(set(wanted)))
missing = [title for title in wanted if title not in titles]
check("every line named here is in the 1.204 notes", not missing, missing)
unmarked = [title for title in wanted if not titles.get(title)]
check("each carries (Beta) straight after its title", not unmarked, unmarked)
stray = [title for title, mark in titles.items() if mark and title not in wanted]
check("no other line of 1.204 carries it", not stray, stray)
check("and nowhere else in the patch notes does (Beta) appear",
      notes.count("(Beta)") == len(wanted), (notes.count("(Beta)"), len(wanted)))
check("every entry has at least one line", all(NOTES[key] for key in B.KEYS))

print("-- the guide --")
guide = read("docs", "GUIDE.md")
check("a section of its own", guide.count("\n## Beta features\n") == 1)
section = guide.split("\n## Beta features\n", 1)[-1].split("\n## ", 1)[0]
check("before where the files are written up",
      0 < guide.find("\n## Beta features\n") < guide.find("\n## Where your finds live\n"))
check("it says what the mark means and how to tell us",
      "not yet been tried" in " ".join(section.split()) and "Report a problem" in section, section[:400])
lines = [line for line in section.splitlines() if line.startswith("- **")]
named = [key for key, name in B.BETA if any(line.startswith("- **%s** — " % name) for line in lines)]
check("one line for every entry, in the list's order",
      named == list(B.KEYS) and len(lines) == len(B.BETA), sorted(set(B.KEYS) - set(named)))
check("each says where it is and how it starts",
      all(re.search(r"(Off until|On from the start|There from the start|until you |from the start)", line)
          for line in lines), [line for line in lines if not re.search(
              r"(Off until|On from the start|There from the start|until you |from the start)", line)])
check("the wing link's own heading stays plain", "### The wing link\n" in guide)

print("-- the source --")
source = read("edsmt.py")
calls = source.count("BTA.tag(")
labelled = [key for key in B.KEYS if SHOWN[key]]
# Two webhook switches are drawn by one line.
check("the mark is put on as many labels as the list has, and no more",
      calls == len(labelled) - 1, (calls, len(labelled)))
for name in ("EDSMT.spec", "EDSMT-onefile.spec"):
    check("%s ships beta.py" % name, '"beta"' in read("build", name))


def quiet_words(path):
    """Every piece of text in a file that is not a note for whoever reads the
    code: (line, text)."""
    tree = ast.parse(read(path))
    notes_for_readers = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            first = node.body[0] if node.body else None
            if isinstance(first, ast.Expr) and isinstance(getattr(first, "value", None), ast.Constant):
                notes_for_readers.add(id(first.value))
    return [(node.lineno, node.value) for node in ast.walk(tree)
            if isinstance(node, ast.Constant) and isinstance(node.value, str)
            and id(node) not in notes_for_readers]


# A beta of the game itself is not a Beta feature of EDSMT.
GAME_BETA = {"eddnsend.py", "edsmsend.py"}
strays = []
for path in sorted(glob.glob(os.path.join(REPO, "*.py"))):
    name = os.path.basename(path)
    if name == "beta.py":
        continue
    for line, text in quiet_words(name):
        if not re.search(r"\bbeta\b", text, re.I):
            continue
        if text.startswith("Beta: see your wing's Rhinos") or text == "Beta testers" \
                or "beta testers" in text.lower():
            continue
        if name in GAME_BETA and text == "beta":
            continue
        strays.append((name, line, text[:60]))
check("nothing else in the code says Beta: the wing link's note and the testers only", not strays, strays)

print("-- another language --")
import lang as LANG           # noqa: E402
for code in ("de", "fr", "es", "ru"):
    LANG.load(code)
    own = {key: LANG.tr(shown[1]) for key, shown in SHOWN.items() if shown}
    odd = [key for key, shown in SHOWN.items() if shown
           and LANG.tr(B.tag(shown[1])) != own[key] + MARKED]
    check("%s: a marked label is that language's label and the mark" % code, not odd,
          [(key, LANG.tr(B.tag(SHOWN[key][1]))) for key in odd])
    check("%s: and the label really is in that language" % code,
          own["spoken_orders"] != "Spoken orders" and own["wing"] != "Wing link",
          (own["spoken_orders"], own["wing"]))
    check("%s: a heading in capitals too" % code,
          LANG.tr(B.tag("Wing link")).upper() == own["wing"].upper() + MARKED.upper())
LANG.load("en")
check("in English it is as written", LANG.tr(B.tag("Wing link")) == "Wing link · Beta")

print("-- on screen --")
try:
    import tkinter
    tkinter.Tk().destroy()
except Exception as _exc:
    print("  SKIP  needs a display (%s). Run it under xvfb-run." % _exc)
    print("\nFAILURES: %d" % len(fails))
    raise SystemExit(1 if fails else 0)

import overlay as OV    # noqa: E402
OV.foreground_is_game = lambda: None
import edsmt as A       # noqa: E402
A.DATA_DIR = os.path.join(TMP, "data")
os.makedirs(A.DATA_DIR, exist_ok=True)
A.SETTINGS_FILE = os.path.join(A.DATA_DIR, "settings.json")
JOURNALS = os.path.join(TMP, "journals")
os.makedirs(JOURNALS, exist_ok=True)
with open(A.SETTINGS_FILE, "w", encoding="utf-8") as _f:
    json.dump({"asked_to_share": True, "welcome_seen_version": A.APP_VERSION,
               "tour_done": True, "journal_dir": JOURNALS, "overlay_enabled": False}, _f)
app = A.EDSMT()
app.geometry("1600x1000+0+0")
app.updates.check = lambda *args, **kwargs: None
# The community map of this version offers the Discord link.
app.map_offers = lambda what: True
settled(app, 4)


def words_in(widget):
    """Every text a widget and all inside it show."""
    out = []
    stack = [widget]
    while stack:
        item = stack.pop()
        try:
            text = item.cget("text")
        except Exception:
            text = None
        if isinstance(text, str) and text:
            out.append(text)
        try:
            stack.extend(item.winfo_children())
        except Exception:
            pass
    return out


def menu_labels(menu):
    out = []
    for at in range((menu.index("end") or -1) + 1):
        if menu.type(at) in ("command", "checkbutton", "radiobutton", "cascade"):
            out.append(menu.entrycget(at, "label"))
    return out


settings = app.open_settings()
settled(app, 6)
if not settings.hook_rows:
    settings.add_hook_row()
settings.show_discord_link()
settled(app, 4)
find = app.open_find()
settled(app, 4)
earnings = app.open_earnings()
settled(app, 4)
app.plan._menu_at = (40, 40)
map_menu = app.plan.context_menu()

seen = {
    SETTINGS: words_in(settings),
    HELP: menu_labels(app.help_menu),
    MAP_MENU: menu_labels(map_menu),
    FIND: words_in(find),
    EARNINGS: words_in(earnings),
    MAIN: [app.bearing_button.cget("text")],
}


def flat(text):
    return " ".join(str(text).split()).lower()


for key, name in B.BETA:
    shown = SHOWN[key]
    if not shown:
        continue
    place, label = shown
    want = flat(B.tag(label))
    here = [flat(text) for text in seen[place]]
    check("%s: %s shows \"%s\"" % (name, place, B.tag(label)[:60]), want in here,
          [text for text in here if flat(label)[:20] in text][:4])
    check("%s: and never the plain label beside it" % name, flat(label) not in here
          or place == SETTINGS and label in ("Worked out", "Daily summary", "Twitch", "Language"),
          place)

everything = [(place, text) for place, texts in seen.items() for text in texts]
everything += [("main window", text) for text in words_in(app)]
allowed = {flat(B.tag(shown[1])) for shown in SHOWN.values() if shown}
extra = sorted({(place, text[:70]) for place, text in everything
                if re.search(r"\bbeta\b", text, re.I)
                and flat(text) not in allowed and flat(text) != "beta testers"})
check("nothing else on screen says Beta, bar the testers' heading", not extra, extra)
twice = [text for _place, text in everything if flat(text).count(flat(MARKED)) > 1]
check("no label carries the mark twice", not twice, twice)
check("the testers' heading is as it was", "beta testers" in [flat(t) for t in seen[SETTINGS]])
check("the wing link's note still opens with Beta", A.SETTING_TIPS["wing_link"].startswith("Beta: "))
check("no setting is named after the mark: keys and standard values are as they were",
      not any("beta" in str(key).lower() for key in A.DEFAULT_SETTINGS))

print("-- marked, and still what it was underneath --")
check("Find's own search names are untouched", "Many systems" in [label for _k, label in A.FD.MODES]
      and find.mode_switch.cget("values").count("Many systems") == 1)
check("a marked switch still holds its setting", all(
    key in settings.toggles for key in ("badges_send", "headset_notes", "rig_recharge_say", "rig_less_say",
                                        "map_fixed_centre", "map_heading_up", "overlay_centre_line",
                                        "overlay_show_card", "overlay_step_aside", "refine_auto_mark",
                                        "note_music")))
check("a marked choice still holds its setting",
      all(key in settings.choices for key in ("survey_scanner_fire", "language", A.TX.SETTING)))
map_menu.destroy()
app.destroy()

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
