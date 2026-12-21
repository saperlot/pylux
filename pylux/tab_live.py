"""Live tab: all measurements in a table, with a history chart for the selected one."""
import time
import tkinter as tk
from tkinter import ttk

from .live_data import ENTRIES, SECTION_ORDER, WINDOWS, fmt, is_visible, reported
from .widgets import CheckBox


class LiveTab(ttk.Frame):
    W, H = 420, 300

    def __init__(self, app, nb):
        super().__init__(nb, padding=8)
        self.app = app
        self.rows = {}
        self.selected = None
        top = ttk.Frame(self)
        top.pack(fill="x")
        CheckBox(top, "Update every 2 s", app.live_on).pack(side="left")
        self.hidden = tk.BooleanVar(value=False)
        CheckBox(top, "include entries the controller hides", self.hidden, self.build).pack(side="left", padx=12)
        self.window = tk.StringVar(value="30 min")
        ttk.Label(top, text="History:").pack(side="left", padx=(12, 2))
        w = ttk.Combobox(top, textvariable=self.window, values=list(WINDOWS), width=7, state="readonly")
        w.pack(side="left")
        w.bind("<<ComboboxSelected>>", lambda e: self.draw())
        self.filter = tk.StringVar()
        ttk.Entry(top, textvariable=self.filter, width=16).pack(side="right")
        ttk.Label(top, text="Filter:").pack(side="right", padx=4)
        self.filter.trace_add("write", lambda *a: self.build())

        body = ttk.Frame(self)
        body.pack(fill="both", expand=True, pady=6)
        left = ttk.Frame(body)
        left.pack(side="left", fill="both", expand=True)
        self.tree = ttk.Treeview(left, columns=("value",), show="tree headings", selectmode="browse")
        self.tree.heading("#0", text="Measurement")
        self.tree.heading("value", text="Value")
        self.tree.column("#0", width=250)
        self.tree.column("value", width=130, anchor="e")
        sb = ttk.Scrollbar(left, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.tree.pack(side="left", fill="both", expand=True)
        self.tree.tag_configure("on", foreground="#2e7d32")
        self.tree.tag_configure("off", foreground="#888")
        self.tree.bind("<<TreeviewSelect>>", self.select)
        right = ttk.Frame(body)
        right.pack(side="left", padx=(10, 0), anchor="n")
        self.title = ttk.Label(right, text="Select a measurement to see its history", font=("TkDefaultFont", 10, "bold"))
        self.title.pack(anchor="w")
        self.cv = tk.Canvas(right, width=self.W, height=self.H, bg="white", highlightthickness=1, highlightbackground="#aaa")
        self.cv.pack(pady=4)
        self.stats = ttk.Label(right, foreground="#555")
        self.stats.pack(anchor="w")
        self.status = ttk.Label(self, foreground="#555")
        self.status.pack(anchor="w")

    # ---- table ----------------------------------------------------------------------------
    def visible(self, e):
        return is_visible(e, self.app.visi, self.hidden.get())

    def reported(self, e):
        return reported(e, self.app.calc)

    def build(self):
        self.tree.delete(*self.tree.get_children())
        self.rows = {}
        if not self.app.calc:
            return
        q = self.filter.get().lower()
        parents = {}
        for sec in SECTION_ORDER:
            for e in ENTRIES:
                if e["section"] != sec or not self.reported(e) or not self.visible(e) or (q and q not in e["label"].lower()):
                    continue
                if sec not in parents:
                    parents[sec] = self.tree.insert("", "end", text=sec, open=True)
                iid = self.tree.insert(parents[sec], "end", text=e["label"])
                self.rows[iid] = e
        self.refresh()

    def refresh(self):
        calc = self.app.calc
        for iid, e in self.rows.items():
            tag = ()
            if e["kind"] == "onoff" and e["calc"] < len(calc):
                tag = ("on",) if calc[e["calc"]] else ("off",)
            self.tree.item(iid, tags=tag)
            self.tree.set(iid, "value", fmt(e, calc))

    def select(self, ev=None):
        sel = self.tree.selection()
        self.selected = self.rows.get(sel[0]) if sel else None
        self.draw()

    # ---- data (polled by the main window) -------------------------------------------------
    def on_data(self):
        self.refresh()
        self.draw()

    def set_status(self, text):
        self.status.config(text=text)

    def reset(self):
        """called after a (re)connect"""
        self.build()

    # ---- chart ----------------------------------------------------------------------------
    def draw(self):
        c = self.cv
        c.delete("all")
        e = self.selected
        if not e:
            return
        self.title.config(text=e["label"] + ((" (" + e["unit"] + ")") if e.get("unit") else ""))
        data = self.app.hist.get(e["calc"])
        if e["kind"] not in ("num", "onoff"):
            c.create_text(self.W / 2, self.H / 2, text="no history for this value type", fill="#888")
            self.stats.config(text="")
            return
        if not data or len(data) < 2:
            c.create_text(self.W / 2, self.H / 2, text="collecting data…", fill="#888")
            self.stats.config(text="")
            return
        now = time.time()
        span = WINDOWS[self.window.get()]
        pts = [(t, v) for t, v in data if t >= now - span]
        if len(pts) < 2:
            pts = list(data)[-2:]
        span = max(now - pts[0][0], 10)               # until the history fills the window, show only what we have
        vals = [v for _, v in pts]
        lo, hi = min(vals), max(vals)
        if e["kind"] == "onoff":
            lo, hi = -0.2, 1.2
        else:
            pad = max((hi - lo) * 0.15, 0.5)
            lo, hi = lo - pad, hi + pad
        L, R, T, B = 45, self.W - 12, 12, self.H - 30
        x = lambda t: L + (t - (now - span)) / span * (R - L)
        y = lambda v: B - (v - lo) / (hi - lo) * (B - T)
        n = 5
        for i in range(n + 1):
            val = lo + (hi - lo) * i / n
            if e["kind"] == "onoff":
                continue
            c.create_line(L, y(val), R, y(val), fill="#e5e5e5")
            c.create_text(L - 4, y(val), text="%.1f" % val, anchor="e", font=("TkDefaultFont", 8), fill="#555")
        if e["kind"] == "onoff":
            for val, txt in ((0, "Off"), (1, "On")):
                c.create_line(L, y(val), R, y(val), fill="#e5e5e5")
                c.create_text(L - 4, y(val), text=txt, anchor="e", font=("TkDefaultFont", 8), fill="#555")
        for i in range(0, 5):
            t = now - span + span * i / 4
            c.create_text(x(t), B + 12, text=time.strftime("%H:%M:%S" if span < 600 else "%H:%M", time.localtime(t)), font=("TkDefaultFont", 8), fill="#555")
        coords = []
        for t, v in pts:
            if e["kind"] == "onoff" and coords:
                coords += [x(t), coords[-1]]                   # step plot
            coords += [x(t), y(v)]
        c.create_line(*coords, fill="#2563a8", width=2)
        c.create_oval(x(pts[-1][0]) - 3, y(pts[-1][1]) - 3, x(pts[-1][0]) + 3, y(pts[-1][1]) + 3, fill="#d32f2f", outline="")
        if e["kind"] == "num":
            self.stats.config(text="now %.1f   min %.1f   max %.1f   (%d samples)" % (vals[-1], min(vals), max(vals), len(vals)))
        else:
            on = sum(vals) / len(vals) * 100
            self.stats.config(text="now %s   on %.0f%% of the shown time" % ("On" if vals[-1] else "Off", on))
