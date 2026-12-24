"""1.204: the words on screen in German, French, Spanish and Russian.

Every word goes through one lookup (lang.py), English is the fallback, and
only what is drawn changes: a widget still answers in English. With English
chosen nothing is touched.

    python tests/test_1204_language.py
"""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
sys.path.insert(0, os.path.join(REPO, "tools"))
TMP = tempfile.mkdtemp(prefix="edsmt-language-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["HOME"] = TMP
for _name in ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG"):
    os.environ.pop(_name, None)

import lang                 # noqa: E402
import langharvest          # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from waitlib import settled   # noqa: E402


fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


def same(label, got, want):
    check(label, got == want, "%r, wanted %r" % (got, want))


def tables(folder, code, table):
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, code + ".json"), "w", encoding="utf-8") as handle:
        json.dump(table, handle, ensure_ascii=False)
    return folder


print("\n-- the lookup --")
SMALL = tables(os.path.join(TMP, "small"), "de", {
    "Map": "Karte", "Find": "Suchen", "Keeping it right": "Alles aktuell",
    "Any time": "Jederzeit", "7 days": "7 Tage", "Rig %s picked up": "Anlage %s aufgenommen",
    "%d rig%s down": "{0} Anlage(n) unten", "EDSMT: %s": "EDSMT: %s", "%d%% swept": "%d%% erfasst",
    "{} beside {}": "{1} neben {0}", "Show": "Zeigen", "Hide": "Verbergen", "Zeigen": "FALSCH",
    "Basics": "Grundlagen", "Keys": "Tasten", "{} and {}": "{} und {}", "Bad %s": "Ohne Feld"})
lang.load("en")
same("English is left as it is", lang.tr("Map"), "Map")
lang.load("de", SMALL)
same("a label", lang.tr("Map"), "Karte")
same("a label with no entry shows in English", lang.tr("A new label"), "A new label")
same("a finished template", lang.tr("Rig 3 picked up"), "Anlage 3 aufgenommen")
same("a plural ending may be dropped", lang.tr("3 rigs down"), "3 Anlage(n) unten")
same("a percentage", lang.tr("40% swept"), "40% erfasst")
same("numbered fields change places", lang.tr("Alpha beside Beta"), "Beta neben Alpha")
same("a phrase inside a template is looked up too", lang.tr("EDSMT: Keeping it right"), "EDSMT: Alles aktuell")
same("the space round a label is kept", lang.tr("  Any time   "), "  Jederzeit   ")
same("capitals", lang.tr("ANY TIME"), "JEDERZEIT")
same("several phrases on one line", lang.tr("Map  -  3 rigs down\nFind"), "Karte  -  3 Anlage(n) unten\nSuchen")
same("a commodity is left alone", lang.tr("Iridium"), "Iridium")
sentence = "This has not been translated yet and it must stay whole, not be cut in half."
same("a short template does not swallow a sentence", lang.tr(sentence), sentence)
same("a translation that lost its field is not used", lang.tr("Bad 3"), "Bad 3")
same("something already looked up is not looked up again", lang.tr(lang.tr("Show")), "Zeigen")
same("not text", lang.tr(None), None)
lang.load("de", os.path.join(TMP, "nowhere"))
same("no table: English", lang.tr("Map"), "Map")

print("\n-- fields --")
for key, value, good in (("a %s b %d", "%s x %d", True), ("a %s b %d", "%d x %s", False),
                         ("a %s b %d", "{1} x {0}", True), ("a %s", "x", False),
                         ("%d rig%s", "{0} x", True), ("%d rig%s", "x{1}", False),
                         ("{a} by {b}", "{b}: {a}", True), ("{a} by {b}", "{a}", False),
                         ("plain", "einfach", True), ("plain", "einfach %s", False)):
    same("%s -> %s" % (key, value), lang.fields_match(key, value), good)

print("\n-- which language --")
for ident, code in ((0x0407, "de"), (0x0C07, "de"), (0x040C, "fr"), (0x0C0A, "es"), (0x0419, "ru"),
                    (0x0809, "en"), (0x0411, "en")):
    same("Windows %04x" % ident, lang.os_language(windows_id=ident, is_windows=True), code)
