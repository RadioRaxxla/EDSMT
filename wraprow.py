"""A row of filters or buttons that wraps when it is narrow (1.204).

The row is left as its window packed it while everything fits. When it does
not, the same controls go onto a second line, and a third, so none is cut
off; a label goes with the control it names. It is all measured in the
pixels on screen, so a change of text size or of Windows' scaling is just
another change of width.
"""
import tkinter as tk

import customtkinter as ctk

import cardflow

LINE_GAP = 4


def _across(value):
    """What a pack padx adds up to: a number, or a pair."""
    parts = value if isinstance(value, (tuple, list)) else str(value).split()
    try:
        numbers = [float(str(p)) for p in parts]
    except ValueError:
        return 0
    if not numbers:
        return 0
    return int(numbers[0] * 2 if len(numbers) == 1 else numbers[0] + numbers[1])


def _packed(widget):
    try:
        return widget.winfo_manager() == "pack"
    except tk.TclError:
        return False


class WrapRow:
    """One row, kept wrapped to its width. The row is packed fill="x".

    The controls stay children of the row; wrapped, they are packed into
    line frames inside it, each on the side it was on. Call `unwrap` before
    packing or unpacking anything in the row."""

    def __init__(self, row, changed=None):
        self.row = row
        self.changed = changed      # told when the number of lines changes
        self.items = []             # the controls, in the order packed
        self.lines = []             # line frames, while wrapped
        self.plan = []
        self._bare = {}             # padding given up on a tight line
        self._job = None
        self._watched = set()
        row.bind("<Configure>", lambda _event: self.soon(), add="+")
        self.soon()

    def soon(self):
        """Fit once, when the window is next idle."""
        if self._job is None:
            try:
                self._job = self.row.after_idle(self.fit)
            except tk.TclError:
                pass

    # -- as the window packed it ---------------------------------------------

    def _in_a_line(self, widget):
        return _packed(widget) and tk.Pack.pack_info(widget).get("in") in self.lines

    def _put(self, widget, into):
        # Its settings as they are now: the toolkit repacks on a new scaling.
        info = dict(tk.Pack.pack_info(widget))
        info.pop("in", None)
        tk.Pack.pack_forget(widget)
        tk.Pack.pack_configure(widget, in_=into, **info)

    def unwrap(self):
        """Back on one line, and looked at again when the window is idle."""
        if self.lines:
            for widget, padx in self._bare.items():
                if self._in_a_line(widget):
                    tk.Pack.pack_configure(widget, padx=padx)
            self._bare = {}
            for widget in [w for w in self.items if self._in_a_line(w)]:
                self._put(widget, self.row)
            for line in self.lines:
                line.destroy()
            self.lines, self.plan = [], []
        self.soon()

    # -- fitting it ----------------------------------------------------------

    def _spare_padding(self, members, room):
        """A line that only its padding makes too wide goes without it, and
        has it back when there is room."""
        pads = {}
        for widget in members:
            now = tk.Pack.pack_info(widget).get("padx", 0)
            pads[widget] = now if _across(now) else self._bare.get(widget, now)
        asked = sum(w.winfo_reqwidth() for w in members)
        tight = asked <= room < asked + sum(_across(p) for p in pads.values())
        for widget, padx in pads.items():
            if tight and _across(tk.Pack.pack_info(widget).get("padx", 0)):
                tk.Pack.pack_configure(widget, padx=0)
                self._bare[widget] = padx
            elif not tight and widget in self._bare:
                tk.Pack.pack_configure(widget, padx=self._bare.pop(widget))

    def _tell(self):
        if self.changed is not None:
            self.changed()

    def _plan(self, items, room):
        """[[controls on line 1], [on line 2], ...] for this width."""
        def width(widget):
            return widget.winfo_reqwidth() + _across(tk.Pack.pack_info(widget).get("padx", 0))

        sides = {w: str(tk.Pack.pack_info(w).get("side")) for w in items}
        left = [w for w in items if sides[w] != "right"]
        right = [w for w in items if sides[w] == "right"]
        groups, named = [], []
        for widget in left + right[::-1]:       # as they read, left to right
            named.append(widget)
            if not isinstance(widget, ctk.CTkLabel):
                groups.append(named)
                named = []
        if named:
            groups.append(named)
        lines = cardflow.flow([sum(width(w) for w in g) for g in groups], room)
        return [[w for g in line for w in groups[g]] for line in lines]

    def fit(self):
        """Wrap, or unwrap, for the width the row has now. Changes nothing
        when the lines would come out as they are."""
        self._job = None
        try:
            room = self.row.winfo_width()
            if room <= 1:
                return
            if self.lines:
                items = [w for w in self.items if self._in_a_line(w)]
            else:
                items = self.row.pack_slaves()
            for widget in items:
                if str(widget) not in self._watched:    # its own size changes
                    self._watched.add(str(widget))
                    tk.Misc.bind(widget, "<Configure>", lambda _e: self.soon(), add="+")
            plan = self._plan(items, room)
            if len(plan) < 2:
                if self.lines:
                    self.unwrap()
                    self._tell()
                return
            if plan == self.plan:
                for members in plan:
                    self._spare_padding(members, room)
                return
            if self.lines:
                self.unwrap()
                items = self.row.pack_slaves()
                plan = self._plan(items, room)
            self.items = items
            for number, members in enumerate(plan):
                line = ctk.CTkFrame(self.row, fg_color="transparent", corner_radius=0,
                                    width=1, height=1)
                line.pack(fill="x", pady=(LINE_GAP if number else 0, 0))
                line.lower()
                self.lines.append(line)
                for widget in [w for w in items if w in members]:   # as packed
                    self._put(widget, line)
                self._spare_padding(members, room)
            self.plan = plan
            self._tell()
        except tk.TclError:
            pass                # the row was closed under us
