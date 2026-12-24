"""A ready-made Stream Deck profile, made on the commander's PC (1.204).

The file is what Stream Deck's own export makes: a zip of manifests, opened
with a double-click. Two kinds of button go in it:

  EDSMT's jobs     the Website action on the local addresses (deckbuttons.py)
  cockpit keys     Stream Deck's own Hotkey action, one key a tap, taken
                   from the game's binds

EDSMT presses nothing and sends the game nothing: a cockpit button is the
same as one set up by hand in Stream Deck. A control whose bind cannot be
given to Stream Deck exactly is left off and said, never guessed.

The profile holds the button key, so it is made on the PC and stays there.
No window and no network.
"""
import io
import json
import os
import re
import textwrap
import uuid
import xml.etree.ElementTree as ET
import zipfile

import deckbuttons as DK
import gamebinds as GB

FILE_NAME = "EDSMT.streamDeckProfile"
NAME = "EDSMT"
# keys on the deck: (columns, rows)
SIZES = {6: (3, 2), 15: (5, 3), 32: (8, 4)}

# EDSMT's jobs, the ones wanted most first: they fill page one of any deck.
JOBS = {
    6: ("deposit", "rigs", "allup", "location", "overlay"),
    15: ("location", "border", "deposit", "rigs", "allup", "rig1", "rig2",
         "rig3", "rig4", "overlay", "update", "centre", "zoom", "sites"),
}
SHORT = {
    "location": "Log\nlocation", "border": "Set\nborder", "deposit": "Mark\ndeposit",
    "update": "Update\ndeposit", "seen": "Seen", "rigs": "Rigs\ndown",
    "allup": "All rigs\nup", "trace": "Rig\nplanner", "pin_skip": "Skip\npin",
    "centre": "Move\ncentre", "zoom": "Scope\nzoom", "overlay": "Overlay",
    "lock": "Lock\noverlay", "sites": "My\nsites", "stop_guiding": "Stop\nguiding",
    "worked_out": "Signal\nworked out", "deposit_out": "Deposit\nworked out", "wp_next": "Waypoint\nnext", "wp_back": "Waypoint\nback",
    "twitch_prediction": "Twitch\nprediction", "twitch_poll": "Twitch\npoll",
}

# The preset lines of StartPreset.4.start.
GENERAL, SHIP, SRV = 0, 1, 2
CONTROLS = (
    ("gear", "Landing gear", "LandingGearToggle", SHIP),
    ("hardpoints", "Hardpoints", "DeployHardpointToggle", SHIP),
    ("scoop", "Cargo scoop", "ToggleCargoScoop", SHIP),
    ("lights", "Ship lights", "ShipSpotLightToggle", SHIP),
    ("night", "Night vision", "NightVisionToggle", SHIP),
    ("fss", "FSS", "ExplorationFSSEnter", SHIP),
    ("next_system", "Next in route", "TargetNextRouteSystem", SHIP),
    ("galaxy", "Galaxy map", "GalaxyMapOpen", GENERAL),
    ("system", "System map", "SystemMapOpen", GENERAL),
    ("supercruise", "Supercruise", "Supercruise", SHIP),
    ("jump", "Hyperspace jump", "Hyperspace", SHIP),
    ("boost", "Boost", "UseBoostJuice", SHIP),
    ("silent", "Silent running", "ToggleButtonUpInput", SHIP),
    ("sink", "Heat sink", "DeployHeatSink", SHIP),
    ("chaff", "Chaff", "FireChaffLauncher", SHIP),
    ("cell", "Shield cell", "UseShieldCell", SHIP),
    ("pip_eng", "Pips engines", "IncreaseEnginesPower", SHIP),
    ("pip_sys", "Pips systems", "IncreaseSystemsPower", SHIP),
    ("pip_wep", "Pips weapons", "IncreaseWeaponsPower", SHIP),
    ("pip_reset", "Pips reset", "ResetPowerDistribution", SHIP),
    ("srv_recall", "SRV recall", "RecallDismissShip", SRV),
    ("srv_lights", "SRV lights", "HeadlightsBuggyButton", SRV),
    ("srv_assist", "SRV drive assist", "ToggleDriveAssist", SRV),
    ("srv_turret", "SRV turret", "ToggleBuggyTurretButton", SRV),
)

# Stream Deck's modifier bits on Windows. Its Hotkey has no right-hand
# modifiers, and the game tells the two hands apart.
_MODIFIERS = {"Key_LeftShift": (1, "KeyShift"), "Key_LeftControl": (2, "KeyCtrl"),
              "Key_LeftAlt": (4, "KeyOption")}
_RIGHT = ("Key_RightShift", "Key_RightControl", "Key_RightAlt")
_NO_KEY = {"KeyCmd": False, "KeyCtrl": False, "KeyModifiers": 0, "KeyOption": False,
           "KeyShift": False, "NativeCode": 146, "QTKeyCode": 33554431, "VKeyCode": -1}
