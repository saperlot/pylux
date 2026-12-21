"""Settings tab: edit any generic setting, staged and written in one go."""
import tkinter as tk
from tkinter import messagebox, ttk

from .settings_model import CALC_CODE_WP_2, LEVELS, SCHEMA, Setting
from .widgets import CheckBox


class SettingsTab(ttk.Frame):
    def __init__(self, app, nb):
        super().__init__(nb, padding=8)
        self.app = app
        self.items, self.pending, self.by_iid = [], {}, {}
        bar = ttk.Frame(self)
        bar.pack(fill="x")
        ttk.Label(bar, text="Group:").pack(side="left")
        self.group = tk.StringVar(value="All")
        g = ttk.Combobox(bar, textvariable=self.group, state="readonly", width=26,
                         values=["All"] + sorted({e["panel"] for e in SCHEMA}))
        g.pack(side="left", padx=6)
        g.bind("<<ComboboxSelected>>", lambda e: self.fill())
        ttk.Label(bar, text="Access level:").pack(side="left", padx=(12, 0))
        self.level = tk.StringVar(value="Installer")
        lv = ttk.Combobox(bar, textvariable=self.level, state="readonly", width=14, values=[n for n, _ in LEVELS])
        lv.pack(side="left", padx=6)
        lv.bind("<<ComboboxSelected>>", self.level_changed)
        self.hidden = tk.BooleanVar(value=False)
        CheckBox(bar, "include settings the controller hides", self.hidden, self.fill).pack(side="left", padx=12)
        self.filter = tk.StringVar()
        ttk.Entry(bar, textvariable=self.filter, width=18).pack(side="right")
        ttk.Label(bar, text="Filter:").pack(side="right", padx=4)
        self.filter.trace_add("write", lambda *a: self.fill())

        cols = ("value", "unit", "range", "param")
        self.tree = ttk.Treeview(self, columns=cols, show="tree headings", height=14, selectmode="browse")
        self.tree.heading("#0", text="Setting")
        self.tree.column("#0", width=300)
        for c, w, t in (("value", 150, "Value"), ("unit", 50, "Unit"), ("range", 190, "Allowed range"), ("param", 60, "Param")):
            self.tree.heading(c, text=t)
            self.tree.column(c, width=w, anchor="w")
        self.tree.tag_configure("changed", foreground="#b45309", font=("TkDefaultFont", 9, "bold"))
        self.tree.pack(fill="both", expand=True, pady=6)
        self.tree.bind("<<TreeviewSelect>>", self.select)

        ed = ttk.LabelFrame(self, text="Edit selected setting", padding=6)
        ed.pack(fill="x")
        self.name_lbl = ttk.Label(ed, text="–", width=34)
        self.name_lbl.pack(side="left")
        self.edit_var = tk.StringVar()
        self.entry = ttk.Combobox(ed, textvariable=self.edit_var, width=22)
        self.entry.pack(side="left", padx=6)
        self.entry.bind("<Return>", lambda e: self.stage())
        self.entry.bind("<<ComboboxSelected>>", lambda e: self.stage())
        ttk.Button(ed, text="Stage change", command=self.stage).pack(side="left")
        self.msg = ttk.Label(ed, text="", foreground="#b91c1c")
        self.msg.pack(side="left", padx=8)

        btns = ttk.Frame(self)
        btns.pack(fill="x", pady=(6, 0))
        self.count = ttk.Label(btns, text="")
        self.count.pack(side="left")
        ttk.Button(btns, text="Discard staged", command=self.discard).pack(side="left", padx=8)
        self.write_btn = ttk.Button(btns, text="Write staged changes…", command=self.write)
        self.write_btn.pack(side="right")
        self.selected = None

    # ---- data -----------------------------------------------------------------------------
    def load(self):
        a = self.app
        calc = a.calc if len(a.calc) > CALC_CODE_WP_2 else [0] * 300
        self.items = [Setting(d, calc) for d in SCHEMA if not d.get("ambiguous")]
        self.pending.clear()
        self.fill()

    def max_level(self):
        return dict(LEVELS)[self.level.get()]

    def level_changed(self, ev=None):
        if self.max_level() >= 4 and not getattr(self, "_warned", False):
            messagebox.showwarning(
                "Service-level settings",
                "Service and administrator settings are manufacturer-level protections (compressor, defrost, "
                "safety limits). The controller does not check the access level itself; this program does only "
                "what you tell it. Wrong values can damage the heat pump. Only change what you understand.")
            self._warned = True
        self.fill()

    def visible(self, s):
        v = s.d["visi"]
        if v == "never":
            return False
        if v == "always" or self.hidden.get():
            return True
        flags = self.app.visi
        return v < len(flags) and flags[v] == 1

    def fill(self):
        self.tree.delete(*self.tree.get_children())
        self.by_iid = {}
        if not self.app.params:
            return
        q, grp, lvl = self.filter.get().lower(), self.group.get(), self.max_level()
        parents = {}
        for s in self.items:
            if (grp != "All" and s.panel != grp) or s.access > lvl or not self.visible(s):
                continue
            if q and q not in s.label.lower() and q not in s.d["name"].lower():
                continue
            if s.panel not in parents:
                parents[s.panel] = self.tree.insert("", "end", text=s.panel, open=True)
            iid = self.tree.insert(parents[s.panel], "end", text=s.label, tags=())
            self.by_iid[iid] = s
            self.refresh_row(iid)
        self.update_count()

    def refresh_row(self, iid):
        s = self.by_iid[iid]
        raw = self.pending.get(s.param, self.app.params[s.param])
        self.tree.item(iid, tags=("changed",) if s.param in self.pending else ())
        self.tree.set(iid, "value", s.show(raw))
        self.tree.set(iid, "unit", getattr(s, "unit", ""))
        self.tree.set(iid, "range", s.range_text())
        self.tree.set(iid, "param", s.param)

    # ---- editing --------------------------------------------------------------------------
    def select(self, ev=None):
        sel = self.tree.selection()
        self.selected = self.by_iid.get(sel[0]) if sel else None
        self.msg.config(text="")
        s = self.selected
        if not s:
            self.name_lbl.config(text="–")
            return
        self.name_lbl.config(text="%s  [%s]" % (s.label, s.d["name"].replace("ID_Einst_", "")))
        raw = self.pending.get(s.param, self.app.params[s.param])
        if s.kind == "enum":
            self.entry.config(values=[o for _, o in s.options], state="readonly")
        else:
            self.entry.config(values=[], state="normal")
        self.edit_var.set(s.show(raw))

    def stage(self):
        s = self.selected
        if not s:
            return
        try:
            raw = s.parse(self.edit_var.get())
        except ValueError as ex:
            return self.msg.config(text=str(ex))
        self.msg.config(text="")
        if raw == self.app.params[s.param]:
            self.pending.pop(s.param, None)
        else:
            self.pending[s.param] = raw
        for iid, x in self.by_iid.items():
            if x is s:
                self.refresh_row(iid)
        self.update_count()

    def discard(self):
        self.pending.clear()
        self.fill()

    def update_count(self):
        self.count.config(text="%d staged change(s)" % len(self.pending) if self.pending else "")

    def write(self):
        a = self.app
        if a.ro.get():
            return messagebox.showinfo("Read-only", "Tick 'Allow writing' at the top to write.")
        if not self.pending:
            return messagebox.showinfo("Nothing to do", "No staged changes.")
        by_param = {s.param: s for s in self.items}
        lines = ["%s: %s -> %s" % (by_param[p].label, by_param[p].show(a.params[p]), by_param[p].show(v))
                 for p, v in self.pending.items()]
        if not messagebox.askokcancel("Write %d value(s)?" % len(lines),
                                      "\n".join(lines[:25]) + ("\n…" if len(lines) > 25 else "")
                                      + "\n\nA full backup is saved first."):
            return
        a.apply(dict(self.pending))
        self.load()