same("Linux ru_RU", lang.os_language(environ={"LANG": "ru_RU.UTF-8"}, is_windows=False), "ru")
same("Linux with none", lang.os_language(environ={"LANG": "C.UTF-8"}, is_windows=False), "en")
same("a choice beats the computer", lang.choose("fr", environ={"LANG": "de_DE"}, is_windows=False), "fr")
same("blank follows the computer", lang.choose("", environ={"LANG": "de_DE"}, is_windows=False), "de")
same("rubbish follows the computer", lang.choose("xx", environ={}, is_windows=False), "en")

print("\n-- the tables --")
found = langharvest.harvest()
check("the harvest finds the app's words", len(found) > 2500 and "Where to land" in found
      and "Show the overlay while I play" in found, len(found))
check("no commodity is in it", "Iridium" not in found and "Platinum" not in found)
for code in lang.CODES[1:]:
    with open(lang.table_path(code), "rb") as handle:
        raw = handle.read()
    check("%s: UTF-8, no byte-order mark" % code, not raw.startswith(b"\xef\xbb\xbf") and raw.decode("utf-8"))
    pairs = json.loads(raw.decode("utf-8"), object_pairs_hook=list)
    table = dict(pairs)
    check("%s: no key twice" % code, len(table) == len(pairs))
    stale = [k for k in table if k not in found]
    check("%s: every key is still in the app (else: python tools/langharvest.py --prune)" % code,
          not stale, stale[:5])
    bad = [k for k, v in table.items() if not isinstance(v, str) or not v.strip()
           or not lang.fields_match(k, v)]
    check("%s: every translation keeps its fields" % code, not bad, bad[:5])
    odd = [k for k, v in table.items() if k.count("\n\n") != v.count("\n\n")]
    check("%s: the paragraphs are kept" % code, not odd, odd[:5])
    have = sum(1 for k in found if k in table)
    print("        %s covers %d of %d (%.1f%%)" % (code, have, len(found), 100.0 * have / len(found)))
    lang.load(code)
    for key in ("Where to land", "Settings", "Any time"):
        check("%s: %s is translated" % (code, key), key in table and lang.tr(key) == table[key])
lang.load("en")

print("\n-- in the widgets --")
try:
    import tkinter as tk
    import tkinter.font as tkfont
    root = tk.Tk()
    root.withdraw()
except Exception as exc:
    root = None
    print("  SKIP  no display: %s" % exc)
