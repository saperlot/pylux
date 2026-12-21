"""Overview tab: system information and the most important operating values (first tab of lux_gui.py).

Data comes from the shared poller in the main window (calculated values every 2 s while this tab or the Live tab is open).
"""
import time
import tkinter as tk
from tkinter import ttk

from .live_data import ENTRIES, fmt, is_visible, reported

BY_ID = {}
for _e in ENTRIES:
    BY_ID.setdefault((_e["id"], _e["kind"]), _e)

# tile title, value entry id, sub-line label, sub-line entry id
TILES = [
    ("Outdoor", "ID_WEB_Temperatur_TA", None, None),
    ("Flow", "ID_WEB_Temperatur_TVL", None, None),
    ("Return", "ID_WEB_Temperatur_TRL", "setpoint", "ID_WEB_Sollwert_TRL_HZ"),
    ("Hot water", "ID_WEB_Temperatur_TBW", "target", "ID_WEB_Einst_BWS_akt"),
]
PILLS = ["ID_WEB_VD1out", "ID_WEB_HUPout", "ID_WEB_BUPout", "ID_WEB_ZIPout", "ID_WEB_AVout", "ID_WEB_VENout",
         "ID_WEB_ZW1out", "ID_WEB_ZW2SSTout", "ID_WEB_ZW3SSTout", "ID_WEB_SLPout", "ID_WEB_EVUin"]
# system information rows: label, (entry id, kind)
INFO_ROWS = [
    ("Heat pump type", ("ID_WEB_Code_WP_akt", "code")),
    ("Software version", ("ID_WEB_SoftStand1", "software")),
    ("Compressor hours", ("ID_WEB_Zaehler_BetrZeitVD1", "num")),
    ("Compressor starts", ("ID_WEB_Zaehler_BetrZeitImpVD1", "raw")),
    ("Average run per start", ("ID_WEB_Zaehler_BetrZeitVD1", "average")),
    ("Heating hours", ("ID_WEB_Zaehler_BetrZeitHz", "num")),
    ("Hot water hours", ("ID_WEB_Zaehler_BetrZeitBW", "num")),
    ("2nd heat generator 1", ("ID_WEB_Zaehler_BetrZeitZWE1", "num")),
    ("2nd heat generator 2", ("ID_WEB_Zaehler_BetrZeitZWE2", "num")),
]
SERIES = [("Flow", "ID_WEB_Temperatur_TVL", "#2563a8"), ("Return", "ID_WEB_Temperatur_TRL", "#2e7d32"),
          ("Outdoor", "ID_WEB_Temperatur_TA", "#ef6c00"), ("Hot water", "ID_WEB_Temperatur_TBW", "#c62828")]
WINDOWS = {"5 min": 300, "30 min": 1800, "1 hour": 3600}


