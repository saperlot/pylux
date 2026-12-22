"""Luxtronic Heatpump Settings: desktop GUI (tkinter) for the controller's settings, heating curves and weekly timers.

Talks to the controller directly on TCP 8889. Read-only until you tick "Allow writing". Every write first saves a
full parameter backup to ~/.pylux/backups/.
"""
import collections
import datetime
import sys
import time
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk

from .live_data import ENTRIES, INTERVAL_MS, plot_value
from .protocol import Lux
from .tab_curves import CurvesTab
from .tab_live import LiveTab
from .tab_overview import OverviewTab
from .tab_settings import SettingsTab
from .tab_timers import TimerTab
from .timers import TIMERS
from .widgets import CheckBox

BACKUP_DIR = Path.home() / ".pylux" / "backups"
WRITE_GAP_MS = 200
VERIFY_DELAY_MS = 500
VERIFY_ATTEMPTS = 3

ABOUT = (
    "Luxtronic Heatpump Settings\n\n"
    "Author: Nico Sachs\n"
    "GitHub: @saperlot\n\n"
    "Settings editor for Luxtronic heat pump controllers. Talks to the controller on TCP port 8889, "
    "using the protocol of the old wp.jar applet.\n"
    "Unofficial and not affiliated with the manufacturer. Use at your own risk; "
    "every write saves a backup to ~/.pylux/backups first."
)


