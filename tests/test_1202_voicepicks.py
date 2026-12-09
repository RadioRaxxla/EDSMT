"""1.202: more ways of saying things - the take counts, the picks and the asides.

Celestia's pack grew by 129 recordings: later takes of lines that had two or
three, a third to fifth Chatty wording of her reactions and reminders, and
twelve new lore asides. The files and their words are checked where her pack
is kept; here, what needs no pack: each Chatty wording sits at the number of
its file, no wording moved, the new asides are chosen from like the old, and
a take is never one of the last two said.

    python tests/test_1202_voicepicks.py
"""
import os
import random
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)

import voice as VO          # noqa: E402
import voicecues as VC      # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


print("== the Chatty wordings sit at the number of their files ==")
# chatty/<id>-<n>.wav is the n-th wording of <id> (the first is the Normal
# one): what each line had before, and the numbers of the files added.
BEFORE = {"react_launch_srv": 2, "react_dock_srv": 2, "react_srv_destroyed": 2, "react_touchdown": 2,
          "react_liftoff": 2, "react_mining_body": 2, "react_big_sale": 2, "react_hold_full": 2,
          "react_overheat": 2, "react_low_fuel": 2, "react_scooping": 2, "react_jump": 2,
          "react_died": 2, "react_wing_join": 2, "hint_deploy_srv": 2, "hint_dismiss_ship": 2,
          "hint_recall_ship": 2, "hint_transfer_cargo": 2, "hint_board_ship": 2, "hint_handbrake": 2}
NOW = {i: 4 for i in BEFORE if i.startswith("react_")}
NOW["react_mining_body"] = 5
NOW.update({i: 3 for i in BEFORE if i.startswith("hint_")})
check("every reaction and reminder is listed", set(BEFORE) == set(VO.REACTION_IDS) | set(VO.HINT_IDS),
      set(BEFORE) ^ (set(VO.REACTION_IDS) | set(VO.HINT_IDS)))
check("each has the number of wordings its files make it",
      all(len(VO.EXTRA[i]) == n for i, n in NOW.items()), {i: len(VO.EXTRA[i]) for i in NOW if len(VO.EXTRA[i]) != NOW[i]})
check("the words of the older files did not move",
      VO.EXTRA["react_jump"][:2] == ("New system. [curious] Ooh, let me look.", "Jump complete. The Void's a little different here.")
      and VO.EXTRA["hint_handbrake"][:2] == ("Handbrake first. \"Apply handbrake\".", "Pin's here. \"Apply handbrake\", then drop it.")
      and VO.EXTRA["react_mining_body"][0].startswith("[curious] Mining locations down there"))
check("take_count says how many a line has (Chatty picks among them)",
      VO.take_count("react_mining_body", "celestia") == 5 and VO.take_count("hint_board_ship", "celestia") == 3
      and VO.take_count("react_died", "celestia") == 4)
check("a Chatty take is its wording: take 3 of a reminder",
      VO.script("hint_board_ship", "celestia", "chatty", 3) == 'Rigs are home. "Board the ship", and off we go.')

print("== twelve more asides, chosen like the others ==")
# One of the first sixteen was thrown out later in 1.202 (voicecues.REJECTED).
check("sixteen asides before, twelve more, less the one thrown out: twenty-seven, one wording each, none twice",
      len(VO.LORE_IDS) == 28 - len(VC.REJECTED) and len(set(VO.LORE_IDS)) == len(VO.LORE_IDS)
      and all(len(VO.EXTRA[i]) == 1 for i in VO.LORE_IDS), len(VO.LORE_IDS))
check("the ones the app chooses from are the ones she has",
      sorted(VC.LORE) == sorted(VO.LORE_IDS), sorted(set(VC.LORE) ^ set(VO.LORE_IDS)))
c = VC.Cues(seed=7)
said, t = [], 1000.0
while t < 1000.0 + 480 * 200:
    line = c.due(t, chatty=True)
    if line:
        said.append(line)
        c.spoke(t)
    t += 5.0
asides = [x for x in said if x.startswith("lore_")]
check("over a long idle run every aside comes up", set(asides) == set(VC.LORE), sorted(set(VC.LORE) - set(asides)))
check("and never the same one twice running", all(a != b for a, b in zip(asides, asides[1:])))
check("each aside is plain ASCII with only her acting directions in brackets",
      all(w.isascii() and set(re.findall(r"\[([^\]]*)\]", w)) <= {"curious", "sighs", "scoffs", "giggles", "laughs"}
          for i in VO.LORE_IDS for w in VO.EXTRA[i]))

print("== a take is never one of the last two said ==")
rng = random.Random(1202)
for count in (1, 2, 3, 4, 5, 6):
    recent, picks, ok = [], [], True
    for _ in range(500):
        n = VO.pick_number(count, recent, rng)
        ok = ok and 1 <= n <= count and (count == 1 or n not in recent[-min(2, count - 1):])
        picks.append(n)
        recent.append(n)
        del recent[:-VO.TAKES_REMEMBERED]
    check("%d take%s: in range, never one of the last two, all come up" % (count, "" if count == 1 else "s"),
          ok and set(picks) == set(range(1, count + 1)), sorted(set(picks)))
sp = VO.Speaker.__new__(VO.Speaker)
sp._last_take, sp._random = {}, random.Random(3)
got = [sp.pick_take("react_mining_body", "celestia", "chatty") for _ in range(400)]
check("the speaker's Chatty pick: five takes, never one of the last two",
      all(got[i] not in got[max(0, i - 2):i] for i in range(len(got))) and set(got) == {1, 2, 3, 4, 5}, sorted(set(got)))
got = [sp.pick_take("react_died", "celestia", "chatty") for _ in range(400)]
check("four takes: the same", all(got[i] not in got[max(0, i - 2):i] for i in range(len(got))) and set(got) == {1, 2, 3, 4})
check("Normal and Short are always take one", {sp.pick_take("react_died", "celestia", d) for d in ("normal", "short")} == {1})
sp._last_take = {"online": 3}
check("a memory kept as a single take (older state) still works",
      sp.pick_take("online", "celestia", "chatty") != 3)

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
