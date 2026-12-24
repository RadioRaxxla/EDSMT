"""The welcome window's working parts that need no window (1.10040).

The welcome opens on the first start of each new version until "Don't show
this again" is ticked, and again from Settings > About and the Help menu.
Everything here is a plain function: whether it is due, how big the window
may be on a given screen and where it sits, which buttons it offers, what
is new in this version from the patch notes, and the HOW IT WORKS diagram -
drawn on anything that takes create_rectangle, create_line and create_text,
which is a Tk canvas in the app and a recorder in the checks. The window
itself is thin wiring in edsmt.py.
"""

# Where the useful links go. HEAD rather than a branch name, so a renamed
# branch never breaks the button.
REPO_URL = "https://github.com/RadioRaxxla/EDSMT"
GUIDE_URL = REPO_URL + "/blob/HEAD/docs/GUIDE.md"
ISSUES_URL = REPO_URL + "/issues"
CHANGELOG_URL = REPO_URL + "/blob/HEAD/CHANGELOG.md"
# Not a link: Quick start is the tour of the main window.
TOUR = "tour"
# Nor is this: the support bundle made, a report copied, the Discord opened.
REPORT = "report"

# (label, where it goes, the note when the mouse rests on it)
USEFUL_LINKS = (
    ("User guide", GUIDE_URL,
     "Every key, window and setting, in the order you meet them on a run."),
    ("Report a problem", REPORT,
     "Makes a support bundle, copies a report to fill in and opens the "
     "Discord: paste it in #bug-reports and attach the zip."),
    ("Changelog", CHANGELOG_URL, "What changed in each version."),
    ("Quick start", TOUR, "Closes this and shows you round the main window."),
)

# Where the community is. The Discord and the website for everybody; the
# member portal is the site's sign-in, open to every commander.
DISCORD_URL = "https://discord.gg/vPrqkHY2HX"
SITE_URL = "https://radioraxxla.com/EDSMT/"
PORTAL_URL = "https://radioraxxla.com/portal.html"
# 1.204: the member page takes a sign-in from any of these, and the others
# are linked there afterwards. One list, so every line says the same.
SIGN_IN_WAYS = "Discord, Frontier, Twitch, YouTube or Inara"

# 1.202: how to set everything up, in order - the first thing the welcome
# window says. (title, the button, where it goes, the words.) The addresses
# are the website's own; OPEN_SETTINGS is the one step done in the app.
OPEN_SETTINGS = "open-settings"
FIRST_STEPS_URL = "https://radioraxxla.com/portal.html#first-steps"
STREAMERS_URL = "https://radioraxxla.com/streamers.html#setup"
FIRST_STEPS_TITLE = "First steps"
FIRST_STEPS = (
    ("Join the Discord", "Join the Discord", DISCORD_URL,
     "The Radio Raxxla Discord: help, finds as they are made, and the patch "
     "notes the moment a version is out."),
    ("Open your member page", "Member page", FIRST_STEPS_URL,
     "Sign in to your Radio Raxxla account on radioraxxla.com with "
     + SIGN_IN_WAYS + ", then link the others there. It is for every "
     "commander, in the squadron or not."),
    ("Pair EDSMT with it", "Open Settings", OPEN_SETTINGS,
     "On the member page, Tools, Pair an app makes a code. Enter it here "
     "under Settings, Sharing, Radio Raxxla account."),
    ("Streaming?", "Streamers' guide", STREAMERS_URL,
     "The steps for a stream: the bots, the radio in OBS, your live status "
     "and the stream kit."),
)
COMMUNITY_LINKS = (
    ("Join the Discord", DISCORD_URL,
     "The Radio Raxxla Discord: help, finds as they are made, and the "
     "patch notes the moment a version is out."),
    ("radioraxxla.com", SITE_URL,
     "The EDSMT page: downloads, the leaderboard, the weekly report and "
     "the live map."),
    ("Sign in to the site", PORTAL_URL,
     "Sign in to your Radio Raxxla account with " + SIGN_IN_WAYS + " for a "
     "member page of your own - any commander, in the squadron or not."),
)

