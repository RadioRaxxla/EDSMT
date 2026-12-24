"""Features marked Beta (1.204).

A feature on this list has passed its checks but has not yet been tried in
play. The app shows the mark on one label of each, the guide lists them under
"Beta features" and the patch notes carry "(Beta)" on their lines.

The mark is joined on with " · ": a shown text is already split there before
it is put into another language, so a marked label needs no words of its own.
"""

MARK = "Beta"
JOIN = " · "

# (key, the name the guide gives it), in the guide's order.
BETA = (
    ("spoken_orders", "Spoken orders"),
    ("deck_buttons", "Stream Deck buttons and the ready-made profile"),
    ("key_deposit_out", "The key for a worked-out deposit"),
    ("key_worked_out", "The key that reports a location as worked out"),
    ("key_seen", "The key that notes a commodity as seen here"),
    ("edsm", "Your flight log to EDSM"),
    ("twitch", "Twitch for streamers: markers, clips, chat, predictions, polls, the title, alerts, crew credit and channel point rewards"),
    ("streaming", "The pages for OBS, the session goal bar, a second PC and a second screen"),
    ("discord", "EDSMT in the Radio Raxxla Discord"),
    ("webhook_worked", "A Discord webhook's Worked out post"),
    ("webhook_daily", "A Discord webhook's Daily summary"),
    ("badges", "Badges"),
    ("vr_scope", "The boxes in your headset"),
    ("headset_notes", "Notes in a VR headset"),
    ("many_systems", "Find's Many systems search, around a system or along a route"),
    ("mining_run", "Mining run"),
    ("mining_missions", "Mining missions"),
    ("rig_recharge", "The reminder that a rig needs recharging"),
    ("rig_less", "The line for a deposit that gives less each time"),
    ("rigs_left", "The count of rigs left to place"),
    ("rig_gone", "The Rig gone button, and the word when the rig rings are too small to see"),
    ("regrowth", "Regrowth times from your own records"),
    ("under_fire", "The word when you return to where you were shot at"),
    ("ship_pips", "The reminder about the ship's pips"),
    ("scanner_swept", "Counting only the ground your scanner swept"),
    ("bearing", "A signal's centre from a bearing"),
    ("rig_picture", "Rig planner from a picture"),
    ("ship_down", "Where to set the ship down"),
    ("ship_stops", "Where to land to scan a whole location"),
    ("map_turn", "The map that turns with you"),
    ("map_hold", "Hold the map still on the signal"),
    ("centre_line", "The thin centre line over the game"),
    ("ref_card", "The reference card over the game"),
    ("step_aside", "The overlay stepping aside for maps and panels"),
    ("refine_auto", "Mark the refine spot without asking"),
    ("radio", "The Radio Raxxla player"),
    ("music", "Music states, for support"),
    ("wing", "What the wing link adds: tonnes together, survey centre and border, swept ground"),
    ("text_size", "Text sizes above Small"),
    ("languages", "German, French, Spanish and Russian"),
)
KEYS = tuple(key for key, _name in BETA)
NAMES = dict(BETA)


def is_beta(key):
    """True for a feature on the list."""
    return key in NAMES


def tag(text):
    """The text with the Beta mark on the end. Never put on twice."""
    text = str(text)
    if text.endswith(JOIN + MARK):
        return text
    return text + JOIN + MARK
