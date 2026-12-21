"""Timer tab: edit one weekly schedule."""
import tkinter as tk
from tkinter import messagebox, ttk

from .protocol import pname
from .timers import GROUPS, NOTES, TYPES, decode, encode, fmt, parse
from .widgets import CheckBox


class TimerTab(ttk.Frame):
    def __init__(self, app, nb, title, base, kan, packed, mode):
        super().__init__(nb, padding=10)
        self.app, self.base, self.kan, self.packed, self.mode = app, base, kan, packed, mode
        self.rows = []
        top = ttk.Frame(self)
        top.pack(fill="x")
        ttk.Label(top, text="Schedule type:").pack(side="left")
        self.type_var = tk.StringVar()
        self.type_box = ttk.Combobox(top, textvariable=self.type_var, values=TYPES, state="readonly", width=24)
        self.type_box.pack(side="left", padx=6)
        self.type_box.bind("<<ComboboxSelected>>", lambda e: self.render())
        self.night_var = tk.BooleanVar()
        self.night_cb = CheckBox(top, "show second (night) set", self.night_var, self.render)
        ttk.Label(self, text=NOTES[mode], foreground="#666").pack(anchor="w", pady=(6, 4))
        wrap = ttk.Frame(self)
        wrap.pack(fill="both", expand=True)
        self.sc = tk.Canvas(wrap, highlightthickness=0)
        bar = ttk.Scrollbar(wrap, orient="vertical", command=self.sc.yview)
        self.sc.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        self.sc.pack(side="left", fill="both", expand=True)
        self.body = ttk.Frame(self.sc)
        self.sc.create_window((0, 0), window=self.body, anchor="nw")
        self.body.bind("<Configure>", lambda e: self.sc.configure(scrollregion=self.sc.bbox("all")))
        for w in (self.sc, self.body):
            w.bind("<Enter>", lambda e: self.bind_wheel())
            w.bind("<Leave>", lambda e: self.unbind_wheel())
        btns = ttk.Frame(self)
        btns.pack(fill="x", pady=(8, 0))
        ttk.Button(btns, text="Reload from controller", command=self.load).pack(side="left")
        self.write_btn = ttk.Button(btns, text="Write to controller…", command=self.write)
        self.write_btn.pack(side="right")

    def bind_wheel(self):
        self.sc.bind_all("<Button-4>", lambda e: self.sc.yview_scroll(-2, "units"))
        self.sc.bind_all("<Button-5>", lambda e: self.sc.yview_scroll(2, "units"))
        self.sc.bind_all("<MouseWheel>", lambda e: self.sc.yview_scroll(-1 if e.delta > 0 else 1, "units"))

    def unbind_wheel(self):
        for ev in ("<Button-4>", "<Button-5>", "<MouseWheel>"):
            self.sc.unbind_all(ev)

    def load(self, keep_type=False):
        p = self.app.params
        if not p:
            return
        raw = p[self.base]
        self.twin = raw > 2
        if not keep_type:
            self.type_var.set(TYPES[raw % 3])
        self.night_var.set(False)
        if self.twin:
            self.night_cb.pack(side="left", padx=12)
        else:
            self.night_cb.pack_forget()
        self.render()

    def render(self):
        for w in self.body.winfo_children():
            w.destroy()
        self.rows = []
        typ = TYPES.index(self.type_var.get())
        groups = decode(self.app.params, self.base, self.kan, self.packed, typ, self.night_var.get() and self.twin)
        for name, chans in zip(GROUPS[typ], groups):
            fr = ttk.LabelFrame(self.body, text=name, padding=(8, 2))
            fr.pack(fill="x", pady=3, padx=2)
            ent = ttk.Frame(fr)
            ent.pack(side="left")
            vars_ = []
            for k, (s, e) in enumerate(chans):
                sv, ev = tk.StringVar(value=fmt(s)), tk.StringVar(value=fmt(e))
                vars_.append((sv, ev))
                ttk.Label(ent, text="Slot %d" % (k + 1), width=7).grid(row=k, column=0, pady=1)
                ttk.Entry(ent, textvariable=sv, width=6, justify="center").grid(row=k, column=1)
                ttk.Label(ent, text="–").grid(row=k, column=2, padx=3)
                ttk.Entry(ent, textvariable=ev, width=6, justify="center").grid(row=k, column=3)
            canvas = tk.Canvas(fr, width=570, height=34, highlightthickness=0)
            canvas.pack(side="left", padx=14)
            self.rows.append(vars_)
            for sv, ev in vars_:
                sv.trace_add("write", lambda *a, c=canvas, v=vars_: self.draw(c, v))
                ev.trace_add("write", lambda *a, c=canvas, v=vars_: self.draw(c, v))
            self.draw(canvas, vars_)

    def draw(self, canvas, vars_):
        canvas.delete("all")
        day = self.mode == "day"
        canvas.create_rectangle(4, 0, 564, 20, fill="#90a4ae" if day else "#a5d6a7", width=0)
        for sv, ev in vars_:
            try:
                s, e = parse(sv.get()), parse(ev.get())
            except ValueError:
                continue
            if e > s:
                canvas.create_rectangle(4 + s / 86400 * 560, 0, 4 + e / 86400 * 560, 20, fill="#fbc02d" if day else "#d32f2f", width=0)
        for h in range(0, 25, 3):
            x = 4 + h * 560 / 24
            canvas.create_line(x, 14, x, 20, fill="#777")
            canvas.create_text(x, 27, text=str(h), font=("TkDefaultFont", 8), fill="#555")

    def collect(self):
        groups = []
        for vars_ in self.rows:
            chans = []
            for sv, ev in vars_:
                try:
                    s, e = parse(sv.get()), parse(ev.get())
                except ValueError:
                    raise ValueError("Times must be HH:MM between 00:00 and 23:59 (got %r - %r)" % (sv.get(), ev.get()))
                if e < s:
                    raise ValueError("End %s is before start %s" % (ev.get(), sv.get()))
                chans.append((s, e))
            groups.append(chans)
        return groups

    def write(self):
        app = self.app
        try:
            groups = self.collect()
        except ValueError as ex:
            return messagebox.showerror("Invalid time", str(ex))
        typ = TYPES.index(self.type_var.get())
        night = self.night_var.get() and self.twin
        want = {self.base: typ + (3 if self.twin else 0)}
        want.update(encode(self.base, self.kan, self.packed, typ, night, groups))
        changes = {i: v for i, v in want.items() if app.params[i] != v}
        if not changes:
            return messagebox.showinfo("Nothing to do", "The controller already has these values.")
        lines = []
        for i, v in changes.items():
            old = app.params[i]
            if i == self.base:
                lines.append("type: %d -> %d" % (old, v))
            elif self.packed:
                lines.append("%d: %s-%s -> %s-%s" % (i, fmt((old & 0xFFFF) * 60), fmt((old >> 16) * 60),
                                                    fmt((v & 0xFFFF) * 60), fmt((v >> 16) * 60)))
            else:
                lines.append("%d %s: %s -> %s" % (i, pname(i), fmt(old), fmt(v)))
        if not messagebox.askokcancel("Write %d value(s)?" % len(changes),
                                      "\n".join(lines[:25]) + ("\n…" if len(lines) > 25 else "")
                                      + "\n\nA full backup is saved first."):
            return
        app.apply(changes)
        self.load(keep_type=True)
