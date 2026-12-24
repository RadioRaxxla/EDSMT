"""What a deposit's fields may hold when they are edited (1.204).

The Edit window and the My sites table save through the same check, so a
value one of them refuses the other refuses too. Nothing here touches Tk.
"""


def check(changes, site_rigs, remember):
    """(changes tidied for saving, "") or (None, why not). Only the fields
    given are looked at. `remember` takes a commodity's name and gives the
    one to file."""
    changes = {key: str(value).strip() for key, value in changes.items()}
    if "location" in changes and not changes["location"]:
        return None, "A deposit has to belong to a signal."
    if changes.get("rigs"):
        try:
            rigs = int(float(changes["rigs"]))
        except (ValueError, OverflowError):
            return None, "Rigs must be a number, or blank."
        if not 0 <= rigs <= site_rigs:
            return None, "A site takes up to %d rigs." % site_rigs
        changes["rigs"] = str(rigs)
    if changes.get("commodity"):
        changes["commodity"] = remember(changes["commodity"])
    return changes, ""
