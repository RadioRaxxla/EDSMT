"""Raw materials held, and when one is full (1.204, row 797).

A Rhino refining by-products past the cap throws them away without a word.
This keeps the commander's raw stock from the journal and says once when a
material reaches its cap, so the commander can trade or discard some.

The stock starts from Materials at login and follows every event that
changes it: MaterialCollected, MaterialDiscarded, MaterialTrade,
EngineerCraft, EngineerContribution, Synthesis and TechnologyBroker. Until
Materials has been seen the stock is not known, and nothing is said.

Plain data; no window, no files.
"""

# The caps by grade, and the raw materials of each grade.
CAPS = {1: 300, 2: 250, 3: 200, 4: 150}
GRADES = {
    1: ("carbon", "iron", "lead", "nickel", "phosphorus", "rhenium", "sulphur"),
    2: ("arsenic", "chromium", "germanium", "manganese", "vanadium", "zinc", "zirconium"),
    3: ("boron", "cadmium", "mercury", "molybdenum", "niobium", "tin", "tungsten"),
    4: ("antimony", "polonium", "ruthenium", "selenium", "technetium", "tellurium", "yttrium"),
}
CAP_OF = {name: CAPS[grade] for grade, names in GRADES.items() for name in names}
# Every event that changes the raw stock.
EVENTS = frozenset(("Materials", "MaterialCollected", "MaterialDiscarded", "MaterialTrade",
                    "EngineerCraft", "EngineerContribution", "Synthesis", "TechnologyBroker"))


def _name(value):
    return str(value or "").strip().lower()


def _count(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


def _raw(category):
    """MaterialCollected says "Raw"; some events say "$MICRORESOURCE_CATEGORY_Raw;"."""
    return "raw" in _name(category)


class RawStock:
    """The raw stock, and the materials that have just filled up."""

    def __init__(self):
        self.stock = {}
        self.known = False
        self._told = set()

    def full(self):
        """Every raw material at its cap now."""
        return sorted(n for n, c in self.stock.items() if n in CAP_OF and c >= CAP_OF[n])

    def _add(self, name, count):
        name = _name(name)
        if name in CAP_OF and count:
            self.stock[name] = max(0, min(CAP_OF[name], self.stock.get(name, 0) + count))

    def feed(self, event):
        """Follow one journal event. Returns the raw materials that have
        reached their cap with this event and have not been told yet."""
        kind = (event or {}).get("event")
        if kind == "Materials":
            self.stock = {}
            for item in event.get("Raw") or []:
                name = _name(item.get("Name"))
                if name in CAP_OF:
                    self.stock[name] = _count(item.get("Count"))
            self.known = True
        elif kind == "MaterialCollected" and _raw(event.get("Category")):
            self._add(event.get("Name"), _count(event.get("Count")))
        elif kind == "MaterialDiscarded" and _raw(event.get("Category")):
            self._add(event.get("Name"), -_count(event.get("Count")))
        elif kind == "MaterialTrade":
            # Received does not always carry a Category; the raw names are
            # unique, so the name alone decides.
            paid, got = event.get("Paid") or {}, event.get("Received") or {}
            self._add(paid.get("Material"), -_count(paid.get("Quantity")))
            self._add(got.get("Material"), _count(got.get("Quantity")))
        elif kind in ("EngineerCraft", "Synthesis", "TechnologyBroker"):
            items = event.get("Ingredients") if kind == "EngineerCraft" else event.get("Materials")
            for item in items or []:
                if isinstance(item, dict):
                    self._add(item.get("Name"), -_count(item.get("Count")))
        elif kind == "EngineerContribution" and _name(event.get("Type")) == "materials":
            self._add(event.get("Material"), -_count(event.get("Quantity")))
        else:
            return []
        if not self.known:
            return []
        now_full = set(self.full())
        # Below the cap again, it may be told again when it fills.
        self._told &= now_full
        fresh = sorted(now_full - self._told)
        self._told |= set(fresh)
        return fresh


def full_words(names):
    """"Raw material full: Iron (300) - trade or discard some, or the Rhino
    throws the next away." for one or more materials."""
    if not names:
        return ""
    shown = ", ".join("%s (%d)" % (n.capitalize(), CAP_OF[n]) for n in names)
    return ("Raw material full: %s - trade or discard some, or what the Rhino "
            "refines next is thrown away." % shown)
