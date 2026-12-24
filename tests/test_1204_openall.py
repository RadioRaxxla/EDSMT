"""1.204: Open all and Fold all over the systems list in My sites.

Open all opens every system and body in one press, so every location shows;
Fold all folds the lot. The list is read once for that, not once a body: a
book of 1,500 locations opens within its budget. Both buttons are whole and
in reach at every text size and in the smallest window.

    xvfb-run -a -s "-screen 0 1920x1200x24" python3.12 tests/test_1204_openall.py
"""
import faulthandler
import json
import os
import random
import sys
import tempfile
import time

faulthandler.dump_traceback_later(600, exit=True)
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, REPO)
import budgets                # noqa: E402
import waitlib                # noqa: E402

TMP = tempfile.mkdtemp(prefix="edsmt-openall-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["XDG_DATA_HOME"] = os.path.join(TMP, "xdg")
os.environ["HOME"] = TMP
os.environ["EDSMT_BACKUP_DIR"] = os.path.join(TMP, "backup")
os.environ["EDSMT_DOCUMENTS_DIR"] = os.path.join(TMP, "documents")

SHARED = budgets.shared_machine(os.environ)
OPEN_BUDGET_S = 3.0
SITES = 1500
fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else "   <-- %s" % (extra,)))
    if not cond:
        fails.append(label)


import survey as SV           # noqa: E402
import sitetree as STR        # noqa: E402

COLUMNS = ("Gold", "Iridium", "Haematite", "Rhodplumsite")


