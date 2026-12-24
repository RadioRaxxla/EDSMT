"""The map's estimate of the tonnes left in a shared find (1.204).

The community map may send `tonnes_left` with a find. This module says it in
plain words, and only when the map has measured it: a map that sends nothing,
or has not enough to say, adds nothing to the screen. No window, no network.
The commander's own figures come first: where the lines already say what is
left, the map's line is not added.
"""
import tonnesleft as TL

HEADER = "Left (map)"


def measured(value):
    """(low, high) from a `tonnes_left` field, or None when there is nothing
    to show."""
    if not isinstance(value, dict) or value.get("measured") is not True:
        return None
    low, high = value.get("low"), value.get("high")
    if type(low) is not int or type(high) is not int or not 0 <= low <= high or not high:
        return None
    return low, high


def words(value):
    """"about 120 to 180 t", or "" when there is nothing to show."""
    found = measured(value)
    if not found:
        return ""
    low, high = found
    if low == high:
        return "about %d t" % high
    return "about %d to %d t" % (low, high)


def add_line(lines, deposit):
    """A find's detail lines with the map's estimate added. A worked-out find,
    or lines that already say what is left, are handed back as they were."""
    said = words((deposit or {}).get("tonnes_left"))
    if not said or str(deposit.get("amount") or "").strip().lower() == "depleted":
        return lines
    if any(line.startswith(("left:", "est. left:")) for line in lines):
        return lines
    kept = [line for line in lines if line != "tonnes held: %s" % TL.NOT_MEASURED]
    return kept + ["The map estimates %s left" % said]


def column(headers, builder, rows, hidden, after="Density"):
    """(headers, builder) with a "Left (map)" column after `after`, only when
    some row has an estimate to show. `hidden(row)` is True for a row that
    must show a dash: worked out, or the commander has a figure of their own.
    The cells are (text, colour, what to sort on)."""
    if after not in headers or not any(words(row.get("tonnes_left")) for row in rows):
        return headers, builder
    at = headers.index(after) + 1

    def build(row):
        cells = list(builder(row))
        found = measured(row.get("tonnes_left"))
        if found and not hidden(row):
            cell = (words(row.get("tonnes_left")), None, sum(found) / 2.0)
        else:
            cell = ("-", None, -1.0)
        return cells[:at] + [cell] + cells[at:]

    return headers[:at] + [HEADER] + headers[at:], build