# A way to support EDSMT that costs a commander nothing extra: the author's
# affiliate link to HCS Voice Packs. Wherever the button is, HCS_WORDS is in
# sight beside it - never only in the note when the mouse rests on it.
HCS_URL = "https://www.hcsvoicepacks.com?sca_ref=4748595.5BP6LlL1r0&sca_source=EDSMT"
HCS_LABEL = "HCS Voice Packs"
HCS_WORDS = ("Voice packs for Elite Dangerous. Affiliate link: Radio Raxxla "
             "earns a commission at no extra cost to you.")
# 1.202: three products beside the store, each the store's own page for it
# with the same reference and label. (name, address, the note on the button)
HCS_PRODUCTS = (
    ("Commander Pass",
     "https://www.hcsvoicepacks.com/products/commander-pass?sca_ref=4748595.5BP6LlL1r0&sca_source=EDSMT",
     "Opens the Commander Pass on the HCS store in your browser. Affiliate link."),
    ("Stream Deck connector",
     "https://www.hcsvoicepacks.com/products/streamdeck-connector?sca_ref=4748595.5BP6LlL1r0&sca_source=EDSMT",
     "Opens the Stream Deck connector on the HCS store in your browser. Affiliate link."),
    ("Mobile connector",
     "https://www.hcsvoicepacks.com/products/hcs-mobile-connector?sca_ref=4748595.5BP6LlL1r0&sca_source=EDSMT",
     "Opens the mobile connector on the HCS store in your browser. Affiliate link."),
)
# 1.202: a place for a code of the author's own at the HCS store, should he
# be given one. Empty until then: nothing about a code is shown, and none is
# made up.
HCS_CODE = ""


def hcs_words(code=None):
    """The words beside the HCS button: as they are, and with the code after
    them when there is one."""
    code = str((HCS_CODE if code is None else code) or "").strip()
    if not code:
        return HCS_WORDS
    return "%s Code at the checkout: %s." % (HCS_WORDS, code)

# The call-out near the top. Most questions after an update are answered by
# a setting, so it is said loudly, once per version.
SETTINGS_CALL = (
    "CHECK THE SETTINGS",
    "Before your first run, look through Settings: your journal folder, the "
    "overlay and its backdrop, hotkeys and HOTAS buttons, voice, the theme "
    "and your Discord channels. New versions add new ones - each has a note "
    "when the mouse rests on it.")
SETTINGS_BUTTON = "Open Settings"

# 1.204: how to make it yours. (title, the Settings tab it opens on, the
# words.) Each button takes the commander straight to that tab; the tab
# names are checked against Settings by the tests.
CUSTOMISE_TITLE = "Make it yours"
CUSTOMISE = (
    ("Easier to read", "Accessibility",
     "Make the text larger, and set the colours, markers and sounds that suit you."),
    ("Colours and look", "Theme",
     "Pick a theme, or match the colours of your in-game HUD."),
    ("The overlay over the game", "Overlay",
     "Choose what shows over the game, where each box sits and how clear it is."),
    ("Keys and buttons", "Keys",
     "Set the hotkeys, the joystick or HOTAS buttons and the chat commands."),
    ("The voice", "Audio",
     "Switch Voice Mode on, pick a voice and a speaking rate, and test it."),
    ("Your rigs", "Rigs",
     "Set how many rigs you run and how they are put down."),
    ("Your records", "Your data",
     "Back up, import and export your finds and sessions."),
)
# The most headlines What's new lists; the rest are a click away.
WHATS_NEW_MOST = 8

# The window at its largest, and the screen it leaves free round it: the
# taskbar and the title bar have to fit as well.
MOST_W, MOST_H = 900, 1000
SCREEN_SPARE_W, SCREEN_SPARE_H = 80, 80
LEAST_W, LEAST_H = 560, 400
# A screen the toolkit cannot measure is taken to be a big one.
UNKNOWN_SCREEN = (2560, 1440)

