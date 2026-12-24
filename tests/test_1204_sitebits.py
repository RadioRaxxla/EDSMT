"""1.204: a site's running total of each mineral, several seen materials
ticked at once, terrain set in one press, and terrain on the shared line.

    xvfb-run -a python tests/test_1204_sitebits.py
"""
import json
import os
import subprocess
import sys
import tempfile

TMP = tempfile.mkdtemp(prefix="edsmt-sitebits-")
os.environ["LOCALAPPDATA"] = TMP
os.environ["HOME"] = TMP
os.environ["EDSMT_BACKUP_DIR"] = os.path.join(TMP, "b")
os.environ["EDSMT_DOCUMENTS_DIR"] = os.path.join(TMP, "d")
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)

import sitetree as STR
import survey as SV

fails = []


def check(name, ok, detail=""):
    print("  %s  %s%s" % ("ok  " if ok else "FAIL", name,
                          "" if ok else "   <-- %r" % (detail,)))
    if not ok:
        fails.append(name)


print("\n-- what a site has given, mineral by mineral")
store = SV.Survey(os.path.join(TMP, "store"))


def mark(commodity, mined="", cycles="", location="2", **more):
    return store.add_deposit(system="Ega", body="Ega 1", location=location,
                             commodity=commodity, mined=mined, cycles=cycles,
                             lat="10.0", lon="20.0", **more)


check("nothing mined: nothing to say", STR.given_text(STR.given(store, "Ega", "Ega 1", "2")) == "")
mark("Monazite", SV.pack_counts({"Monazite": 40, "Gold": 3}), "2026-10-01=100;2026-11-01=25")
mark("Monazite", SV.pack_counts({"Monazite": 10}))
mark("Gold", SV.pack_counts({"Gold": 200}))
mark("Gold", SV.pack_counts({"Gold": 999}), location="3")
got = STR.given(store, "Ega", "Ega 1", "2")
check("every deposit together, earlier workings and by-products in, the next signal out",
      got == {"Gold": 203, "Monazite": 175}, got)
check("said with the most first", STR.given_text(got) == "Given so far: Gold 203t, Monazite 175t",
      STR.given_text(got))

print("\n-- terrain on the shared line")
import edsmt as A

flat = {"system": "Ega", "body": "Ega 1", "location": "2", "commodity": "Gold", "rigs": "4",
        "amount": "High", "density": "", "lat": "10.5", "lon": "-20.25"}
rough = dict(flat, terrain="Not drivable")
line = A.share_line(rough)
check("no terrain: the line as it was", "terrain" not in A.share_line(flat), A.share_line(flat))
check("terrain is said at the end", line.endswith("terrain Not drivable"), line)
finds, bad = A.read_share_lines(line)
check("read back with it", bad == 0 and finds[0].get("terrain") == "Not drivable"
      and finds[0]["lat"] == "10.500000", (finds, bad))
check("a line without it has none", "terrain" not in A.read_share_lines(A.share_line(flat))[0][0])
odd = A.read_share_lines(A.share_line(flat) + " terrain Bouncy")[0]
check("a word that is no terrain is not taken", odd and "terrain" not in odd[0], odd)
took = SV.Survey(os.path.join(TMP, "took"))
A.take_share_lines(took, line)
check("pasted in, the deposit has it", took.deposits[0]["terrain"] == "Not drivable", took.deposits)

# The reader as it was before this: it must take the new line whole.
try:
    old = subprocess.run(["git", "-C", REPO, "show", "v1.203:edsmt.py"], capture_output=True,
                         encoding="utf-8", check=True).stdout
except (OSError, subprocess.CalledProcessError):
    old = ""
if old:
    import ast
    wanted = ("read_pair", "read_share_lines", "_import_rigs", "_import_number",
              "_PAIR_NUMBER", "SHARE_TAG")
    body = [n for n in ast.parse(old).body
            if getattr(n, "name", "") in wanted
            or any(getattr(t, "id", "") in wanted for t in getattr(n, "targets", []))]
    space = dict(vars(A))
    exec(compile(ast.Module(body=body, type_ignores=[]), "v1.203", "exec"), space)
    finds, bad = space["read_share_lines"](line)
    plain = space["read_share_lines"](A.share_line(flat))[0]
    check("the older reader takes the new line exactly as the old one", bad == 0 and finds == plain,
          (finds, bad))

