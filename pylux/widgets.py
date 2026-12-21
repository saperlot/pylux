"""Small widgets shared by the tabs."""
from tkinter import ttk

ON, OFF = "\u2611", "\u2610"      # ballot box with / without check mark


class CheckBox(ttk.Label):
    """A checkbox that always draws a real check mark (the platform theme draws a filled square for 'checked',
    which is easy to misread). Behaves like ttk.Checkbutton: variable, command, click or space to toggle."""

    def __init__(self, parent, text, variable, command=None, **kw):
        super().__init__(parent, cursor="hand2", takefocus=True, **kw)
        self.label, self.var, self.command = text, variable, command
        self.bind("<Button-1>", self.toggle)
        self.bind("<space>", self.toggle)
        self.var.trace_add("write", lambda *a: self.refresh())
        self.refresh()

    def refresh(self):
        self.config(text="%s  %s" % (ON if self.var.get() else OFF, self.label))

    def toggle(self, event=None):
        self.var.set(not self.var.get())
        if self.command:
            self.command()
