"""The words on screen in the commander's own language.

Every word the app shows goes through one lookup, tr(). The tables are
lang/<code>.json, keyed by the exact English text. English is the
fallback: a label with no entry in the table, or anything that is not a
label at all (a system name, a commodity, a number), shows exactly as it
was written.

Text built with % or format() is matched on its template: "Rig %s picked
up" in the table also covers "Rig 3 picked up", and the 3 is carried
across into the translation. A translation keeps the same fields: the
same % fields in the same order, or numbered ones, {0} {1}, in any order.
The English plural ending (the %s of "rig%s") may be left out; a field
that only carries English grammar ("it" or "them") is written {2:-},
which shows nothing.

install() puts the lookup into the widgets themselves, so the window code
keeps writing English. Only what is drawn changes: a label asked for its
text, a box asked for its value, still answers in English, so settings
and comparisons in the code never see a translated word. With English
chosen install() changes nothing at all.

No import of edsmt here; tkinter only inside install().
"""
import json
import os
import re
import sys

import beta as BETA

LANGUAGES = (("en", "English"), ("de", "Deutsch"), ("fr", "Français"),
             ("es", "Español"), ("ru", "Русский"))
# The Settings choice: (shown, stored). Blank follows the computer.
CHOICES = (("Same as the computer", ""), ("English", "en"), ("Deutsch", "de"),
           ("Français", "fr"), ("Español", "es"), ("Русский", "ru"))
CODES = tuple(code for code, _name in LANGUAGES)
NAMES = dict(LANGUAGES)
FOLDER = os.path.join(getattr(sys, "_MEIPASS", None)
                      or os.path.dirname(os.path.abspath(__file__)), "lang")

# A % field: flags, width, precision, type. "%%" is a plain percent sign.
PRINTF = re.compile(r"%(?:\([A-Za-z_]\w*\))?[-+#0]*(?:\d+|\*)?(?:\.\d+)?[sdifgeExXrc]")
BRACE = re.compile(r"\{([A-Za-z_0-9]*)(?:![rsa])?(?::[^{}]*)?\}")
_FIELD_SPLIT = re.compile(PRINTF.pattern + r"|\{[^{}]*\}|\{\{|\}\}")
_FIELD = re.compile(r"%%|\{\{|\}\}|" + PRINTF.pattern + r"|" + BRACE.pattern)
_LETTERS = re.compile(r"[^\W\d_]{2}")
# What joins several phrases on one line, the strongest first.
_JOINS = (re.compile(r"(\n+)"), re.compile(r"(\s{2,})"), re.compile(r"( · )"),
          re.compile(r"((?<=[.!?]) )"), re.compile(r"( - )"),
          re.compile(r"((?<=[:;]) )"), re.compile(r"((?<=,) )"),
          re.compile(r"( )(?=\()"))
# "(41 shared sites)", "landable,": the phrase inside its marks.
_MARKED = re.compile(r"^([(\[]*)(.*?)([)\].,:;]*)$", re.S)
# "F3 Find", "Alt+2 BORDER", "2 fleet carriers": a key or a count first.
_KEYED = re.compile(r"^(F\d+|\d[\d,.]*|(?:(?:Ctrl|Alt|AltGr|Shift)\+)+\S+) (.+)$", re.S)
# "%s and %s" is not a match across two sentences.
_SENTENCES = re.compile(r"[.;!?] ")
_LEAD = re.compile(r"[-,;:.]\s+")
CACHE_MAX = 6000
_BETA = BETA.JOIN + BETA.MARK



class Shown(str):
    """Words already looked up. The widgets hand a label's text on to the
    plain Tk one inside them; it is not to be looked up a second time."""
    __slots__ = ()


_state = {"code": "en", "exact": {}, "upper": None, "buckets": {}, "loose": [],
          "cache": {}, "installed": False}


# -- templates ----------------------------------------------------------------