if os.environ.get("DISPLAY") or os.name == "nt":
    print("\n-- the windows")
    A.DATA_DIR = os.path.join(TMP, "data")
    os.makedirs(A.DATA_DIR, exist_ok=True)
    A.SETTINGS_FILE = os.path.join(A.DATA_DIR, "settings.json")
    with open(A.SETTINGS_FILE, "w", encoding="utf-8") as handle:
        json.dump({"asked_to_share": True, "welcome_seen_version": A.APP_VERSION,
                   "tour_done": True, "journal_dir": TMP, "overlay_enabled": False}, handle)
    app = A.EDSMT()
    app.updates.check = lambda *a, **k: None
    app.speak = lambda *a, **k: None
    app.update()
    try:
        app.store.set_location("Ega", "Ega 1", "2", commodities=["Monazite", "Odd stone"])
        dep = app.store.add_deposit(system="Ega", body="Ega 1", location="2", commodity="Gold",
                                    mined=SV.pack_counts({"Gold": 12}), lat="10.0", lon="20.0")
        app.here = lambda: ("Ega", "Ega 1")
        app.signal = lambda: "2"

        # terrain in one press
        menu = app.terrain_menu(app, dep)
        labels = [menu.entrycget(i, "label") for i in range(menu.index("end") + 1)]
        check("every terrain, and none", [x.lstrip(A.TICK_MARK + " ") for x in labels]
              == list(SV.TERRAIN_TIERS) + ["not recorded"], labels)
        menu.invoke(2)
        app.update()
        now = next(d for d in app.store.deposits if d["id"] == dep["id"])
        check("one press sets it", now["terrain"] == SV.TERRAIN_TIERS[2], now["terrain"])
        check("and the menu ticks it", app.terrain_menu(app, now).entrycget(2, "label")
              .startswith(A.TICK_MARK))
        app.refresh_deposits()
        app.update()

        def walk(widget):
            yield widget
            for child in widget.winfo_children():
                yield from walk(child)
        rows = [w for w in walk(app.deposit_list) if isinstance(w, A.ctk.CTkButton)
                and "Gold" in str(w.cget("text"))]
        check("the row in the main list answers a right click",
              rows and rows[0]._canvas.bind("<Button-3>"), rows)

        win = A.SitesWindow(app)
        app.update()
        texts = [t for t, _c, _p in win._deposit_buttons({"deposit": now})]
        check("My sites: terrain on the deposit's buttons", "terrain..." in texts, texts)
        win._from_places = True
        win._place = {"system": "Ega", "body": "Ega 1", "signal": "2"}
        win._paint_deposits()
        app.update()
        check("My sites: the running total is under the heading",
              "Given so far: Gold 12t" in win.detail_title.cget("text"),
              win.detail_title.cget("text"))
        table = win.deposits
        made = []
        real = A.tk.Menu.tk_popup
        A.tk.Menu.tk_popup = lambda self, *a: made.append(self)
        try:
            table._menu(type("E", (), {"x_root": 0, "y_root": 0,
                                       "y": table.tree.bbox(table.tree.get_children()[0])[1] + 3,
                                       "x": 5})())
        finally:
            A.tk.Menu.tk_popup = real
        kinds = [made[0].type(i) for i in range(made[0].index("end") + 1)] if made else []
        check("right click there: terrain opens its choices", "cascade" in kinds, kinds)
        win.destroy()

        # ticking several seen materials
        row = app.store.location("Ega", "Ega 1", "2")
        edit = A.EditLocationWindow(app, row)
        app.update()
        check("what is listed already is ticked", edit.seen.suggest.picked() == ["Monazite"],
              edit.seen.suggest.picked())
        for name in ("Gold", "Silver"):
            edit.seen.suggest.pick(name)
        listed = edit.offers.get("1.0", "end").strip()
        check("ticks go into the list, what was typed stays",
              listed == "Monazite, Odd Stone, Gold, Silver", listed)
        edit.seen.suggest.pick("Monazite")
        check("unticked comes out",
              edit.offers.get("1.0", "end").strip() == "Odd Stone, Gold, Silver",
              edit.offers.get("1.0", "end"))
        edit.offers.insert("end", ", Ruby")
        edit.sync_seen()
        check("typed in the list shows ticked", "Ruby" in edit.seen.suggest.picked(),
              edit.seen.suggest.picked())
        edit.save()
        app.update()
        saved = app.store.offered(app.store.location("Ega", "Ega 1", "2"))
        check("Save keeps them all", saved == ["Odd Stone", "Gold", "Silver", "Ruby"], saved)
    finally:
        app.destroy()

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
