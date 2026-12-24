"""1.204 (row 846): every colour theme matches the shared Radio Raxxla theme file."""
import json
import os
import sys

os.environ["LOCALAPPDATA"] = os.path.join(os.environ.get("TEMP", "."), "edsmt-themesdrift")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import overlay  # noqa: E402

with open(os.path.join(HERE, "themes_shared.json"), encoding="utf-8") as fh:
    shared = json.load(fh)

fails = 0
for name, pal in shared["themes"].items():
    mine = overlay.PALETTES.get(name)
    if mine is None:
        print("FAIL missing theme", name)
        fails += 1
        continue
    for key, val in pal.items():
        if str(mine.get(key, "")).lower() != str(val).lower():
            print("FAIL", name, key, mine.get(key), "!=", val)
            fails += 1
mine_pp = {k: a for k, _p, a in overlay.POWERPLAY}
for row in shared["powerplay"]:
    if mine_pp.get(row["id"], "").lower() != row["accent"].lower():
        print("FAIL powerplay", row["id"])
        fails += 1
print("themes checked:", len(shared["themes"]), "failures:", fails)
sys.exit(1 if fails else 0)
