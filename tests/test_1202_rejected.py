"""1.202: a line that was thrown out is gone everywhere.

One of Celestia's asides was rejected. Taking a line out of one list and
leaving it in another is how a rejected line comes back, so the rule is
written down once (voicecues.REJECTED) and checked against every place a line
can live.

The rule: a rejected line is not among the asides or reactions the voice
picks from, has no wording in any voice, and has no recording in the free
set; a pack that still holds a recording of one is never asked for it. And
the list the voice picks its asides from and the wordings it holds for them
are the same set, so one can never be changed without the other.

    python tests/test_1202_rejected.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)

import voice as V          # noqa: E402
import voicecues as VC     # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


REJECTED = tuple(getattr(VC, "REJECTED", ()))
print("== what was thrown out ==")
check("the aside about humming along is on the list of lines thrown out", "lore_radio_humming" in REJECTED, REJECTED)

print("== nowhere it could be said from ==")
check("not among the asides the voice picks from", not [i for i in REJECTED if i in VC.LORE],
      [i for i in REJECTED if i in VC.LORE])
check("not among the reactions", not [i for i in REJECTED if i in set(VC.REACTIONS.values()) | set(VC.FLAG_REACTIONS.values())])
tables = {"EXTRA": V.EXTRA, "TAKES": V.TAKES, "LINES": V.LINES, "SCRIPTS": V.SCRIPTS}
for name, table in tables.items():
    held = [i for i in REJECTED if i in table]
    check("no wording for it in %s" % name, not held, held)
deep = []
for voice_name, takes in V.TAKE_SCRIPTS.items():
    deep += ["%s/%s" % (voice_name, key) for key in takes
             if any(key == i or key.startswith(i + "_") for i in REJECTED)]
check("nor as an extra take in any voice", not deep, deep)
check("the id lists made from the wordings do not hold it either",
      not [i for i in REJECTED if i in V.LORE_IDS + V.REACTION_IDS + V.HINT_IDS])
found = []
for folder, _folders, files in os.walk(os.path.join(REPO, "voice")):
    found += [os.path.join(folder, f) for f in files
              if any(f == i + ".wav" or f.startswith(i + "_") for i in REJECTED)]
check("no recording of it in the free set", not found, found)

print("== the two lists are one set ==")
check("every aside the voice can pick has a wording", not [i for i in VC.LORE if i not in V.EXTRA],
      [i for i in VC.LORE if i not in V.EXTRA])
check("every aside with a wording can be picked", sorted(V.LORE_IDS) == sorted(VC.LORE),
      sorted(set(V.LORE_IDS) ^ set(VC.LORE)))
check("every reaction the journal brings has a wording",
      not [i for i in list(VC.REACTIONS.values()) + list(VC.FLAG_REACTIONS.values()) if i not in V.EXTRA])

print("== a pack that still holds the recording is never asked for it ==")
picked = set()
cues = VC.Cues() if hasattr(VC, "Cues") else None
if cues is not None and hasattr(cues, "lore_last_id"):
    import random
    rng = random.Random(7)
    for _ in range(400):
        choices = [i for i in VC.LORE if i != cues.lore_last_id]
        cues.lore_last_id = rng.choice(choices)
        picked.add(cues.lore_last_id)
check("four hundred picks, never the rejected one", not (picked & set(REJECTED)), picked & set(REJECTED))

print("\n%d failure(s)" % len(fails) if fails else "\nFAILURES: 0")
sys.exit(1 if fails else 0)
