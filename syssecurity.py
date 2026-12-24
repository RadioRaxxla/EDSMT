"""A system's security, in the game's own words (1.204).

The game writes a system's security into the journal as a symbol each time a
commander arrives. `word` turns it into what the galaxy map says: High,
Medium or Low, the same three with Criminal for a system criminals run,
Un-policed or Lawless. `Book` keeps it for the systems seen, and whether the
commander is wanted in the one they are in. The rest puts it beside a price.
No window here, and no file.
"""

WORDS = {"system_security_high": "High", "system_security_medium": "Medium",
         "system_security_low": "Low",
         "galaxy_map_security_high_criminal": "High Criminal",
         "galaxy_map_security_medium_criminal": "Medium Criminal",
         "galaxy_map_security_low_criminal": "Low Criminal",
         "galaxy_map_info_state_anarchy": "Un-policed",
         "galaxy_map_info_state_lawless": "Lawless"}
ORDER = ("High", "Medium", "Low", "High Criminal", "Medium Criminal",
         "Low Criminal", "Un-policed", "Lawless")
EVENTS = {"Location", "FSDJump", "CarrierJump", "Docked"}
MOST = 5000

HEADER = "Security"
CRIMINAL_TIP = ("A Criminal system. Its enforcers may stop a ship with a "
                "valuable hold, and are less likely to when you stand well "
                "with the faction in charge.")
SELL_NOTE = ("Criminal: that station is in a Criminal system. Its enforcers "
             "may stop a ship with a valuable hold.")
WANTED_LINE = ("You are wanted in %s with %d t of mined cargo aboard. A "
               "station here may turn you away until it is paid off.")


def word(symbol):
    """The game's words for a SystemSecurity symbol, or "". Case is ignored:
    the game writes one of them with a stray capital."""
    return WORDS.get(str(symbol or "").strip().strip("$;").lower(), "")


def is_criminal(security):
    return str(security or "").endswith("Criminal")


def _key(system):
    return " ".join(str(system or "").split()).lower()


class Book:
    """Each system's security as the journal gave it, newest kept, and
    whether the commander is wanted where they are now."""

    def __init__(self):
        self.known = {}
        self.system = ""
        self.wanted = False

    def see(self, event):
        """One journal event of EVENTS."""
        name, system = event.get("event"), str(event.get("StarSystem") or "")
        if not system:
            return
        self.system = system
        # Written only when it is true, so its absence on arriving says no.
        self.wanted = event.get("Wanted") is True
        said = word(event.get("SystemSecurity"))
        if said and name != "Docked":
            self.known.pop(_key(system), None)
            self.known[_key(system)] = said
            if len(self.known) > MOST:
                self.known.pop(next(iter(self.known)))

    def of(self, row_or_system):
        """The security of a system, or of a price row's system: what your own
        journal said, else what the row came with."""
        row = row_or_system if isinstance(row_or_system, dict) else {"system": row_or_system}
        said = str(row.get("security") or "")
        return self.known.get(_key(row.get("system")), said if said in ORDER else "")


def wanted_line(book, tonnes):
    """What to say on arriving wanted with something mined aboard, or ""."""
    if book is None or not book.wanted or not book.system or tonnes <= 0:
        return ""
    return WANTED_LINE % (book.system, tonnes)


def column(headers, builder, rows, of, after="Demand"):
    """(headers, builder) with a Security column after `after`, only when some
    row's is known. What a Criminal system means is that cell's tip."""
    if after not in headers or not any(of(row) for row in rows):
        return headers, builder
    at = headers.index(after) + 1

    def build(row):
        cells = list(builder(row))
        said = of(row)
        rank = ORDER.index(said) if said else len(ORDER)
        cell = (said, None, rank, "%s. %s" % (said, CRIMINAL_TIP)) if is_criminal(said) \
            else (said or "-", None, rank)
        return cells[:at] + [cell] + cells[at:]

    return headers[:at] + [HEADER] + headers[at:], build
