"""Live measurements: which calculated values exist, how to format them, which are visible (from data/info.json,
extracted from the applet's information pages). Pure logic, no GUI."""
import json
import socket
import struct

from .protocol import DATA

INFO = json.load(open(DATA / "info.json"))
ENTRIES, KOD, STATES = INFO["entries"], INFO["kodierung"], INFO["states"]
INTERVAL_MS = 2000
WINDOWS = {"5 min": 300, "30 min": 1800, "1 hour": 3600}
SECTION_ORDER = ["Temperatures", "Input status", "Output status", "Operating hours", "Elapsed times", "Facility status"]


def hms(v):
    sign = "-" if v < 0 else ""
    v = abs(v)
    return "%s%02d:%02d:%02d" % (sign, v // 3600, v % 3600 // 60, v % 60)


def fmt(e, calc):
    """Format one entry like the applet's InfoElement.refresh()."""
    i = e["calc"]
    v = calc[i] if i < len(calc) else 0
    k = e["kind"]
    if k == "num":
        f = e["factor"]
        if f > 1:
            p = e.get("prec")
            txt = ("%.*f" % (p, v / f)) if p is not None else ("%.1f" if f == 10 else "%.2f" if f == 100 else "%s") % (v / f)
        else:
            txt = str(v)
        return (txt + " " + e["unit"]).strip()
    if k == "onoff":
        return "On" if v else "Off"
    if k == "duration":
        return hms(v)
    if k == "state":
        return STATES[v] if 0 <= v < len(STATES) else str(v)
    if k == "code":
        return KOD[v] if 0 < v < len(KOD) else "no code"
    if k == "software":
        s = chr(v)
        for j in range(1, 10):
            if i + j >= len(calc) or calc[i + j] == 0:
                break
            s += chr(calc[i + j])
        return s
    if k == "hex":
        return "%X" % (v & 0xFFFFFFFF)
    if k == "ip":
        return socket.inet_ntoa(struct.pack(">I", v & 0xFFFFFFFF))
    if k == "average":
        p = calc[e["pulses"]] if e["pulses"] < len(calc) else 0
        if p > 0:
            s = v // p
            return "%d:%02d h" % (s // 3600, s % 3600 // 60)
        return "-"
    return str(v)


def plot_value(e, calc):
    """numeric value for the history chart, or None if the entry can't be plotted"""
    v = calc[e["calc"]]
    if e["kind"] == "num":
        return v / e["factor"]
    if e["kind"] == "onoff":
        return 1 if v else 0
    return None


def is_visible(e, flags, include_hidden=False):
    """same rule as the applet: the controller's visibility flag decides"""
    v = e["visi"]
    if v == "never":
        return False
    if v == "always" or include_hidden:
        return True
    return v < len(flags) and flags[v] == 1


def reported(e, calc):
    """False for values this controller/firmware does not send at all (index beyond the reply)"""
    return e["calc"] < len(calc) and e.get("pulses", 0) < len(calc)