class OverviewTab(ttk.Frame):
    CW, CH = 880, 200

    def __init__(self, app, nb):
        super().__init__(nb, padding=10)
        self.app = app
        self.tiles, self.pills, self.info = {}, {}, {}

        row = ttk.Frame(self)
        row.pack(fill="x")
        self.mode_val = self.make_tile(row, "Operating mode", font=16, width=11)
        for title, vid, sub, sid in TILES:
            self.tiles[title] = self.make_tile(row, title, sub=bool(sub), font=22, width=8)

        mid = ttk.Frame(self)
        mid.pack(fill="x", pady=10)
        self.pill_box = ttk.LabelFrame(mid, text="Status", padding=8)
        self.pill_box.pack(side="left", fill="both", padx=(0, 8))
        self.info_box = ttk.LabelFrame(mid, text="System", padding=8)
        self.info_box.pack(side="left", fill="both", expand=True)
        half = (len(INFO_ROWS) + 1) // 2
        for n, (label, _) in enumerate(INFO_ROWS):
            r, c = n % half, (n // half) * 2
            ttk.Label(self.info_box, text=label + ":", foreground="#555").grid(row=r, column=c, sticky="w", pady=1, padx=(12 if c else 0, 0))
            v = ttk.Label(self.info_box, text="–", font=("TkDefaultFont", 9, "bold"))
            v.grid(row=r, column=c + 1, sticky="w", padx=8)
            self.info[label] = v

        head = ttk.Frame(self)
        head.pack(fill="x")
        ttk.Label(head, text="Trend", font=("TkDefaultFont", 10, "bold")).pack(side="left")
        self.window = tk.StringVar(value="30 min")
        w = ttk.Combobox(head, textvariable=self.window, values=list(WINDOWS), width=7, state="readonly")
        w.pack(side="right")
        w.bind("<<ComboboxSelected>>", lambda e: self.draw())
        ttk.Label(head, text="History:").pack(side="right", padx=4)
        self.cv = tk.Canvas(self, width=self.CW, height=self.CH, bg="white", highlightthickness=1, highlightbackground="#aaa")
        self.cv.pack(fill="x", pady=4)
        self.status = ttk.Label(self, foreground="#555", text="Not connected.")
        self.status.pack(anchor="w")

    def make_tile(self, parent, title, sub=False, font=22, width=8):
        f = tk.Frame(parent, bg="white", highlightthickness=1, highlightbackground="#bbb", padx=10, pady=6)
        f.pack(side="left", padx=(0, 8), fill="y")
        tk.Label(f, text=title, bg="white", fg="#666", font=("TkDefaultFont", 9)).pack(anchor="w")
        val = tk.Label(f, text="–", bg="white", font=("TkDefaultFont", font, "bold"), width=width, anchor="w")
        val.pack(anchor="w")
        subl = None
        if sub:
            subl = tk.Label(f, text="", bg="white", fg="#666", font=("TkDefaultFont", 9), anchor="w")
            subl.pack(anchor="w")
        return val, subl

    # ---- connection / data ----------------------------------------------------------------
    def reset(self):
        for w in self.pill_box.winfo_children():
            w.destroy()
        self.pills = {}
        calc, flags = self.app.calc, self.app.visi
        col = 0
        for pid in PILLS:
            e = BY_ID.get((pid, "onoff"))
            if not e or not reported(e, calc) or not is_visible(e, flags):
                continue
            lbl = tk.Label(self.pill_box, text="  %s  " % e["label"].strip(), font=("TkDefaultFont", 9, "bold"),
                           padx=4, pady=3)
            lbl.grid(row=col // 3, column=col % 3, padx=4, pady=4, sticky="w")
            self.pills[pid] = (e, lbl)
            col += 1
        self.on_data()

    def val(self, key, kind=None):
        e = BY_ID.get((key, kind)) or next((x for k, x in BY_ID.items() if k[0] == key), None)
        if not e or not reported(e, self.app.calc):
            return "–"
        return fmt(e, self.app.calc)

    def on_data(self):
        a = self.app
        if not a.calc:
            return
        state = BY_ID.get(("ID_WEB_WP_BZ_akt", "state"))
        self.mode_val[0].config(text=fmt(state, a.calc) if state and reported(state, a.calc) else "–")
        for title, vid, sub, sid in TILES:
            val, subl = self.tiles[title]
            val.config(text=self.val(vid))
            if subl and sid:
                subl.config(text="%s %s" % (sub, self.val(sid)))
        for pid, (e, lbl) in self.pills.items():
            on = bool(a.calc[e["calc"]])
            lbl.config(bg="#2e7d32" if on else "#c4c4c4", fg="white" if on else "#444")
        for label, (iid, kind) in INFO_ROWS:
            self.info[label].config(text=self.val(iid, kind))
        self.draw()

    def set_status(self, text):
        self.status.config(text=text)

    # ---- trend chart ----------------------------------------------------------------------
    def draw(self):
        c = self.cv
        c.delete("all")
        W = max(c.winfo_width(), 300)
        H = self.CH
        now = time.time()
        span = WINDOWS[self.window.get()]
        series = []
        for name, eid, color in SERIES:
            e = BY_ID.get((eid, "num"))
            data = self.app.hist.get(e["calc"]) if e else None
            if data:
                pts = [(t, v) for t, v in data if t >= now - span]
                if len(pts) >= 2:
                    series.append((name, color, pts))
        if not series:
            c.create_text(W / 2, H / 2, text="collecting data…", fill="#888")
            return
        first = min(p[0][0] for _, _, p in series)
        span = max(now - first, 10)
        vals = [v for _, _, p in series for _, v in p]
        lo, hi = min(vals), max(vals)
        pad = max((hi - lo) * 0.1, 1)
        lo, hi = lo - pad, hi + pad
        L, R, T, B = 45, W - 135, 10, H - 28
        x = lambda t: L + (t - (now - span)) / span * (R - L)
        y = lambda v: B - (v - lo) / (hi - lo) * (B - T)
        step = next(s for s in (1, 2, 5, 10, 20, 50) if (hi - lo) / s <= 7)
        v = (int(lo) // step) * step
        while v <= hi:
            if v >= lo:
                c.create_line(L, y(v), R, y(v), fill="#e5e5e5")
                c.create_text(L - 4, y(v), text=str(v), anchor="e", font=("TkDefaultFont", 8), fill="#555")
            v += step
        for i in range(5):
            t = now - span + span * i / 4
            c.create_text(x(t), B + 12, text=time.strftime("%H:%M:%S" if span < 600 else "%H:%M", time.localtime(t)), font=("TkDefaultFont", 8), fill="#555")
        for n, (name, color, pts) in enumerate(series):
            coords = []
            for t, val in pts:
                coords += [x(t), y(val)]
            c.create_line(*coords, fill=color, width=2)
            c.create_rectangle(R + 15, 20 + n * 20, R + 27, 32 + n * 20, fill=color, outline="")
            c.create_text(R + 33, 26 + n * 20, text="%s %.1f" % (name, pts[-1][1]), anchor="w", font=("TkDefaultFont", 9))