def fields(text):
    """The fields of a template, in order: ('%', '%d') or ('{', '0')..."""
    out = []
    auto = 0
    for match in _FIELD.finditer(text):
        token = match.group(0)
        if token in ("%%", "{{", "}}"):
            continue
        if token.startswith("%"):
            out.append(("%", token))
        else:
            name = match.group(1)
            if name == "":
                name = str(auto)
                auto += 1
            out.append(("{", name))
    return out


def is_template(text):
    return bool(fields(text))


def _endings(key):
    """Which fields are only an English plural ending: "rig%s", "find{}"."""
    out, index = set(), -1
    for match in _FIELD.finditer(key):
        if match.group(0) in ("%%", "{{", "}}"):
            continue
        index += 1
        before, after = key[:match.start()][-1:], key[match.end():][:1]
        if match.group(0) in ("%s", "{}") and before.isalpha() and not after.isalpha():
            out.add(index)
    return out


def fields_match(key, value):
    """A translation keeps the template's fields: see the top of the file."""
    want, got = fields(key), fields(value)
    if not want or not got:
        return not want and not got or (not got and _endings(key) == set(range(len(want))))
    if got[0][0] == "%":
        return want == got
    if any(kind != "{" for kind, _name in got):
        return False
    if want[0][0] == "{" and any(not name.isdigit() for _k, name in want):
        return sorted(set(want)) == sorted(set(got))
    seen = {int(name) for _k, name in got if name.isdigit()}
    every = set(range(len(want)))
    return seen <= every and every - seen <= _endings(key)


def _literal_letters(text):
    return len(re.findall(r"[^\W\d_]", _FIELD.sub("", text)))


def _pattern(key):
    """The regular expression a template's finished text matches."""
    parts, pos, index, endings = [], 0, -1, _endings(key)
    for match in _FIELD.finditer(key):
        parts.append(re.escape(key[pos:match.start()]))
        token = match.group(0)
        index += token not in ("%%", "{{", "}}")
        if token == "%%":
            parts.append("%")
        elif token == "{{":
            parts.append(r"\{")
        elif token == "}}":
            parts.append(r"\}")
        elif token[0] == "%" and token[-1] in "di":
            parts.append(r"([-+ ]*\d+)")
        elif token[0] == "%" and token[-1] in "feg":
            parts.append(r"([-+ ]*\d[\d.e+-]*)")
        elif index in endings:
            parts.append(r"((?:[a-z]|\([a-z]+\)){0,4}|[\s,;:].*?)")
        else:
            parts.append("(.*?)")
        pos = match.end()
    parts.append(re.escape(key[pos:]))
    return re.compile("^" + "".join(parts) + "$", re.S)


def _fill(key, value, captured):
    """The translation with the captured pieces put in its fields."""
    kind = fields(key)[0][0]
    named = {name: piece for (_k, name), piece in reversed(list(zip(fields(key), captured)))}
    in_order = iter(captured)
    auto = [0]

    def put(match):
        token = match.group(0)
        if token == "%%":
            return "%" if kind == "%" else token
        if token in ("{{", "}}"):
            return token[0]
        if token.endswith(":-}"):
            return ""
        if token.startswith("%"):
            return _sub(next(in_order, ""))
        name = match.group(1)
        if name == "":
            name = str(auto[0])
            auto[0] += 1
        if name in named and kind == "{":
            return _sub(named[name])
        return _sub(captured[int(name)]) if name.isdigit() and int(name) < len(captured) else ""

    return _FIELD.sub(put, value)


def _entry(key, value):
    """What matching a template needs: its longest run of plain words (a
    quick test), the pattern, and how long a carried piece may be - a
    template with few words of its own must not swallow a sentence."""
    runs = [part for part in re.split(_FIELD_SPLIT, key.replace("%%", "%")) if part]
    letters = _literal_letters(key)
    limit = 30 if letters < 10 else 60 if letters < 20 else 400
    head = _FIELD_SPLIT.split(key)[0].rstrip()
    if head.endswith(":") and _literal_letters(head) >= 5:
        limit = 400
    return max(runs, key=len), _pattern(key), key, value, limit


