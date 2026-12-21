"""Heating curves tab: edit end point, foot point, night lowering and the heating limit, with a chart."""
import tkinter as tk
from tkinter import messagebox, ttk

from .heating_curve import (CALC_OUTDOOR, CIRCUITS, HEATING_LIMIT_ON, HEATING_LIMIT_TEMP, R_END, R_FIXED, R_FOOT,
                            R_LIMIT, R_LOW, curve)


class Field:
    """A temperature entry holding tenths of a degree, validated like the applet's spinner."""

    def __init__(self, parent, label, param, rng, row, hint=""):
        self.param, self.rng = param, rng
        self.var = tk.StringVar()
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", pady=3)
        self.entry = ttk.Spinbox(parent, textvariable=self.var, width=8, justify="center", from_=rng[0] / 10,
                                 to=rng[1] / 10, increment=rng[2] / 10, format="%.1f")
        self.entry.grid(row=row, column=1, padx=8)
        ttk.Label(parent, text="K" if label.startswith("Night") else "°C").grid(row=row, column=2, sticky="w")
        ttk.Label(parent, text=hint, foreground="#666", wraplength=210, justify="left").grid(row=row, column=3, sticky="w", padx=8)

    def set(self, raw):
        self.var.set("%.1f" % (raw / 10))

    def raw(self):
        try:
            v = round(float(self.var.get().replace(",", ".")) * 10)
        except ValueError:
            raise ValueError("Not a number: %r" % self.var.get())
        lo, hi, st = self.rng
        if not lo <= v <= hi:
            raise ValueError("%.1f is outside %.1f … %.1f" % (v / 10, lo / 10, hi / 10))
        if (v - lo) % st:
            raise ValueError("%.1f is not a multiple of %.1f from %.1f" % (v / 10, st / 10, lo / 10))
        return v