_QT_NAMED = {
    "space": 32, "tab": 0x01000001, "escape": 0x01000000, "enter": 0x01000004,
    "return": 0x01000004, "backspace": 0x01000003, "insert": 0x01000006,
    "delete": 0x01000007, "home": 0x01000010, "end": 0x01000011,
    "leftarrow": 0x01000012, "uparrow": 0x01000013, "rightarrow": 0x01000014,
    "downarrow": 0x01000015, "pageup": 0x01000016, "pagedown": 0x01000017,
    "capslock": 0x01000024, "minus": 45, "equals": 61, "leftbracket": 91,
    "rightbracket": 93, "semicolon": 59, "apostrophe": 39, "comma": 44,
    "period": 46, "slash": 47, "backslash": 92, "grave": 96,
}


def _qt_of(key, vk):
    name = key[4:]
    if len(name) == 1 and name.isalnum():
        return ord(name.upper())
    if name[:1] == "F" and name[1:].isdigit():
        return 0x01000030 + int(name[1:]) - 1
    if name.startswith("Numpad_") and name[7:].isdigit():
        return ord(name[7:])
    return _QT_NAMED.get(name.lower())


def _one(inp):
    """(Stream Deck's entry for one keyboard input, "") or (None, why)."""
    key, mods = inp.get("key") or "", list(inp.get("modifiers") or ())
    if inp.get("device") != "Keyboard":
        return None, "not bound to the keyboard"
    if key in _MODIFIERS:
        mods, key = mods + [key], ""
    if key in _RIGHT or any(m in _RIGHT for m in mods):
        return None, "bound with a right-hand modifier, which Stream Deck cannot send"
    if any(m not in _MODIFIERS for m in mods):
        return None, "bound with two keys held, which Stream Deck cannot send"
    out = dict(_NO_KEY)
    for mod in mods:
        bit, field = _MODIFIERS[mod]
        out[field] = True
        out["KeyModifiers"] |= bit
    if key:
        vk = GB.vk_of(key)
        qt = _qt_of(key, vk)
        if vk is None or qt is None or key == "Key_Numpad_Enter":
            return None, "bound to a key Stream Deck cannot be given"
        out.update(VKeyCode=vk, NativeCode=vk, QTKeyCode=qt)
    return out, ""


def hotkey(inputs):
    """The simplest keyboard bind Stream Deck can send, as (entry, ""), or
    (None, why none of them can be)."""
    best, why = None, "not bound to the keyboard"
    for inp in sorted(inputs or (), key=lambda i: len(i.get("modifiers") or ())):
        got, said = _one(inp)
        if got is not None:
            return got, ""
        if inp.get("device") == "Keyboard":
            why = said
    return best, why


def cockpit(folder=None):
    """([(name, label, entry)], [(label, why left off)]) from the binds."""
    folder = folder or GB.bindings_folder()
    presets = GB.active_presets(folder)
    roots = {}
    for line in (GENERAL, SHIP, SRV):
        if not presets:
            break
        preset = presets[line] if len(presets) > line else presets[0]
        try:
            roots[line] = ET.parse(GB.binds_file(folder, preset)).getroot()
        except (OSError, ET.ParseError):
            continue
    if not roots:
        return [], [("Cockpit keys", "the game's binds were not found on this PC")]
    found, left = [], []
    for name, label, tag, line in CONTROLS:
        element = roots[line].find(tag) if line in roots else None
        entry, why = hotkey(GB._inputs(element) if element is not None else [])
        if entry is None:
            left.append((label, why))
        else:
            found.append((name, label, entry))
    return found, left


def folder_id(page):
    """The folder Stream Deck keeps a page in, from the page's id."""
    digits = "0123456789ABCDEFGHIJKLMNOPQRSTUV"
    raw, out = str(page).replace("-", "") + "000", ""
    for start in range(0, len(raw), 5):
        number, group = int(raw[start:start + 5], 16), ""
        for _ in range(4):
            group, number = digits[number % 32] + group, number // 32
        out += group
    return out[:26].replace("V", "W").replace("U", "V") + "Z"


def _picture(colour, solid):
    """A key face: dark, with a band of the group's colour. The words are
    Stream Deck's own title, so no font is needed."""
    from PIL import Image, ImageDraw
    image = Image.new("RGB", (144, 144), (11, 14, 20))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((6, 6, 137, 137), radius=20, outline=colour,
                           width=8 if solid else 4)
    draw.rectangle((44, 118, 99, 126), fill=colour)
    out = io.BytesIO()
    image.save(out, "PNG")
    return out.getvalue()


