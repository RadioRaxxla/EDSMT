"""1.204: a ready-made Stream Deck profile, made on the commander's own PC.

EDSMT's jobs are Website actions on the local button addresses. The cockpit
keys are Stream Deck's own Hotkey action, one key a tap, read from the
game's binds - EDSMT itself presses nothing.

    python tests/test_1204_deckprofile.py
"""
import json
import os
import sys
import tempfile
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-profile-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP

import deckbuttons as DK    # noqa: E402
import deckprofile as DP    # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


def kb(key, *mods):
    return "".join(['<Primary Device="Keyboard" Key="%s">' % key]
                   + ['<Modifier Device="Keyboard" Key="%s" />' % m for m in mods]
                   + ["</Primary>"])


def binds(folder, preset, controls):
    with open(os.path.join(folder, "%s.4.2.binds" % preset), "w", encoding="utf-8") as handle:
        handle.write("<Root>%s</Root>" % "".join(
            "<%s>%s</%s>" % (tag, body, tag) for tag, body in controls.items()))


FOLDER = os.path.join(TMP, "Bindings")
os.makedirs(FOLDER)
with open(os.path.join(FOLDER, "StartPreset.4.start"), "w", encoding="utf-8") as handle:
    handle.write("Gen\nShip\nBuggy\nFoot\n")
binds(FOLDER, "Gen", {"GalaxyMapOpen": kb("Key_Comma")})
binds(FOLDER, "Ship", {
    "LandingGearToggle": kb("Key_L"),
    "ShipSpotLightToggle": '<Primary Device="334444B0" Key="Joy_18" />'
                           '<Secondary Device="Keyboard" Key="Key_L">'
                           '<Modifier Device="Keyboard" Key="Key_LeftAlt" /></Secondary>',
    "DeployHardpointToggle": kb("Key_R", "Key_LeftShift", "Key_RightAlt"),
    "UseBoostJuice": '<Primary Device="334444B0" Key="Joy_4" />',
    "Supercruise": kb("Key_F2"),
    "IncreaseSystemsPower": kb("Key_LeftArrow"),
})
binds(FOLDER, "Buggy", {"HeadlightsBuggyButton": kb("Key_Insert")})

print("\n-- one key, as Stream Deck writes it --")
one = DP.hotkey([{"device": "Keyboard", "key": "Key_L", "modifiers": []}])[0]
check("a letter", (one["VKeyCode"], one["NativeCode"], one["QTKeyCode"], one["KeyModifiers"])
      == (76, 76, 76, 0), one)
alt = DP.hotkey([{"device": "Keyboard", "key": "Key_L", "modifiers": ["Key_LeftAlt"]}])[0]
check("with Alt", alt["KeyOption"] and not alt["KeyCtrl"] and alt["KeyModifiers"] == 4, alt)
two = DP.hotkey([{"device": "Keyboard", "key": "Key_F2",
                  "modifiers": ["Key_LeftShift", "Key_LeftControl"]}])[0]
check("with Shift and Ctrl", two["KeyShift"] and two["KeyCtrl"] and two["KeyModifiers"] == 3
      and two["VKeyCode"] == 113 and two["QTKeyCode"] == 16777265, two)
arrow = DP.hotkey([{"device": "Keyboard", "key": "Key_LeftArrow", "modifiers": []}])[0]
check("an arrow", (arrow["VKeyCode"], arrow["QTKeyCode"]) == (37, 16777234), arrow)
alone = DP.hotkey([{"device": "Keyboard", "key": "Key_LeftShift", "modifiers": []}])[0]
check("Shift on its own", (alone["VKeyCode"], alone["NativeCode"], alone["KeyModifiers"])
      == (-1, 146, 1), alone)
got, why = DP.hotkey([{"device": "Keyboard", "key": "Key_R", "modifiers": ["Key_RightAlt"]}])
check("a right-hand modifier is not guessed at", got is None and "right-hand" in why, why)
got, why = DP.hotkey([{"device": "334444B0", "key": "Joy_4", "modifiers": []}])
check("a joystick button is not a key", got is None and "keyboard" in why, why)
got, why = DP.hotkey([{"device": "Keyboard", "key": "Key_R", "modifiers": ["Key_RightAlt"]},
                      {"device": "Keyboard", "key": "Key_Tab", "modifiers": []}])
check("the key that can be sent is picked", got and got["VKeyCode"] == 9, (got, why))

print("\n-- the commander's cockpit keys --")
found, left = DP.cockpit(FOLDER)
by = {name: hot for name, _label, hot in found}
check("ship keys from the ship preset", by.get("gear", {}).get("VKeyCode") == 76, by)
check("SRV keys from the SRV preset", by.get("srv_lights", {}).get("VKeyCode") == 45, by)
check("map keys from the general preset", by.get("galaxy", {}).get("VKeyCode") == 188, by)
check("ship lights use the keyboard second bind", by.get("lights", {}).get("KeyOption"), by)
check("hardpoints left off and said why", "hardpoints" not in by
      and any(label == "Hardpoints" and "right-hand" in why for label, why in left), left)
check("boost on a stick only left off", "boost" not in by
      and any(label == "Boost" for label, _why in left), left)
none, why_all = DP.cockpit(os.path.join(TMP, "nowhere"))
check("no binds: no keys, one reason", not none and len(why_all) == 1, why_all)

print("\n-- the profile file --")