class CircuitPanel(ttk.Frame):
    W, H, XMIN, XMAX = 400, 290, -20, 22
    YMIN, YMAX = 10, 75            # replaced by an auto-fitted range in redraw()

    def __init__(self, tab, nb, spec):
        super().__init__(nb, padding=10)
        self.tab, self.spec = tab, spec
        name, self.mode, end, foot, low, fixed, self.visi, self.sp_calc, self.act_calc, self.kind = spec
        left = ttk.Frame(self)
        left.pack(side="left", anchor="n")
        self.mode_lbl = ttk.Label(left, font=("TkDefaultFont", 10, "bold"))
        self.mode_lbl.grid(row=0, column=0, columnspan=4, sticky="w", pady=(0, 6))
        what = "return" if self.kind == "return" else "flow"
        self.f_end = Field(left, "End point:", end, R_END, 1, "design %s temp. at -20 °C outdoors" % what)
        self.f_foot = Field(left, "Foot point:", foot, R_FOOT, 2, "outdoor temp. where curve starts (= %s temp.)" % what)
        self.f_low = Field(left, "Night lowering:", low, R_LOW, 3, "offset applied outside the day-mode hours")
        self.f_fix = Field(left, "Fixed value:", fixed, R_FIXED, 4, "%s temp., used instead of the curve" % what)
        self.live = ttk.Label(left, justify="left", foreground="#333")
        self.live.grid(row=5, column=0, columnspan=4, sticky="w", pady=(12, 2))
        calc = ttk.Frame(left)
        calc.grid(row=6, column=0, columnspan=4, sticky="w", pady=6)
        ttk.Label(calc, text="Design check: at outdoor").pack(side="left")
        self.ta_var = tk.StringVar(value="-5")
        ttk.Entry(calc, textvariable=self.ta_var, width=5, justify="center").pack(side="left", padx=4)
        self.calc_lbl = ttk.Label(calc, text="")
        self.calc_lbl.pack(side="left")
        self.cv = tk.Canvas(self, width=self.W, height=self.H, bg="white", highlightthickness=1, highlightbackground="#aaa")
        self.cv.pack(side="left", padx=10, anchor="n")
        for f in (self.f_end, self.f_foot):
            f.var.trace_add("write", lambda *a: self.redraw())
        self.ta_var.trace_add("write", lambda *a: self.redraw())

    def x(self, ta):
        return 40 + (ta - self.XMIN) / (self.XMAX - self.XMIN) * (self.W - 55)

    def y(self, t):
        return self.H - 38 - (t - self.YMIN) / (self.YMAX - self.YMIN) * (self.H - 58)

    def load(self):
        a = self.tab.app
        p = a.params
        self.f_end.set(p[self.f_end.param])
        self.f_foot.set(p[self.f_foot.param])
        self.f_low.set(p[self.f_low.param])
        self.f_fix.set(p[self.f_fix.param])
        fixed = p[self.mode] == 1
        self.mode_lbl.config(text="Regulation: fixed value" if fixed else "Regulation: heating curve")
        state_curve = "disabled" if fixed else "normal"
        for f in (self.f_end, self.f_foot, self.f_low):
            f.entry.config(state=state_curve)
        self.f_fix.entry.config(state="normal" if fixed else "disabled")
        self.redraw()

    def redraw(self):
        c = self.cv
        c.delete("all")
        try:
            foot, end = self.f_foot.raw() / 10, self.f_end.raw() / 10
        except ValueError:
            c.create_text(self.W / 2, self.H / 2, text="invalid value", fill="#b91c1c")
            return
        pts_t = [curve(ta, foot, end) for ta in range(self.XMIN, self.XMAX + 1)]
        calc = self.tab.app.calc
        live = None
        if len(calc) > max(self.sp_calc, self.act_calc, CALC_OUTDOOR):
            live = (calc[CALC_OUTDOOR] / 10, calc[self.sp_calc] / 10)
        lo, hi = min(pts_t), max(pts_t)
        step = next(s for s in (1, 2, 5, 10, 20) if (hi - lo + 4) / s <= 7)
        self.YMIN = (int(lo - 2) // step) * step
        self.YMAX = max(self.YMIN + 2 * step, -(-int(hi + 2) // step) * step)
        for t in range(self.YMIN, self.YMAX + 1, step):
            c.create_line(40, self.y(t), self.W - 15, self.y(t), fill="#e5e5e5")
            c.create_text(32, self.y(t), text=str(t), anchor="e", font=("TkDefaultFont", 8), fill="#555")
        for ta in range(self.XMIN, self.XMAX, 5):
            c.create_line(self.x(ta), self.y(self.YMAX), self.x(ta), self.y(self.YMIN), fill="#e5e5e5")
            c.create_text(self.x(ta), self.y(self.YMIN) + 10, text=str(ta), font=("TkDefaultFont", 8), fill="#555")
        c.create_text(self.W / 2, self.H - 8, text="outdoor temperature °C", font=("TkDefaultFont", 8), fill="#555")
        pts = []
        for i, t in enumerate(pts_t):
            pts += [self.x(self.XMIN + i), self.y(t)]
        c.create_line(*pts, fill="#2563a8", width=2, smooth=True)
        c.create_oval(self.x(-20) - 3, self.y(pts_t[0]) - 3, self.x(-20) + 3, self.y(pts_t[0]) + 3, fill="#2563a8")
        c.create_oval(self.x(foot) - 3, self.y(foot) - 3, self.x(foot) + 3, self.y(foot) + 3, fill="#2563a8")
        text = ""
        if live:
            ta, sp = live
            act = calc[self.act_calc] / 10
            if self.XMIN <= ta <= self.XMAX:
                c.create_line(self.x(ta), self.y(self.YMAX), self.x(ta), self.y(self.YMIN), fill="#d32f2f", dash=(3, 3))
                if self.YMIN <= sp <= self.YMAX:
                    c.create_oval(self.x(ta) - 4, self.y(sp) - 4, self.x(ta) + 4, self.y(sp) + 4, fill="#d32f2f", outline="")
            text = "Live: outdoor %.1f °C, curve gives %.1f °C\ncontroller setpoint %.1f °C, actual %.1f °C" % (
                ta, curve(ta, foot, end), sp, act)
        self.live.config(text=text)
        try:
            ta = float(self.ta_var.get().replace(",", "."))
            self.calc_lbl.config(text="°C  ->  %.1f °C" % curve(ta, foot, end))
        except (ValueError, ZeroDivisionError):
            self.calc_lbl.config(text="")

    def changes(self):
        p, out = self.tab.app.params, {}
        for f in (self.f_end, self.f_foot, self.f_low, self.f_fix):
            if str(f.entry.cget("state")) == "disabled":
                continue
            v = f.raw()
            if v != p[f.param]:
                out[f.param] = v
        return out


class CurvesTab(ttk.Frame):
    def __init__(self, app, nb):
        super().__init__(nb, padding=8)
        self.app = app
        top = ttk.Frame(self)
        top.pack(fill="x")
        ttk.Label(top, text="Heating curves: setpoint over outdoor temperature. The heating circuit regulates the return "
                  "temperature.", foreground="#666", wraplength=820).pack(side="left")
        self.inner = ttk.Notebook(self)
        self.inner.pack(fill="both", expand=True)
        self.panels = []
        lim = ttk.LabelFrame(self, text="Heating limit", padding=6)
        lim.pack(fill="x", pady=6)
        self.limit = Field(lim, "Limit temperature:", HEATING_LIMIT_TEMP, R_LIMIT, 0, "outdoor temp. above which heating stops")
        self.limit_state = ttk.Label(lim, foreground="#666")
        self.limit_state.grid(row=0, column=4, padx=12)
        btns = ttk.Frame(self)
        btns.pack(fill="x")
        ttk.Button(btns, text="Reload from controller", command=self.load).pack(side="left")
        self.write_btn = ttk.Button(btns, text="Write to controller…", command=self.write)
        self.write_btn.pack(side="right")

    def load(self):
        a = self.app
        if not a.params:
            return
        for t in self.inner.tabs():
            self.inner.forget(t)
        self.panels = []
        for spec in CIRCUITS:
            panel = CircuitPanel(self, self.inner, spec)
            self.inner.add(panel, text=spec[0])
            panel.load()
            self.panels.append(panel)
        self.limit.set(a.params[HEATING_LIMIT_TEMP])
        self.limit_state.config(text="heating limit is %s (switch in Settings)" %
                                ("ON" if a.params[HEATING_LIMIT_ON] == 1 else "OFF"))

    def write(self):
        a = self.app
        try:
            changes = {}
            for p in self.panels:
                changes.update(p.changes())
            lim = self.limit.raw()
            if lim != a.params[HEATING_LIMIT_TEMP]:
                changes[HEATING_LIMIT_TEMP] = lim
        except ValueError as ex:
            return messagebox.showerror("Invalid value", str(ex))
        if not changes:
            return messagebox.showinfo("Nothing to do", "The controller already has these values.")
        names = {}
        for spec in CIRCUITS:
            for key, idx in zip(("end point", "foot point", "lowering", "fixed value"), (spec[2], spec[3], spec[4], spec[5])):
                names[idx] = "%s %s" % (spec[0], key)
        names[HEATING_LIMIT_TEMP] = "Heating limit temperature"
        lines = ["%s: %.1f -> %.1f °C" % (names.get(i, i), a.params[i] / 10, v / 10) for i, v in changes.items()]
        if not messagebox.askokcancel("Write %d value(s)?" % len(lines),
                                      "\n".join(lines) + "\n\nA full backup is saved first."):
            return
        a.apply(changes)
        self.load()