def fill(store, sites, seed=7):
    """`sites` locations, three deposits each, ten locations to a system."""
    dice = random.Random(seed)
    for n in range(sites):
        system = "Ega Sector %03d" % (n // 10)
        place = {"system": system, "body": "%s A %d" % (system, n % 3 + 1),
                 "location": str(n % 10 + 1), "recorded": "2026-11-01T10:00:00Z"}
        store.locations.append(dict(place, lat=1.0, lon=1.0, radius_m=1e6, commodities="Gold"))
        for k in range(3):
            store.deposits.append(dict(
                place, id="t%d-%d" % (n, k), commodity=dice.choice(COLUMNS),
                rigs=str(dice.randint(1, 6)), density=dice.choice(("Low", "Medium", "High")),
                amount=dice.choice(("Low", "High", "Depleted")), lat=str(1 + k * 0.01), lon="1.0",
                mined="", cycles="2026-10-01=%d" % dice.randint(100, 400) if k == 0 else ""))


print("== read once, the same answers ==")
small = SV.Survey(tempfile.mkdtemp(prefix="edsmt-openall-small-"))
fill(small, 60)


def everything(store, picked=()):
    rows = []
    for system in STR.systems(store, picked):
        rows.append(system)
        for row in STR.ground_rows(STR.grounds(store, system["system"], picked)):
            rows.append(row)
            if row["kind"] == "body":
                rows += STR.fold_rows(store, row["system"], row["body"], ("1", "2", "3"), picked,
                                      {"system": "Ega Sector 001", "body": "Ega Sector 001 A 1",
                                       "lat": 1.0, "lon": 1.02})
    return rows


shelf = getattr(STR, "Shelf", None)
check("the records can be put in order once", shelf is not None)
if shelf is not None:
    check("the list from them is the list from the records, row for row",
          everything(small) == everything(shelf(small)))
    check("  ... and with a commodity ticked", everything(small, ("Gold",))
          == everything(shelf(small), ("Gold",)))

try:
    import tkinter
    tkinter.Tk().destroy()
    HAVE_DISPLAY = True
except Exception as _exc:
    HAVE_DISPLAY = False
    print("  SKIP  the window needs a display (%s)" % _exc)

if HAVE_DISPLAY:
    import overlay as OV
    OV.foreground_is_game = lambda: None
    import edsmt as A
    A.DATA_DIR = os.path.join(TMP, "data")
    os.makedirs(A.DATA_DIR, exist_ok=True)
    A.SETTINGS_FILE = os.path.join(A.DATA_DIR, "settings.json")
    JOURNALS = os.path.join(TMP, "journals")
    os.makedirs(JOURNALS, exist_ok=True)
    with open(A.SETTINGS_FILE, "w", encoding="utf-8") as handle:
        json.dump({"asked_to_share": True, "tour_done": True, "journal_dir": JOURNALS,
                   "welcome_seen_version": A.APP_VERSION, "sites_show_places": True}, handle)
    app = A.EDSMT()
    app.updates.check = lambda *a, **k: None
    app.worker.submit = lambda tag, fn: None
    app.maxsize(4000, 4000)
    app.geometry("1500x950+0+0")
    fill(app.store, SITES)
    app.here = lambda: ("", "")
    win = app.open_sites()
    waitlib.settled(app)
    places = win.places

    def kinds():
        return [places.payload(i)["kind"] for i in range(places.row_count())]

    print("== Open all, Fold all ==")
    buttons = [getattr(win, name, None) for name in ("open_all_button", "fold_all_button")]
    check("both buttons are over the list", all(buttons))
    if all(buttons):
        check("it starts folded, as before", kinds() == ["system"] * 150, len(kinds()))
        began = time.perf_counter()
        buttons[0].invoke()
        app.update_idletasks()
        took = time.perf_counter() - began
        found = kinds()
        check("every system and body open: all %d locations show" % SITES,
              found.count("system") == 150 and found.count("body") == 450
              and found.count("location") == SITES, (found.count("body"), found.count("location")))
        check("the locations themselves are not opened", "deposit" not in found)
        print("        %d rows in %.2f s (budget %.1f s)%s" % (
            len(found), took, OPEN_BUDGET_S, ", not judged here" if SHARED else ""))
        check("within its budget", SHARED or budgets.within(took, OPEN_BUDGET_S), "%.2f s" % took)
        check("only the rows on screen are drawn", len(places.tree.get_children()) < 100)
        first = places.payload(0)
        entry = win.filter_box._entry
        entry.focus_force()
        waitlib.wait_until(lambda: app.focus_get() is entry, app.update, 5.0, "the filter box")
        win.filter_box.insert(0, "Sector 01")
        entry.event_generate("<KeyRelease>", keysym="1")
        waitlib.wait_until(lambda: win.table.row_count() == 100, app.update, 5.0, "the filter")
        check("typing in the filter narrows the sites without reading this list again",
              win.table.row_count() == 100 and places.payload(0) is first, win.table.row_count())
        win.filter_box.delete(0, "end")
        win._paint()
        # One system folded by hand, the rest stay open.
        win.open_place(places.payload(0))
        check("one system still folds by itself", kinds().count("location") == SITES - 10)
        places.yview("moveto", 1.0)
        buttons[1].invoke()
        check("Fold all folds the lot", kinds() == ["system"] * 150 and not win._open)
        check("  ... and the list is at its top", places.yview()[0] == 0.0, places.yview())
        win.filter_box.delete(0, "end")
        win.commodity.set("Iridium")
        buttons[0].invoke()
        check("with a commodity ticked, it opens what the list shows",
              0 < kinds().count("location") < SITES, kinds().count("location"))
        win.commodity.set("Any")
        buttons[1].invoke()

        print("== every text size, and the smallest window ==")
        side = win._places_side

        def whole():
            left = side.winfo_rootx()
            right = min(left + side.winfo_width(), win.winfo_rootx() + win.winfo_width())
            wrong = []
            for button in buttons:
                x = button.winfo_rootx()
                if not button.winfo_ismapped() or x < left or x + button.winfo_width() > right \
                        or button.winfo_width() < button.winfo_reqwidth() \
                        or button.winfo_height() < button.winfo_reqheight():
                    wrong.append((button.cget("text"), x - left, button.winfo_width(),
                                  button.winfo_reqwidth(), right - left))
            if buttons[0].winfo_rootx() + buttons[0].winfo_width() > buttons[1].winfo_rootx():
                wrong.append("they overlap")
            if places.winfo_rooty() < buttons[0].winfo_rooty() + buttons[0].winfo_height():
                wrong.append("over the list")
            return wrong

        for size in [key for key, _label, _factor in A.TX.SIZES]:
            app.apply_text_size(size)
            for words, wide, high in (("full size", 1500, 950), ("smallest", 822, 560)):
                app.geometry("%dx%d+0+0" % (wide, high))
                waitlib.settled(app)
                waitlib.wait_until(lambda: not whole(), app.update, 5.0, "the buttons")
                check("%s text, %s: both whole and in reach" % (size, words), not whole(), whole())
    app.destroy()

print("\nFAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