def open_profile(path):
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        root = names[0].split("/")[0]
        top = json.loads(z.read(root + "/manifest.json"))
        pages = []
        for page in top["Pages"]["Pages"]:
            base = "%s/Profiles/%s/" % (root, DP.folder_id(page))
            data = json.loads(z.read(base + "manifest.json"))
            actions = data["Controllers"][0]["Actions"]
            for action in actions.values():
                image = action["States"][0].get("Image")
                if image:
                    assert base + image in names, image
            pages.append(actions)
    return root, top, pages


check("page folders are named as Stream Deck names them",
      DP.folder_id("201d950c-ec6f-49d5-972c-451486c5ae22") == "40EPA37CDT4TB5PC8KA8DHDE48Z")
for keys, (cols, rows) in DP.SIZES.items():
    path = os.path.join(TMP, "p%d.streamDeckProfile" % keys)
    made = DP.write(path, 8765, "abc", keys, FOLDER)
    root, top, pages = open_profile(path)
    # Stream Deck moves a key's picture on import: two keys naming one file
    # leave the second with the action's own icon (seen in the app, 22 Dec).
    for number, page in enumerate(pages):
        named = [a["States"][0]["Image"] for a in page.values()]
        check("%d keys: page %d, a picture each" % (keys, number + 1),
              len(named) == len(set(named)), named)
    check("%d keys: opens, says version 2.0" % keys,
          root.endswith(".sdProfile") and top["Version"] == "2.0" and top["Name"] == "EDSMT")
    spots = [tuple(int(v) for v in at.split(",")) for page in pages for at in page]
    check("%d keys: every button is on the deck" % keys,
          all(c < cols and r < rows for c, r in spots), spots)
    actions = [a for page in pages for a in page.values()]
    web = [a for a in actions if a["UUID"] == "com.elgato.streamdeck.system.website"]
    check("%d keys: the EDSMT jobs open this PC only, in the background" % keys,
          web and all(a["Settings"]["path"].startswith("http://127.0.0.1:8765/do/")
                      and a["Settings"]["openInBrowser"] is False for a in web))
    check("%d keys: Mark deposit is on the first page" % keys,
          any(a["Settings"].get("path", "").startswith("http://127.0.0.1:8765/do/deposit?")
              for a in pages[0].values()))
    hot = [a for a in actions if a["UUID"] == "com.elgato.streamdeck.system.hotkey"]
    check("%d keys: a cockpit button is one key, never a list of them" % keys,
          len(hot) == len(found) and all(
              [h["VKeyCode"] == -1 and h["KeyModifiers"] == 0
               for h in a["Settings"]["Hotkeys"][1:]] == [True, True, True] for a in hot))
    for number, page in enumerate(pages):
        ids = {a["UUID"] for a in page.values()}
        check("%d keys: page %d can be left" % (keys, number + 1),
              len(pages) == 1
              or ("com.elgato.streamdeck.page.next" in ids) == (number < len(pages) - 1)
              and ("com.elgato.streamdeck.page.previous" in ids) == (number > 0), ids)
    check("%d keys: says what it made" % keys, made["jobs"] == len(web) and
          made["cockpit"] == len(hot) and made["left"] == left, made)

path = os.path.join(TMP, "plain.streamDeckProfile")
made = DP.write(path, 8765, "abc", 15, FOLDER, keys_too=False)
_root, _top, pages = open_profile(path)
check("without the cockpit keys there are none",
      made["cockpit"] == 0 and not made["left"] and not any(
          a["UUID"] == "com.elgato.streamdeck.system.hotkey"
          for page in pages for a in page.values()))
check("32 keys: every EDSMT job has a button",
      DP.write(os.path.join(TMP, "x.streamDeckProfile"), 8765, "abc", 32, FOLDER)["jobs"]
      == len(DK.ACTIONS))

print("\n-- Settings makes it --")
import edsmt as APP    # noqa: E402

with open(os.path.join(REPO, "edsmt.py"), encoding="utf-8") as handle:
    source = handle.read()
check("cockpit keys and deck size are settings", APP.DEFAULT_SETTINGS.get("deck_cockpit") is True
      and APP.DEFAULT_SETTINGS.get("deck_size") == "15")
check("both have a tip", APP.SETTING_TIPS.get("deck_cockpit") and APP.SETTING_TIPS.get("deck_size"))
check("Settings has the button", '"Make a Stream Deck profile"' in source
      and "command=self.make_deck_profile" in source)


class Stub:
    make_stream_deck_profile = APP.EDSMT.make_stream_deck_profile
    settings = {"deck_buttons": True, "deck_key": "abc", "stream_port": 8765}


out = os.path.join(TMP, "data")
os.makedirs(out)
path, words = Stub().make_stream_deck_profile(15, True, folder=out, binds=FOLDER)
check("it is written where it says", os.path.isfile(path) and path.startswith(out)
      and DP.FILE_NAME in words and "Double-click" in words, words)
check("and names what was left off", "Hardpoints" in words and "right-hand" in words, words)
off = Stub()
off.settings = {"deck_buttons": False, "deck_key": ""}
path, words = off.make_stream_deck_profile(15, True, folder=out, binds=FOLDER)
check("not before the buttons are on", path == "" and "Save" in words, words)

print("\n-- names on the keys --")
for action in [a for a, _label in DK.ACTIONS] + ["deposit_out", "something_new"]:
    DK.NAMES.setdefault(action, "Something new")
    title = DP._job(8765, "abc", action)["States"][0]["Title"]
    if action.startswith("rig") and action[3:4].isdigit():
        continue
    check("%s is not called a rig" % action,
          "Rig o" not in title and (action in ("rigs", "trace") or not title.startswith("Rig ")), title)

print()
if fails:
    print("FAILED: " + ", ".join(fails))
    sys.exit(1)
print("Everything passed.")