class App(tk.Tk):
    def __init__(self, host):
        super().__init__()
        self.title("Luxtronic Heatpump Settings")
        self.geometry("1020x760")
        self.params, self.calc, self.visi = [], [], []
        self.hist = {}                                  # calc index -> deque of (time, value), filled by the poller
        self.live_on = tk.BooleanVar(value=True)
        self.lux_live = None
        bar = ttk.Frame(self, padding=8)
        bar.pack(fill="x")
        ttk.Label(bar, text="Controller IP:").pack(side="left")
        self.host = tk.StringVar(value=host)
        e = ttk.Entry(bar, textvariable=self.host, width=18)
        e.pack(side="left", padx=6)
        e.bind("<Return>", lambda ev: self.connect())
        ttk.Button(bar, text="Connect", command=self.connect).pack(side="left")
        self.ro = tk.BooleanVar(value=True)           # kept in sync with `allow`; the tabs read this
        self.allow = tk.BooleanVar(value=False)
        CheckBox(bar, "Allow writing", self.allow, self.update_ro).pack(side="left", padx=(16, 6))
        self.mode_lbl = tk.Label(bar, width=16, font=("TkDefaultFont", 9, "bold"))
        self.mode_lbl.pack(side="left")
        ttk.Button(bar, text="About", command=lambda: messagebox.showinfo("About", ABOUT)).pack(side="right", padx=(6, 0))
        ttk.Button(bar, text="Save backup…", command=self.backup).pack(side="right")
        self.nb = ttk.Notebook(self)
        self.nb.pack(fill="both", expand=True, padx=8)
        self.overview_tab = OverviewTab(self, self.nb)
        self.nb.add(self.overview_tab, text="Overview")
        self.live_tab = LiveTab(self, self.nb)
        self.nb.add(self.live_tab, text="Live")
        self.curves_tab = CurvesTab(self, self.nb)
        self.nb.add(self.curves_tab, text="Heating curves")
        self.tabs = []
        for title, base, kan, packed, mode in TIMERS:
            tab = TimerTab(self, self.nb, title, base, kan, packed, mode)
            self.nb.add(tab, text=title)
            self.tabs.append(tab)
        self.settings_tab = SettingsTab(self, self.nb)
        self.nb.add(self.settings_tab, text="Settings")
        self.status = tk.StringVar(value="Not connected.")
        ttk.Label(self, textvariable=self.status, relief="sunken", anchor="w", padding=4).pack(fill="x", side="bottom")
        self.update_ro()
        self.after(INTERVAL_MS, self.tick)
        if host:
            self.after(100, self.connect)

    # ---- shared live poller: one connection, one history, used by the Overview and Live tabs -------------
    def tick(self):
        try:
            current = self.nb.select()
            if self.live_on.get() and self.params and current in (str(self.overview_tab), str(self.live_tab)):
                self.poll(self.overview_tab if current == str(self.overview_tab) else self.live_tab)
        finally:
            self.after(INTERVAL_MS, self.tick)

    def poll(self, tab):
        try:
            if self.lux_live is None:
                self.lux_live = Lux(self.host.get().strip())
            calc = self.lux_live.calculated()[1]
        except Exception as ex:
            if self.lux_live:
                try:
                    self.lux_live.close()
                except Exception:
                    pass
            self.lux_live = None
            return tab.set_status("connection lost (%s), retrying…" % ex)
        if not calc:
            return tab.set_status("controller returned no values")
        self.calc = calc
        now = time.time()
        for e in ENTRIES:
            if e["calc"] < len(calc):
                v = plot_value(e, calc)
                if v is not None:
                    self.hist.setdefault(e["calc"], collections.deque(maxlen=1800)).append((now, v))
        tab.set_status("last update %s" % time.strftime("%H:%M:%S"))
        tab.on_data()

    def update_ro(self):
        self.ro.set(not self.allow.get())
        if self.ro.get():
            self.mode_lbl.config(text="READ-ONLY", bg="#2e7d32", fg="white")
        else:
            self.mode_lbl.config(text="WRITING ENABLED", bg="#c62828", fg="white")
        for t in self.tabs + [self.settings_tab, self.curves_tab]:
            t.write_btn.state(["disabled"] if self.ro.get() else ["!disabled"])

    def connect(self):
        host = self.host.get().strip()
        if not host:
            return
        try:
            lux = Lux(host)
            self.params = lux.parameters()
            self.calc = lux.calculated()[1]
            self.visi = lux.visibility()
            lux.close()
        except Exception as ex:
            self.status.set("Connection failed: %s" % ex)
            return messagebox.showerror("Connection failed", str(ex))
        self.status.set("Connected to %s, %d parameters read." % (host, len(self.params)))
        self.hist.clear()
        self.lux_live = None
        self.overview_tab.reset()
        self.live_tab.reset()
        self.settings_tab.load()
        self.curves_tab.load()
        for t in self.tabs:
            t.load()

    def backup(self, quiet=False):
        if not self.params:
            return None
        BACKUP_DIR.mkdir(parents=True, exist_ok=True)
        path = str(BACKUP_DIR / ("backup-%s.txt" % datetime.datetime.now().strftime("%Y%m%d-%H%M%S")))
        with open(path, "w") as f:
            for i in range(1, len(self.params)):
                f.write("%d=%d\n" % (i, self.params[i]))
        if not quiet:
            messagebox.showinfo("Backup saved", path)
        self.status.set("Backup saved: " + path)
        return path

    def apply(self, changes):
        path = self.backup(quiet=True)
        pending = iter(changes.items())
        progress = tk.Toplevel(self)
        progress.title("Saving changes")
        progress.transient(self)
        progress.protocol("WM_DELETE_WINDOW", lambda: None)
        label = ttk.Label(progress, padding=20, width=36)
        label.pack()
        progress.grab_set()
        error = None
        lux = None

        # Pace requests so the controller has time to process each write and
        # let Tk repaint while larger batches are being sent.
        def step(written=0, attempt=0):
            nonlocal error
            try:
                if written < len(changes):
                    i, v = next(pending)
                    lux.store(i, v)
                    written += 1
                    if written < len(changes):
                        label.config(text="Wrote %d of %d values…" % (written, len(changes)))
                        progress.after(WRITE_GAP_MS, step, written)
                        return
                elif attempt:
                    self.params = lux.parameters()
                    if attempt >= VERIFY_ATTEMPTS or all(self.params[i] == v for i, v in changes.items()):
                        progress.destroy()
                        return
                label.config(text="Checking values (%d/%d)…" % (attempt + 1, VERIFY_ATTEMPTS))
                progress.after(VERIFY_DELAY_MS, step, written, attempt + 1)
            except Exception as ex:
                error = ex
                progress.destroy()

        try:
            lux = Lux(self.host.get().strip())
            progress.after(0, step)
            self.wait_window(progress)
        except Exception as ex:
            error = ex
            progress.destroy()
        finally:
            if lux is not None:
                lux.close()
        if error:
            messagebox.showerror("Write failed", "%s\n\nBackup: %s" % (error, path))
            return self.connect()
        bad = [i for i, v in changes.items() if self.params[i] != v]
        if bad:
            self.status.set("Could not verify %d value(s). Backup: %s" % (len(bad), path))
            return messagebox.showwarning(
                "Check values",
                "These parameters still differ after %d checks: %s" % (VERIFY_ATTEMPTS, bad),
            )
        self.status.set("Wrote %d value(s). Backup: %s" % (len(changes), path))


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    App(args[0] if args else "").mainloop()


if __name__ == "__main__":
    main()
