"""1.204: a value of a deposit is changed where the My sites table shows it.

    python tests/test_1204_tableedit.py
"""
import io
import json
import os
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
TMP = tempfile.mkdtemp(prefix="edsmt-tableedit-")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "appdata")
os.environ["XDG_DATA_HOME"] = os.path.join(TMP, "xdg")
os.environ["HOME"] = TMP

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else "   <-- %r" % (extra,)))
    if not cond:
        fails.append(label)


try:
    import depositedit as DE
except ImportError as exc:
    print("  FAIL  depositedit is there   <-- %s" % exc)
    print("\nFAILURES: 1")
    sys.exit(1)

print("== the check ==")
keep = lambda name: name.title()
check("rigs tidied", DE.check({"rigs": " 3.0 "}, 12, keep) == ({"rigs": "3"}, ""))
check("blank rigs allowed", DE.check({"rigs": ""}, 12, keep) == ({"rigs": ""}, ""))
for bad in ("many", "13", "-1", "inf", "nan"):
    got, why = DE.check({"rigs": bad}, 12, keep)
    check("rigs %r refused" % bad, got is None and why, (got, why))
check("a commodity is filed by its name", DE.check({"commodity": "gold"}, 12, keep)[0] == {"commodity": "Gold"})
check("a signal cannot be blank", DE.check({"location": ""}, 12, keep)[0] is None)
check("only what is given is looked at", DE.check({"amount": "Low"}, 12, keep) == ({"amount": "Low"}, ""))

import edsmt as A  # noqa: E402

os.makedirs(os.path.dirname(A.SETTINGS_FILE), exist_ok=True)
with open(A.SETTINGS_FILE, "w", encoding="utf-8") as handle:
    json.dump({"asked_to_share": True, "welcome_seen_version": A.APP_VERSION,
               "journal_dir": TMP}, handle)
app = A.EDSMT()
app.settings["tools_as_tabs"] = False
app.updates.check = lambda *a, **k: None
app.tick = lambda: None
sent = []
app.share = lambda record, tonnes=None: sent.append(dict(record))


def pump(seconds=0.1):
    end = time.time() + seconds
    while True:
        app.update_idletasks()
        app.update()
        if time.time() >= end:
            break
        time.sleep(0.01)


ids = []
for n, (system, commodity) in enumerate((("Made Up 1", "Platinum"), ("Made Up 2", "Painite"),
                                         ("Made Up 2", "Gold"))):
    row = app.store.add_deposit(system=system, body=system + " 2 a", location="1",
                                commodity=commodity, rigs="4", amount="High", density="Medium",
                                lat="%.4f" % (10 + n * 0.01), lon="20.0", cmdr="Bea Quarry")
    ids.append(row["id"])
win = A.SitesWindow(app)
top = win.winfo_toplevel()
top.geometry("1400x800+10+10")
pump(0.8)
site = [i for i, s in enumerate(win._rows) if s["system"] == "Made Up 2"][0]
win.scroller.pick(site)
pump(0.3)
table = win.deposits
cells = table.cell_edit
COL = {name: i for i, name in enumerate(A.DEPOSIT_HEADERS)}


def saved(deposit_id):
    return next(d for d in app.store.deposits if d["id"] == deposit_id)


def row_of(deposit_id):
    return [i for i in range(table.row_count()) if table.payload(i)["id"] == deposit_id][0]


def double(deposit_id, name):
    index = row_of(deposit_id)
    table.scroll_to(index)
    pump()
    box = table.tree.bbox(table._items[index - table._offset], "c%d" % COL[name])
    x, y = box[0] + box[2] // 2, box[1] + box[3] // 2
    for event in ("<ButtonPress-1>", "<ButtonRelease-1>", "<ButtonPress-1>"):
        table.tree.event_generate(event, x=x, y=y)
    pump(0.3)


def key(name):
    cells.box().focus_force()
    cells.box().event_generate(name)
    pump(0.3)