# The diagram. The top row is where the facts come from and go to; the row
# under it is what EDSMT drives with them. (name, what it is)
TOP_ROW = (("ELITE DANGEROUS", "Journal.log + Status.json"),
           ("EDSMT", "reads, maps, guides"),
           ("COMMUNITY MAP", "edsmt.radioraxxla.com"))
LOW_ROW = (("OVERLAY", "compass, scope, targets"),
           ("MAP & TOOLS", "Find, Where to land, Earnings"),
           ("DISCORD", "session posts"))
DIAGRAM_TAG = "welcome"
# The colours the diagram uses when the palette handed in lacks one: the
# standard cockpit. Never what a theme wears - only what a broken one gets.
FALLBACK = {"PANEL": "#15100b", "RULE": "#3d2404", "ORANGE": "#ff7a18",
            "AMBER": "#ffb545", "MUTED": "#b49b80", "CYAN": "#37c6d4",
            "TEXT": "#e9dccd"}


def _shown(version):
    """1.20000 as 1.2, as the patch notes head it (edonline.shown_version)."""
    text = str(version or "").strip()
    head, dot, tail = text.rpartition(".")
    if not dot or not head.isdigit() or not tail.isdigit() or (int(head), int(tail)) < (1, 20000):
        return text
    return "%s.%s" % (head, tail.rstrip("0") or "0")


def whats_new(notes, version, most=WHATS_NEW_MOST):
    """The headlines of `version` in the patch notes: the bold lead of each
    point under its "## version" heading, in order, at most `most`. A version
    that is not there, or no notes at all, is an empty list."""
    wanted = {"## " + str(version or "").strip(), "## " + _shown(version)}
    found, inside = [], False
    for line in str(notes or "").splitlines():
        if line.startswith("## "):
            if inside:
                break
            inside = line.strip() in wanted
            continue
        if not inside or not line.startswith("- **"):
            continue
        lead = line[4:].split("**", 1)[0].strip().rstrip(".:;,").strip()
        if lead:
            found.append(lead)
        if len(found) >= max(0, int(most)):
            break
    return found


def read_whats_new(path, version, most=WHATS_NEW_MOST):
    """whats_new() from the patch notes file at `path`; nothing, never an
    error, when it cannot be read."""
    try:
        with open(path, encoding="utf-8") as handle:
            return whats_new(handle.read(), version, most)
    except (OSError, UnicodeDecodeError):
        return []


def welcome_due(settings, version):
    """Whether the welcome opens by itself at this start: on every start of a
    version until "Don't show this again" is ticked on it."""
    seen = ""
    if isinstance(settings, dict):
        seen = str(settings.get("welcome_seen_version") or "").strip()
    return seen != str(version or "").strip()


def _whole(value, fallback):
    try:
        number = int(value)
    except (TypeError, ValueError):
        return fallback
    return number if number > 0 else fallback


def welcome_size(screen_w, screen_h):
    """(width, height) for the window on a screen this size: 900 x 1000 at
    most, less on a smaller screen, and never past its edges."""
    screen_w = _whole(screen_w, UNKNOWN_SCREEN[0])
    screen_h = _whole(screen_h, UNKNOWN_SCREEN[1])
    width = min(MOST_W, max(LEAST_W, screen_w - SCREEN_SPARE_W))
    height = min(MOST_H, max(LEAST_H, screen_h - SCREEN_SPARE_H))
    return min(width, screen_w), min(height, screen_h)


def place_over(app_box, size, screen):
    """(x, y) for a window of `size` centred over the app at `app_box`
    (x, y, width, height), moved back on to the screen where centring would
    put any of it off an edge."""
    ax, ay, aw, ah = (_whole(v, 0) if i >= 2 else int(v or 0)
                      for i, v in enumerate(app_box))
    width, height = size
    screen_w = _whole(screen[0], UNKNOWN_SCREEN[0])
    screen_h = _whole(screen[1], UNKNOWN_SCREEN[1])
    x = ax + (aw - width) // 2
    y = ay + (ah - height) // 2
    x = max(0, min(x, screen_w - width))
    y = max(0, min(y, screen_h - height))
    return x, y