if root is not None:
    import customtkinter as ctk
    WATCHED = [(ctk.CTkLabel, "__init__"), (ctk.CTkLabel, "configure"), (ctk.CTkButton, "cget"),
               (ctk.CTkComboBox, "get"), (tk.Label, "__init__"), (tk.Canvas, "create_text"),
               (tk.Menu, "add_command"), (tk.Wm, "title"), (tkfont.Font, "measure")]
    before = [getattr(c, n) for c, n in WATCHED]
    same("English: install answers en", lang.install(ctk, "en"), "en")
    check("English: not one widget is touched", before == [getattr(c, n) for c, n in WATCHED])

    same("German is worn", lang.install(ctk, "de", SMALL), "de")
    label = ctk.CTkLabel(root, text="Map")
    same("a label shows German", label._label.cget("text"), "Karte")
    same("and answers in English", label.cget("text"), "Map")
    label.configure(text="Rig 5 picked up")
    same("a label changed", (label._label.cget("text"), label.cget("text")),
         ("Anlage 5 aufgenommen", "Rig 5 picked up"))
    label.configure(text="Iridium")
    same("then something with no translation", (label._label.cget("text"), label.cget("text")),
         ("Iridium", "Iridium"))
    button = ctk.CTkButton(root, text="Show")
    root.update_idletasks()
    same("a button", (button._text_label.cget("text"), button.cget("text")), ("Zeigen", "Show"))
    button.configure(text="Hide")
    check("code that asks what a button says still works", button.cget("text") == "Hide")
    for kind in (ctk.CTkCheckBox, ctk.CTkSwitch):
        ticked = kind(root, text="Map")
        same(kind.__name__, (ticked._text_label.cget("text"), ticked.cget("text")), ("Karte", "Map"))
    entry = ctk.CTkEntry(root, placeholder_text="Any time")
    same("an entry's hint", entry.cget("placeholder_text"), "Any time")
    same("what is typed is not touched", (entry.insert(0, "Map"), entry.get())[1], "Map")

    ran = []
    box = ctk.CTkComboBox(root, values=["Any time", "7 days", "Iridium"], state="readonly",
                          command=lambda v: ran.append((v, box.get())))
    same("a list starts on its first, in German", (box._entry.get(), box.get()), ("Jederzeit", "Any time"))
    same("its choices are drawn in German",
         [box._dropdown_menu.entrycget(i, "label").strip() for i in range(3)],
         ["Jederzeit", "7 Tage", "Iridium"])
    box._dropdown_menu.invoke(1)
    same("picked: the command and the box both have the English value", ran, [("7 days", "7 days")])
    same("and it shows German", (box._entry.get(), box.get()), ("7 Tage", "7 days"))
    box.set("Any time")
    same("set in the code", (box._entry.get(), box.get()), ("Jederzeit", "Any time"))
    same("its values stay English", box.cget("values"), ["Any time", "7 days", "Iridium"])
    typed = ctk.CTkComboBox(root, values=["Any time"])
    typed.set("")
    typed._entry.insert(0, "Platinum")
    same("typed text comes back as typed", typed.get(), "Platinum")

    segments = ctk.CTkSegmentedButton(root, values=["Map", "Find"])
    segments.set("Find")
    same("a segmented button", (segments.get(), segments._buttons_dict["Map"]._text_label.cget("text")),
         ("Find", "Karte"))
    tabs = ctk.CTkTabview(root)
    tabs.add("Basics")
    tabs.add("Keys")
    tabs.set("Keys")
    same("tabs keep their English names", tabs.get(), "Keys")
    check("and can be found by them", tabs.tab("Basics") is not None)
    same("but are drawn in German",
         tabs._segmented_button._buttons_dict["Basics"]._text_label.cget("text"), "Grundlagen")

    window = ctk.CTkToplevel(root)
    window.title("Keeping it right")
    same("a window title", (window.tk.call("wm", "title", window._w), window.title()),
         ("Alles aktuell", "Keeping it right"))
    plain = tk.Label(root, text="Map")
    same("a plain label", (str(plain.tk.call(plain._w, "cget", "-text")), plain.cget("text"), plain["text"]),
         ("Karte", "Map", "Map"))
    canvas = tk.Canvas(root)
    item = canvas.create_text(0, 0, text="Rig 2 picked up")
    same("words on the map", canvas.itemcget(item, "text"), "Anlage 2 aufgenommen")
    canvas.itemconfigure(item, text="Map")
    same("and changed there", canvas.itemcget(item, "text"), "Karte")
    font = tkfont.Font(root, family="Consolas", size=10)
    check("room is measured for the words drawn", font.measure("Hide") == font.measure("Verbergen"))
    menu = tk.Menu(root, tearoff=0)
    menu.add_command(label="Show")
    same("a menu", menu.entrycget(0, "label"), "Zeigen")
    root.destroy()

    print("\n-- the app --")
    import overlay as OV
    OV.foreground_is_game = lambda: None
    import edsmt as A
    A.DATA_DIR = os.path.join(TMP, "data")
    os.makedirs(A.DATA_DIR, exist_ok=True)
    A.SETTINGS_FILE = os.path.join(A.DATA_DIR, "settings.json")
    journals = os.path.join(TMP, "journals")
    os.makedirs(journals, exist_ok=True)
    with open(A.SETTINGS_FILE, "w", encoding="utf-8") as handle:
        json.dump({"asked_to_share": True, "welcome_seen_version": A.APP_VERSION, "journal_dir": journals,
                   "overlay_enabled": False, "language": "ru"}, handle)
    same("the setting is blank as standard", A.DEFAULT_SETTINGS.get("language"), "")
    check("it has a tip", bool(A.SETTING_TIPS.get("language")))
    app = A.EDSMT()
    app.updates.check = lambda *a, **k: None

    def pump(times=4):
        settled(app, times)

    pump()
    same("the app starts in the language set", app.language, "ru")
    win = A.SettingsWindow(app)
    pump()
    saved = []
    app.apply_settings = saved.append
    box, _options = win.choices["language"]
    same("Settings shows it", box.get(), "Русский")
    win.save()
    pump(2)
    was = saved[-1] if saved else {}
    same("saved untouched, it is the same", was.get("language"), "ru")
    changed = [k for k, v in was.items() if k in A.DEFAULT_SETTINGS and k in app.settings
               and isinstance(v, str) and v != app.settings[k]]
    check("no translated word reached the settings", not any(
        any("\u0400" <= c <= "\u04ff" for c in str(v)) for v in was.values()), changed)
    box._dropdown_callback("Deutsch")
    win.save()
    pump(2)
    same("picked Deutsch: de is saved", saved[-1].get("language") if saved else None, "de")
    app.destroy()

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