def _sub(piece):
    """A piece carried across: itself, or its own translation if it is one
    of the app's own phrases (the "EDSMT - %s" title round a name)."""
    return _lookup(piece) if _LETTERS.search(piece) else piece


def _bucket(text):
    return text[:3]


# -- loading ------------------------------------------------------------------

def table_path(code, folder=None):
    return os.path.join(folder or FOLDER, "%s.json" % code)


def read_table(code, folder=None):
    """One language's table: {english: translation}. Missing or broken is
    an empty table (everything then shows in English)."""
    try:
        with open(table_path(code, folder), "r", encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    return {k: v for k, v in data.items()
            if isinstance(k, str) and isinstance(v, str) and v and not k.startswith("_")}


def load(code, folder=None):
    """Make `code` the language tr() answers in. Returns the code in use."""
    code = code if code in CODES else "en"
    table = {} if code == "en" else read_table(code, folder)
    exact, buckets, loose = {}, {}, []
    more = {}
    for key, value in table.items():
        # A phrase written to follow another (" - stale prices") is also
        # known without its lead, and a long text by its paragraphs.
        lead, same = _LEAD.match(key), _LEAD.match(value)
        if lead and same:
            more.setdefault(key[lead.end():], value[same.end():])
        parts, theirs = key.split("\n\n"), value.split("\n\n")
        if len(parts) > 1 and len(parts) == len(theirs) and not is_template(key):
            more.update((a, b) for a, b in zip(parts, theirs) if a not in more)
    for key, value in dict(more, **table).items():
        if is_template(key):
            if not fields_match(key, value) or _literal_letters(key) < 3:
                continue
            entry = _entry(key, value)
            head = key[:_FIELD.search(key).start()]
            if len(head) >= 3:
                buckets.setdefault(_bucket(head), []).append(entry)
            else:
                loose.append(entry)
        exact[key] = value
    # The template with the most words of its own is tried first.
    for group in list(buckets.values()) + [loose]:
        group.sort(key=lambda entry: -_literal_letters(entry[2]))
    _state.update(code=code, exact=exact, upper=None, buckets=buckets,
                  loose=loose, cache={})
    return code


def current():
    return _state["code"]


# -- the lookup ---------------------------------------------------------------

def tr(text):
    """`text` in the chosen language; English (unchanged) when unknown."""
    if (_state["code"] == "en" or not isinstance(text, str) or isinstance(text, Shown)
            or not _LETTERS.search(text)):
        return text
    cache = _state["cache"]
    hit = cache.get(text)
    if hit is not None:
        return hit
    out = _lookup(text)
    out = text if out == text else Shown(out)
    if len(cache) >= CACHE_MAX:
        cache.clear()
    cache[text] = out
    return out


def _lookup(text):
    core = text.strip()
    if core != text and core:
        if text in _state["exact"]:
            return _state["exact"][text]
        inner = _lookup(core)
        if inner == core:
            return text
        start = text.index(core)
        return text[:start] + inner + text[start + len(core):]
    exact = _state["exact"]
    if text in exact:
        return exact[text]
    # A label marked Beta (beta.py): the label by itself, then the mark, so
    # the label is found whole and not taken for a line with a figure in it.
    if text.endswith(_BETA) and len(text) > len(_BETA):
        return _lookup(text[:-len(_BETA)]) + BETA.JOIN + exact.get(BETA.MARK, BETA.MARK)
    for entry in _candidates(text):
        if entry[0] not in text:
            continue
        match = entry[1].match(text)
        if match and all(len(piece) <= entry[4] and
                         not (entry[4] == 30 and _SENTENCES.search(piece))
                         for piece in match.groups()):
            return _fill(entry[2], entry[3], match.groups())
    if text.isupper():
        upper = _state["upper"]
        if upper is None:
            upper = _state["upper"] = {k.upper(): v.upper() for k, v in exact.items()
                                       if not is_template(k)}
        if text in upper:
            return upper[text]
    # "Show: distance rings...": a label put into a sentence loses its capital.
    whole = exact.get(text[0].upper() + text[1:]) if text[:1].islower() else None
    if whole:
        plain = _state["code"] != "de" and not whole[1:2].isupper()
        return whole[0].lower() + whole[1:] if plain else whole
    if text[-1:] in tuple(",;:.") and text[:-1] in exact:
        return exact[text[:-1]] + text[-1]
    # A line made of several phrases: each on its own.
    for join in _JOINS:
        pieces = join.split(text)
        if len(pieces) > 1:
            return "".join(_sub(piece) for piece in pieces)
    if text[-1:] in tuple(",;:."):
        inner = _lookup(text[:-1])
        if inner != text[:-1]:
            return inner + text[-1]
    before, inner, after = _MARKED.match(text).groups()
    if inner and inner != text:
        return before + _sub(inner) + after
    keyed = _KEYED.match(text)
    if keyed:
        return keyed.group(1) + " " + _sub(keyed.group(2))
    return text


def _candidates(text):
    for entry in _state["buckets"].get(_bucket(text), ()):
        yield entry
    for entry in _state["loose"]:
        yield entry


def _cut(fit, text, *args, **kwargs):
    """`text` translated, then cut to its room; not to be looked up again."""
    shown = tr(str(text))
    out = fit(shown, *args, **kwargs)
    return Shown(out) if shown != text else out


def _shown(value):
    return tr(value) if isinstance(value, str) else value


# -- which language -----------------------------------------------------------

# Windows primary language ids for the languages there are tables for.
_WINDOWS_IDS = {0x09: "en", 0x07: "de", 0x0C: "fr", 0x0A: "es", 0x19: "ru"}


def _windows_ui_language():
    import ctypes
    return int(ctypes.windll.kernel32.GetUserDefaultUILanguage())


def os_language(windows_id=None, environ=None, is_windows=None):
    """The computer's own language when there is a table for it, else "en".

    Windows: the display language. Elsewhere: LANGUAGE / LC_ALL / LC_MESSAGES
    / LANG. `windows_id` and `environ` let a test stand in for the machine."""
    if is_windows is None:
        is_windows = os.name == "nt"
    if is_windows:
        try:
            ident = windows_id() if callable(windows_id) else (
                windows_id if windows_id is not None else _windows_ui_language())
            return _WINDOWS_IDS.get(int(ident) & 0x3FF, "en")
        except Exception:
            return "en"
    env = os.environ if environ is None else environ
    for name in ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG"):
        value = (env.get(name) or "").strip()
        if value and value not in ("C", "POSIX") and not value.startswith("C."):
            code = value.split(":")[0][:2].lower()
            return code if code in CODES else "en"
    return "en"


def choose(setting, **machine):
    """The language to use: the setting when it names one, otherwise the
    computer's own language."""
    if setting in CODES:
        return setting
    return os_language(**machine)


def name_for(code):
    return NAMES.get(code, NAMES["en"])


def code_for(name):
    for code, label in LANGUAGES:
        if name == label or name == code:
            return code
    return ""


# -- into the widgets ---------------------------------------------------------

def _remember(widget, attr, source, shown):
    if isinstance(source, str) and shown != source:
        try:
            setattr(widget, attr, (source, shown))
        except Exception:
            pass
    elif hasattr(widget, attr):
        try:
            delattr(widget, attr)
        except Exception:
            pass


def _back(widget, attr, value):
    pair = getattr(widget, attr, None)
    if pair is not None and value == pair[1]:
        return pair[0]
    return value


def _wrap_text_option(cls, option, configure_names=("configure",)):
    """`option` (text=, placeholder_text=) is drawn translated; cget()
    still answers with the English it was given."""
    attr = "_lang_" + option
    init, cget = cls.__init__, cls.cget

    def __init__(self, *args, **kwargs):
        source = kwargs.get(option)
        if isinstance(source, str):
            kwargs[option] = tr(source)
        init(self, *args, **kwargs)
        if isinstance(source, str):
            _remember(self, attr, source, kwargs[option])

    def wrap_configure(original):
        def configure(self, *args, **kwargs):
            source = kwargs.get(option)
            if isinstance(source, str):
                kwargs[option] = tr(source)
                _remember(self, attr, source, kwargs[option])
            return original(self, *args, **kwargs)
        return configure

    def wrapped_cget(self, name, *args, **kwargs):
        value = cget(self, name, *args, **kwargs)
        return _back(self, attr, value) if name == option else value

    cls.__init__ = __init__
    for name in configure_names:
        if hasattr(cls, name):
            setattr(cls, name, wrap_configure(getattr(cls, name)))
    cls.cget = wrapped_cget
    return cls


def _wrap_combobox(cls):
    """A box's list and its shown value are translated; get(), set() and
    the command it runs all use the English value underneath."""
    init, get, set_ = cls.__init__, cls.get, cls.set
    callback = cls._dropdown_callback

    def _put(self, value):
        shown = _shown(value)
        set_(self, shown)
        _remember(self, "_lang_value", value, shown)

    def __init__(self, *args, **kwargs):
        init(self, *args, **kwargs)
        values = list(getattr(self, "_values", None) or [])
        if values and isinstance(values[0], str) and tr(values[0]) != values[0]:
            _put(self, values[0])

    def wrapped_get(self):
        value = get(self)
        pair = getattr(self, "_lang_value", None)
        if pair is not None and value == pair[1]:
            return pair[0]
        for english in getattr(self, "_values", None) or ():
            if isinstance(english, str) and english != value and tr(english) == value:
                return english
        return value

    def wrapped_set(self, value):
        _put(self, value)

    def _dropdown_callback(self, value):
        # The original puts the English value in, then runs the command;
        # the command then reads English. The box then shows it translated.
        callback(self, value)
        try:
            _put(self, value)
        except Exception:
            pass

    cls.__init__ = __init__
    cls.get = wrapped_get
    cls.set = wrapped_set
    cls._dropdown_callback = _dropdown_callback


def install(ctk=None, code=None, folder=None):
    """Load `code` and draw every widget's words in it. English: nothing
    is touched. Returns the language now in use."""
    code = load(code, folder)
    if code == "en" or _state["installed"]:
        return code
    import tkinter
    from tkinter import messagebox
    if ctk is None:
        import customtkinter as ctk
    for name in ("CTkLabel", "CTkButton", "CTkCheckBox", "CTkSwitch",
                 "CTkRadioButton", "CTkOptionMenu"):
        cls = getattr(ctk, name, None)
        if cls is not None:
            _wrap_text_option(cls, "text")
    _wrap_text_option(ctk.CTkEntry, "placeholder_text")
    _wrap_combobox(ctk.CTkComboBox)
    if hasattr(ctk, "CTkOptionMenu"):
        option_set, option_get = ctk.CTkOptionMenu.set, ctk.CTkOptionMenu.get

        def option_menu_set(self, value):
            option_set(self, _shown(value))
            _remember(self, "_lang_value", value, _shown(value))

        def option_menu_get(self):
            return _back(self, "_lang_value", option_get(self))
        ctk.CTkOptionMenu.set, ctk.CTkOptionMenu.get = option_menu_set, option_menu_get

    # Plain Tk: labels (tables, tooltips), the canvas (map, tabs, overlay),
    # menus (right-click menus and every box's drop-down list).
    _wrap_text_option(tkinter.Label, "text", ("configure", "config"))
    tkinter.Label.__getitem__ = tkinter.Label.cget
    create_text, item_configure = tkinter.Canvas.create_text, tkinter.Canvas.itemconfigure

    def canvas_text(self, *args, **kwargs):
        if isinstance(kwargs.get("text"), str):
            kwargs["text"] = tr(kwargs["text"])
        return create_text(self, *args, **kwargs)

    def canvas_item(self, tag_or_id, cnf=None, **kwargs):
        if isinstance(kwargs.get("text"), str):
            kwargs["text"] = tr(kwargs["text"])
        return item_configure(self, tag_or_id, cnf, **kwargs)
    tkinter.Canvas.create_text = canvas_text
    tkinter.Canvas.itemconfigure = tkinter.Canvas.itemconfig = canvas_item

    def menu_wrap(original):
        def add(self, cnf={}, **kwargs):  # noqa: B006 - tkinter's own signature
            if isinstance(kwargs.get("label"), str):
                kwargs["label"] = tr(kwargs["label"])
            return original(self, cnf, **kwargs)
        return add
    for name in ("add_command", "add_checkbutton", "add_radiobutton", "add_cascade"):
        setattr(tkinter.Menu, name, menu_wrap(getattr(tkinter.Menu, name)))

    # Room is made for the words that will be drawn, not the English ones.
    from tkinter import font as tkfont
    measure = tkfont.Font.measure

    def font_measure(self, text, displayof=None):
        return measure(self, _shown(text), displayof)
    tkfont.Font.measure = font_measure

    # The tables: headings and cells.
    from tkinter import ttk
    heading, item = ttk.Treeview.heading, ttk.Treeview.item

    def tree_heading(self, column, option=None, **kwargs):
        names = self.__dict__.setdefault("_lang_headings", {})
        if isinstance(kwargs.get("text"), str):
            source = kwargs["text"]
            name, mark = (source[:-2], source[-2:]) if source[-2:] in (" v", " ^") else (source, "")
            kwargs["text"] = shown = tr(name) + mark
            names[column] = (source, shown)
        value = heading(self, column, option, **kwargs)
        pair = names.get(column)
        return pair[0] if option == "text" and pair and value == pair[1] else value

    def tree_item(self, which, option=None, **kwargs):
        if isinstance(kwargs.get("values"), (list, tuple)):
            kwargs["values"] = [_shown(value) for value in kwargs["values"]]
        return item(self, which, option, **kwargs)
    ttk.Treeview.heading, ttk.Treeview.item = tree_heading, tree_item

    # A page of the app's own words put in a text box. Only a whole known
    # text: what a commander types or keeps there is never touched.
    insert = ctk.CTkTextbox.insert

    def text_insert(self, index, text, tags=None):
        if isinstance(text, str) and len(text) >= 80 and text in _state["exact"]:
            text = _state["exact"][text]
        return insert(self, index, text, tags)
    ctk.CTkTextbox.insert = text_insert

    # The overlay cuts a line to its box: the translated line is cut.
    boxes = sys.modules.get("overlay")
    if boxes is not None and hasattr(boxes, "fit_text"):
        fit = boxes.fit_text
        boxes.fit_text = lambda text, *args, **kwargs: _cut(fit, text, *args, **kwargs)

    # Window titles and the message boxes.
    title = tkinter.Wm.wm_title

    def wm_title(self, string=None):
        if string is None:
            return _back(self, "_lang_title", title(self))
        shown = tr(string)
        _remember(self, "_lang_title", string, shown)
        return title(self, shown)
    tkinter.Wm.wm_title = tkinter.Wm.title = wm_title
    show = messagebox._show

    def message_box(title=None, message=None, _icon=None, _type=None, **options):
        if "detail" in options:
            options["detail"] = _shown(options["detail"])
        return show(_shown(title), _shown(message), _icon, _type, **options)
    messagebox._show = message_box
    _state["installed"] = True
    return code