# The tour's card (1.10042): this far from the control it is about, and from
# the edges of the screen.
TOUR_GAP = 16
TOUR_UNDER = 12
TOUR_SPARE_RIGHT = 8
TOUR_SPARE_FOOT = 48


def tour_place(card, target, app, screen, keep_clear=()):
    """(x, y) for the tour's card.

    `card` is its (width, height); `target` the control the step is about as
    (x, y, width, height) on the screen, or None; `app` the app window the
    same way; `screen` (width, height); `keep_clear` more boxes the card
    must not cover - the buttons the step's words name.

    Against the app window first and the screen second: beside the control
    (right, then under, left, above) wherever the whole card fits inside the
    window without covering the control or anything in `keep_clear`. A
    control with no room beside it - the map fills the window's side - has
    the card inside the window, in the control's top right corner. With no
    control it is across the middle of the app, a third of the way down."""
    w, h = int(card[0]), int(card[1])
    ax, ay, aw, ah = (int(v) for v in app)
    sw, sh = int(screen[0]), int(screen[1])

    def on_screen(x, y):
        return (max(0, min(int(x), sw - w - TOUR_SPARE_RIGHT)),
                max(0, min(int(y), sh - h - TOUR_SPARE_FOOT)))

    if target is None:
        return on_screen(ax + (aw - w) // 2, ay + (ah - h) // 3)
    # The room there is: the app window, where it is on the screen.
    left, top = max(ax, 0), max(ay, 0)
    right = min(ax + aw, sw - TOUR_SPARE_RIGHT)
    bottom = min(ay + ah, sh - TOUR_SPARE_FOOT)
    boxes = [tuple(int(v) for v in target)] + [tuple(int(v) for v in box)
                                               for box in keep_clear or () if box]
    ux0 = min(box[0] for box in boxes)
    uy0 = min(box[1] for box in boxes)
    ux1 = max(box[0] + box[2] for box in boxes)
    uy1 = max(box[1] + box[3] for box in boxes)
    tx, ty = boxes[0][0], boxes[0][1]

    def along_x(x):
        return max(left, min(x, right - w))

    def along_y(y):
        return max(top, min(y, bottom - h))

    def fits(x, y):
        in_room = x >= left and y >= top and x + w <= right and y + h <= bottom
        clear = x >= ux1 or x + w <= ux0 or y >= uy1 or y + h <= uy0
        return in_room and clear

    for x, y in ((ux1 + TOUR_GAP, along_y(ty)), (along_x(tx), uy1 + TOUR_UNDER),
                 (ux0 - TOUR_GAP - w, along_y(ty)), (along_x(tx), uy0 - TOUR_UNDER - h)):
        if fits(x, y):
            return int(x), int(y)
    return on_screen(along_x(min(ux1, right) - w - TOUR_GAP),
                     along_y(max(uy0, top) + TOUR_GAP))


def donate_buttons(donate_url, kofi_url):
    """[(label, link)] for the support buttons: one per link that is filled
    in, PayPal first. A blank link has no button - and so does anything
    that is not an https address."""
    out = []
    for label, url in (("Donate with PayPal", donate_url), ("Ko-fi", kofi_url)):
        url = str(url or "").strip()
        if url.lower().startswith("https://"):
            out.append((label, url))
    return out


def diagram_boxes(width, height):
    """The six boxes as {name: (x0, y0, x1, y1)}, top row left to right then
    the row under it, with gaps between the columns for the arrows."""
    margin = 6
    gap_x = max(20, min(64, int(width * 0.07)))
    box_w = max(60, (width - 2 * margin - 2 * gap_x) // 3)
    box_h = max(34, (height - 2 * margin) * 2 // 7)
    rows = ((margin, TOP_ROW), (height - margin - box_h, LOW_ROW))
    boxes = {}
    for top, row in rows:
        for column, (name, _what) in enumerate(row):
            x0 = margin + column * (box_w + gap_x)
            boxes[name] = (x0, top, x0 + box_w, top + box_h)
    return boxes


def diagram_arrows(boxes):
    """[(x0, y0, x1, y1, ends)] - ends is "last" or "both". The game into
    EDSMT; EDSMT to the community map and back; EDSMT down to each of the
    three things it drives."""
    gx0, gy0, gx1, gy1 = boxes["ELITE DANGEROUS"]
    ex0, ey0, ex1, ey1 = boxes["EDSMT"]
    cx0, cy0, cx1, cy1 = boxes["COMMUNITY MAP"]
    mid = (ey0 + ey1) / 2.0
    arrows = [(gx1 + 2, mid, ex0 - 2, mid, "last"),
              (ex1 + 2, mid, cx0 - 2, mid, "both")]
    width = ex1 - ex0
    for share, name in ((0.2, "OVERLAY"), (0.5, "MAP & TOOLS"), (0.8, "DISCORD")):
        bx0, by0, bx1, _by1 = boxes[name]
        arrows.append((ex0 + width * share, ey1 + 2, (bx0 + bx1) / 2.0, by0 - 2, "last"))
    return arrows


def _font_px(box_w, box_h, longest):
    """A size in pixels that gets the longest line across a box and both
    lines down it. In pixels, not points, so it measures the same as the
    boxes whatever the screen's scaling: a monospaced character runs a
    little under 0.62 of its size wide."""
    across = (box_w - 14) / (max(1, longest) * 0.62)
    return int(max(8, min(18, across, box_h * 0.26)))


def welcome_diagram(canvas, width, height, theme):
    """Draw HOW IT WORKS on `canvas`, `width` x `height`, in `theme` - a
    palette of the app's colour names (VOID, PANEL, RULE, ORANGE, AMBER,
    MUTED, CYAN...). Replaces what it drew last time. Returns the boxes."""
    colours = dict(FALLBACK)
    if isinstance(theme, dict):
        colours.update({k: v for k, v in theme.items() if k in FALLBACK and v})
    try:
        canvas.delete(DIAGRAM_TAG)
    except Exception:
        pass
    width, height = max(240, int(width)), max(120, int(height))
    boxes = diagram_boxes(width, height)
    names = dict(TOP_ROW + LOW_ROW)
    longest = max(len(text) for pair in TOP_ROW + LOW_ROW for text in pair)
    some_box = next(iter(boxes.values()))
    size = _font_px(some_box[2] - some_box[0], some_box[3] - some_box[1], longest)
    for x0, y0, x1, y1, ends in diagram_arrows(boxes):
        canvas.create_line(x0, y0, x1, y1, fill=colours["ORANGE"], width=2,
                           arrow=ends, arrowshape=(9, 11, 4),
                           tags=(DIAGRAM_TAG, "arrow"))
    for name, (x0, y0, x1, y1) in boxes.items():
        home = name == "EDSMT"
        canvas.create_rectangle(x0, y0, x1, y1, fill=colours["PANEL"],
                                outline=colours["ORANGE"] if home else colours["RULE"],
                                width=2 if home else 1, tags=(DIAGRAM_TAG, "box"))
        # The HUD's corner brackets, a short arm each way at every corner.
        arm = min(10, (x1 - x0) // 6, (y1 - y0) // 3)
        for cx, dx in ((x0, 1), (x1, -1)):
            for cy, dy in ((y0, 1), (y1, -1)):
                canvas.create_line(cx + dx * arm, cy, cx, cy, cx, cy + dy * arm,
                                   fill=colours["AMBER"], width=2,
                                   tags=(DIAGRAM_TAG, "bracket"))
        middle = (x0 + x1) / 2.0
        title = colours["CYAN"] if name == "ELITE DANGEROUS" else \
            colours["ORANGE"] if home else colours["AMBER"]
        canvas.create_text(middle, y0 + (y1 - y0) * 0.36, text=name, fill=title,
                           font=("Consolas", -size, "bold"), tags=(DIAGRAM_TAG, "name"))
        canvas.create_text(middle, y0 + (y1 - y0) * 0.70, text=names[name],
                           fill=colours["MUTED"], font=("Consolas", -max(7, size - 1)),
                           tags=(DIAGRAM_TAG, "what"))
    return boxes
