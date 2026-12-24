"""A mining run: what the commander is mining for, and where to sell (1.204).

One question, asked once and remembered: Profit or Merits. Then:

  Profit  the station that pays the most for what is aboard, from the
          prices the app already has.
  Merits  a station in a system where the sale should earn merits for the
          pledged Power, by the rules in powerplay.py and the systems the
          commander's own Powerplay record knows.

The station picked - the recommended one, or one the commander chose from
the list - is what Est. value and Est. merits then use, not the best price
seen anywhere. Every answer says what it does not know: no price in hand,
no pledge in the journal, no system in the record that would count.

Pure logic: no Tk, no network. The window hands in the stations
(sellplan.whole_hold with no limit), the Powerplay record and the learnt
merit rate.
"""
import powerplay as PW
import survey as SV

PROFIT, MERITS = "Profit", "Merits"
GOALS = (PROFIT, MERITS)
SETTING = "mining_run_goal"

ASK = ("Mining for profit or for merits? Pick one and EDSMT suggests where "
       "to sell what is aboard.")
# Said under every Merits answer: the rule in one line, with the ranges
# from powerplay.FORTIFIED_REACH_LY and STRONGHOLD_REACH_LY.
RULE_NOTE = ("Mined goods earn merits when sold in an unoccupied system within "
             "%g Ly of the Fortified system of your Power they were mined in "
             "(%g Ly of a Stronghold), or when mined and sold in the same "
             "system: yours to reinforce it, a rival's to undermine it. Bought "
             "goods, and goods that have been on a fleet carrier, earn none."
             % (PW.FORTIFIED_REACH_LY, PW.STRONGHOLD_REACH_LY))
NO_PRICES = ("No price from the last day for what is aboard - open a commodity "
             "market, or Check prices on Where to sell. Only markets you or "
             "the price check have seen are known.")


def goal_of(value):
    """Profit, Merits, or "" when it has not been answered."""
    text = str(value or "").strip().lower()
    for goal in GOALS:
        if goal.lower() == text:
            return goal
    return ""


def key_of(station):
    """What identifies a station in the list: (system, station) folded."""
    station = station or {}
    return (SV.fold(station.get("system")), SV.fold(station.get("station")))


def _ly(value):
    try:
        return "%.1f Ly" % float(value)
    except (TypeError, ValueError):
        return "distance not known"


def _credits(value):
    return "{:,}".format(int(round(float(value or 0))))


def label(option):
    """One line for the Sell at list."""
    if not option:
        return ""
    text = "%s (%s, %s) - %s Cr" % (option.get("station") or "?",
                                    option.get("system") or "?",
                                    _ly(option.get("distance_ly")),
                                    _credits(option.get("total")))
    if option.get("merits"):
        text += ", ~%s merits" % _credits(option["merits"])
    return text


def options(goal, stations, book=None, rate=None, hold=None, here="", origin=""):
    """The stations that could be the answer, best first, each a copy of
    the station with what selling the hold there does for the Power:

      counts  True or False, or None when it cannot be told (no record,
              no pledge, or the system not in the record)
      merits  the estimate for what counts, or None
      why     the rule's sentence; brief, the same in a few words

    Profit keeps every station, richest first. Merits keeps only stations
    where the sale counts, most merits first, then credits, then nearest."""
    goal = goal_of(goal)
    pledged = book is not None and bool(getattr(book, "power", ""))
    hold = dict(hold or {})
    cache = {}
    out = []
    for station in stations or ():
        row = dict(station)
        row.update(counts=None, merits=None, why="", brief="", rule="")
        if pledged and row.get("system"):
            prices = {p["commodity"]: p["sell"] for p in row.get("parts") or ()}
            system_key = SV.fold(row["system"])
            try:
                seen = PW.assess(book, rate, hold, here, row["system"], prices, origin or None)
            except Exception:
                seen = None
            if seen is not None:
                verdict = seen["verdict"]
                known = verdict["goal"] != PW.UNKNOWN
                row.update(counts=seen["counts"] if known else None,
                           merits=(seen["merits"] or {}).get("merits") if seen["counts"] else None,
                           why=verdict.get("why") or "", brief=verdict.get("brief") or "",
                           rule=verdict["goal"])
                cache[system_key] = row["counts"]
        out.append(row)
    if goal == MERITS:
        out = [row for row in out if row["counts"]]
        out.sort(key=lambda r: (-(r["merits"] or -1), -float(r.get("total") or 0),
                                r.get("distance_ly") is None, r.get("distance_ly") or 0.0))
    return out


def merit_systems(book, origin, here=None, limit=5):
    """Systems in the record where selling goods mined in `origin` should
    count, nearest first - for when no market there has a price yet."""
    if book is None or not getattr(book, "power", "") or not origin:
        return []
    try:
        rows = PW.system_rows(book, origin, here)
    except Exception:
        return []
    return [r for r in rows if r["goal"] in PW.COUNTS][:max(0, int(limit))]