FACES = {"job": ((255, 122, 26), False), "mine": ((255, 122, 26), True),
         "ship": ((79, 195, 247), False), "srv": ((125, 214, 125), False),
         "page": ((130, 140, 158), False)}


def _action(uid, name, settings, title, face):
    return {"ActionID": str(uuid.uuid4()), "LinkedTitle": True, "Name": name,
            "Settings": settings, "State": 0,
            "States": [{"Image": "Images/%s.png" % face, "Title": title,
                        "ShowTitle": True, "TitleAlignment": "middle",
                        "TitleColor": "#ffffff", "FontSize": 11,
                        "FontStyle": "Bold"}],
            "UUID": uid}


def _job(port, key, action):
    title = SHORT.get(action)
    rig = re.fullmatch(r"rig(\d+)(up)?", action)
    if title is None and rig:
        title = "Rig %s\n%s" % (rig.group(1), "up" if rig.group(2) else "down")
    elif title is None:                  # a job added after this was written
        title = "\n".join(textwrap.wrap(DK.NAMES.get(action, action), 10)[:3])
    face = "mine" if action == "deposit" else "job"
    return _action("com.elgato.streamdeck.system.website", "Website",
                   {"openInBrowser": False, "path": DK.url(port, action, key)},
                   title, face)


def _cockpit_key(name, label, entry):
    settings = {"Coalesce": True, "Hotkeys": [entry] + [dict(_NO_KEY) for _ in range(3)]}
    title = label if len(label) <= 6 else "\n".join(label.rsplit(" ", 1))
    return _action("com.elgato.streamdeck.system.hotkey", "Hotkey", settings, title,
                   "srv" if name.startswith("srv_") else "ship")


def _turn(which):
    return _action("com.elgato.streamdeck.page.%s" % which,
                   "Next Page" if which == "next" else "Previous Page", {},
                   "Next" if which == "next" else "Back", "page")


def lay_out(groups, size):
    """Each group starts on its own page. {"col,row": action} a page, with
    Back bottom left and Next bottom right where there is a page to go to."""
    cols, rows = SIZES[size]
    next_at, back_at = "%d,%d" % (cols - 1, rows - 1), "0,%d" % (rows - 1)
    spots = ["%d,%d" % (c, r) for r in range(rows) for c in range(cols)]
    chunks = []
    todo = [list(g) for g in groups if g]
    for number, group in enumerate(todo):
        more_groups = number < len(todo) - 1
        while group:
            free = [s for s in spots if not (chunks and s == back_at)]
            if more_groups or len(group) > len(free):
                free.remove(next_at)
            chunks.append((group[:len(free)], free))
            group = group[len(free):]
    pages = []
    for number, (items, free) in enumerate(chunks):
        page = dict(zip(free, items))
        if number:
            page[back_at] = _turn("previous")
        if number < len(chunks) - 1:
            page[next_at] = _turn("next")
        pages.append(page)
    return pages


def write(path, port, key, size=15, folder=None, keys_too=True):
    """Make the profile at `path`. {"jobs", "cockpit", "left", "pages"}."""
    size = size if size in SIZES else 15
    first = [a for a in JOBS.get(size, JOBS[15]) if a in DK.NAMES]
    # A six-key deck gets the five that matter, not seven pages of them.
    rest = [] if size == 6 else [a for a, _label in DK.ACTIONS if a not in first]
    jobs = [_job(port, key, a) for a in first + rest]
    found, left = cockpit(folder) if keys_too else ([], [])
    pages = lay_out([jobs, [_cockpit_key(*c) for c in found]], size)

    root = "%s.sdProfile/" % str(uuid.uuid4()).upper()
    ids = [str(uuid.uuid4()) for _ in pages]
    faces = {name: _picture(*look) for name, look in FACES.items()}
    partial = path + ".tmp"
    with zipfile.ZipFile(partial, "w", zipfile.ZIP_DEFLATED) as out:
        out.writestr(root + "manifest.json", json.dumps(
            {"Name": NAME, "Pages": {"Current": ids[0], "Default": ids[0], "Pages": ids},
             "Version": "2.0"}))
        for page_id, actions in zip(ids, pages):
            base = "%sProfiles/%s/" % (root, folder_id(page_id))
            # A picture each: Stream Deck moves a key's file as it imports,
            # so a shared one reaches the first key only.
            for spot, action in actions.items():
                face = action["States"][0]["Image"][7:-4]
                image = "Images/%s_%s.png" % (face, spot.replace(",", "_"))
                action["States"][0]["Image"] = image
                out.writestr(base + image, faces[face])
            out.writestr(base + "manifest.json", json.dumps(
                {"Controllers": [{"Actions": actions, "Type": "Keypad"}]}))
    os.replace(partial, path)
    return {"jobs": len(jobs), "cockpit": len(found), "left": left, "pages": len(pages)}
