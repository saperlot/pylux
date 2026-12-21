"""Generic settings: range / option handling for every parameter in data/schema.json (extracted from the applet's own
declarations). Pure logic, no GUI."""
import json

from .protocol import DATA

SCHEMA = json.load(open(DATA / "schema.json"))

LEVELS = [("User", 1), ("Installer", 2), ("Service", 4), ("Administrator", 8)]
CALC_CODE_WP, CALC_CODE_WP_2 = 78, 230          # ID_WEB_Code_WP_akt, ID_WEB_Code_WP_akt_2 (raw calculated index)


class Setting:
    """One editable parameter with its range / options, behaving like the applet's Einstellung class."""

    def __init__(self, d, calc):
        self.d = d
        self.param, self.label, self.panel = d["param"], d["label"], d["panel"]
        self.kind, self.access = d["kind"], d["access"]
        if self.kind == "enum":
            self.options = [(i, o) for i, o in enumerate(d["options"]) if o is not None]
        else:
            self.min, self.max, self.step = d["min"], d["max"], d["step"]
            self.factor, self.unit = d["factor"], d["unit"]
            if d.get("fmt") == "eff":                       # pump signal type, chosen like WMZ_Effizienzpumpe does
                if calc[CALC_CODE_WP_2] > 0:
                    self.factor, self.unit = 1, "l/h"
                elif calc[CALC_CODE_WP] > 56:
                    self.factor, self.unit = 1, "%"

    def show(self, raw):
        if self.kind == "enum":
            return dict(self.options).get(raw, "? (%d)" % raw)
        v = raw / self.factor
        return ("%.2f" if self.factor == 100 else "%.1f" if self.factor > 1 else "%d") % v

    def range_text(self):
        if self.kind == "enum":
            return ""
        f = self.factor
        return "%s … %s (step %s)" % (self.min / f, self.max / f, self.step / f)

    def parse(self, text):
        """user text -> raw value, or raises ValueError with a message"""
        if self.kind == "enum":
            for i, o in self.options:
                if o == text:
                    return i
            raise ValueError("Choose one of the listed options.")
        try:
            raw = round(float(text.replace(",", ".")) * self.factor)
        except ValueError:
            raise ValueError("Not a number: %r" % text)
        if not (self.min <= raw <= self.max):
            raise ValueError("%s is outside the allowed range %s %s" % (text, self.range_text(), self.unit))
        if self.step and (raw - self.min) % self.step:
            raise ValueError("Value must be a multiple of %s %s from the minimum." % (self.step / self.factor, self.unit))
        return raw