def typed(text):
    cells.box().set(text)


third = ids[2]
print("== on screen ==")
check("the deposits of the picked site are listed", table.row_count() == 2, table.row_count())
double(third, "Amount")
check("a double-click on Amount opens a box there",
      cells.current is not None and cells.box().winfo_ismapped() and cells.box().get() == "High")
typed("Low")
key("<Return>")
check("Enter saves it", saved(third)["amount"] == "Low", saved(third)["amount"])
check("with the Amount history line", "Amount Low (was High)" in saved(third).get("notes", ""), saved(third).get("notes"))
check("and shares it", sent and sent[-1]["amount"] == "Low")
check("the box has gone", cells.current is None and not cells.box(COL["Amount"]).winfo_ismapped())
check("the same site and deposit stay picked",
      win._site["system"] == "Made Up 2" and table.focus_row()["id"] == third,
      (win._site and win._site["system"], table.focus_row() and table.focus_row()["id"]))
check("the table shows the new value", table.cell_text(row_of(third), COL["Amount"])[0] == "Low")

count = len(sent)
double(third, "Density")
typed("High")
key("<Escape>")
check("Escape cancels", saved(third)["density"] == "Medium" and len(sent) == count and cells.current is None)

double(third, "Density")
typed("High")
table.tree.focus_force()
pump(0.5)
check("leaving saves", saved(third)["density"] == "High" and cells.current is None, saved(third)["density"])

count = len(sent)
double(third, "Density")
key("<Return>")
check("unchanged is not saved or sent", len(sent) == count and cells.current is None)

double(third, "Rigs")
typed("99")
key("<Return>")
check("a refused value stays in the box, unsaved", saved(third)["rigs"] == "4" and cells.current is not None
      and "up to 12" in win.status.cget("text"), (saved(third)["rigs"], win.status.cget("text")))
typed("6")
key("<Return>")
check("then a good one saves", saved(third)["rigs"] == "6", saved(third)["rigs"])
double(third, "Rigs")
typed("lots")
table.tree.focus_force()
pump(0.5)
check("leaving a refused value says it was not saved",
      saved(third)["rigs"] == "6" and cells.current is None and "Not saved" in win.status.cget("text"),
      win.status.cget("text"))

double(third, "Amount")
double(third, "Density")
check("another cell opens in its place", cells.current and cells.current[1] == COL["Density"]
      and not cells.box(COL["Amount"]).winfo_ismapped())
key("<Escape>")

print("== what the double-click did before ==")
ran = []
win.edit_deposit = lambda deposit: ran.append("edit")
win.guide_far = lambda deposit: ran.append("guide")
win.guide_to = lambda deposit: ran.append("guide")
for name in ("Commodity", "Mined", "Marked"):
    del ran[:]
    double(third, name)
    check("on %s it does what it did" % name, ran and cells.current is None, ran)

menu_words = []
import tkinter as tk  # noqa: E402
menu = tk.Menu(table, tearoff=0)
cells.add_to(menu, 0)
menu_words = [menu.entrycget(i, "label") for i in range(menu.index("end") + 1)]
check("the row menu offers each", menu_words == ["edit Commodity here", "edit Rigs here",
                                                 "edit Amount here", "edit Density here"], menu_words)
menu.invoke(0)
pump(0.3)
typed("Osmium")
index = cells.current and row_of(cells.current[0]["id"])
changed = cells.current[0]["id"]
key("<Return>")
check("the commodity saves from the menu", saved(changed)["commodity"] == "Osmium", saved(changed)["commodity"])

app.destroy()
with io.open(os.path.join(HERE, "run_all.py"), encoding="utf-8") as handle:
    check("this file is in the list", "test_1204_tableedit.py" in handle.read())
print("\nFAILURES: %d" % len(fails))
for label in fails:
    print("  - " + label)
sys.exit(1 if fails else 0)