def recommend(goal, choices, picked=None, book=None, origin="", here=None, aboard=True):
    """What the Mining run section says. A dict:

      goal     Profit, Merits or ""
      pick     the station in force (the one chosen, if it is still on the
               list, else the first), or None
      chosen   True when the commander picked it rather than taking the
               suggestion
      options  the list to choose from
      lines    the words, in order
    """
    goal = goal_of(goal)
    out = {"goal": goal, "pick": None, "chosen": False, "options": list(choices or ()),
           "lines": []}
    lines = out["lines"]
    if not goal:
        lines.append(ASK)
        return out
    if not aboard:
        lines.append("Nothing mined aboard yet. Once there is, the best place to "
                     "sell it for %s shows here." % goal.lower())
        if goal == MERITS:
            lines.append(RULE_NOTE)
        return out
    pledged = book is not None and bool(getattr(book, "power", ""))
    if goal == MERITS and not pledged:
        lines.append("No pledge in your journal yet, so EDSMT cannot tell where a "
                     "sale earns merits. The game writes it at login.")
        lines.append(RULE_NOTE)
        return out
    pick = None
    if picked:
        pick = next((o for o in out["options"] if key_of(o) == tuple(picked)), None)
        out["chosen"] = pick is not None
    if pick is None and out["options"]:
        pick = out["options"][0]
    out["pick"] = pick
    if pick is None:
        if goal == PROFIT:
            lines.append(NO_PRICES)
            return out
        places = merit_systems(book, origin, here)
        if places:
            lines.append("Selling should count in %s, but no market price there "
                         "is known yet - open its commodity market, or Check prices."
                         % ", ".join("%s (%s)" % (r["system"], _ly(r["ly"]) if r["ly"]
                                                  is not None else "distance not known")
                                     for r in places))
        else:
            lines.append("No system in your Powerplay record takes this hold for "
                         "merits. The record knows the systems your journals have "
                         "been to; a system you have not visited is not known here.")
        lines.append(RULE_NOTE)
        return out
    took = "Your choice" if out["chosen"] else "Suggested"
    lines.append("%s: sell at %s in %s (%s) - about %s Cr for %d of %d t aboard."
                 % (took, pick.get("station") or "?", pick.get("system") or "?",
                    _ly(pick.get("distance_ly")), _credits(pick.get("total")),
                    int(pick.get("tonnes") or 0), int(pick.get("of") or 0)))
    if pick.get("missing"):
        lines.append("It does not buy %s." % ", ".join(pick["missing"]))
    if goal == MERITS:
        merits = ("About %s merits." % _credits(pick["merits"]) if pick.get("merits")
                  else "The merits are estimated once you have sold a few loads of "
                       "mined cargo while pledged.")
        lines.append("%s %s" % (pick.get("why") or "It should count.", merits))
        lines.append(RULE_NOTE)
    elif pick.get("counts") is True:
        lines.append("It should also earn merits: %s" % (pick.get("brief") or pick.get("rule")))
    elif pick.get("counts") is False:
        lines.append("Selling there earns no merits (%s)." % (pick.get("brief") or "no rule applies"))
    return out


def price_for(pick, name):
    """Credits a tonne the station in force pays for `name`, or 0."""
    for part in (pick or {}).get("parts") or ():
        if SV.fold(part.get("commodity")) == SV.fold(name):
            return int(part.get("sell") or 0)
    return 0


def basis(pick, kinds):
    """What Est. value rests on, in a few words, when a station is in force.
    `kinds` is the set of how each unsold tonne was priced: "run" at that
    station, or the app's own ("fresh", "stale", "average")."""
    if not pick:
        return ""
    where = "at %s (%s), where this run sells" % (pick.get("station") or "?",
                                                 pick.get("system") or "?")
    others = set(kinds or ()) - {"run"}
    if not others:
        return where
    return where + "; what it does not buy at the best price known"


def unsold_merits(rate, lines, sold, pick):
    """Merits the tonnes not yet sold should earn at the station in force,
    or None when that cannot be told (no station, or whether a sale there
    counts is not known) - the caller keeps its own estimate then.

    A station where the sale counts for nothing: 0. One where it counts:
    each commodity it buys at its price there, at its own learnt rate; what
    it does not buy at what a tonne of it was paid in the commander's own
    sales."""
    if not pick or pick.get("counts") is None:
        return None
    if rate is None:
        return None
    try:
        if not rate.per_credit():
            return None
    except Exception:
        return None
    if pick.get("counts") is False:
        return 0.0
    sold = {SV.fold(k): int(v or 0) for k, v in dict(sold or {}).items()}
    total = 0.0
    for line in lines or ():
        name = line.get("commodity")
        left = max(0, int(line.get("tonnes") or 0) - sold.get(SV.fold(name), 0))
        if not left:
            continue
        price = price_for(pick, name)
        each_rate = rate.per_credit(name) or rate.per_credit()
        if price and each_rate:
            total += left * price * each_rate
            continue
        each = rate.per_tonne(name) if hasattr(rate, "per_tonne") else None
        if each:
            total += left * each
    return total
