"""Heating curve: which parameters belong to which circuit, their ranges, and the curve formula.

Ranges are taken from the applet's heizung/Heizkurven, HeizkurvenFest and Heizgrenze classes. The curve (outdoor
temperature ta -> setpoint) is reproduced from Heizkurven.HeizkurveBerrechnung:
    soll(ta) = foot + (end - 20) * (foot - ta) / (20 - (ta - foot) / 2)
It passes through (foot, foot). At -20 it equals `end` exactly only when the foot point is 20; otherwise it differs
slightly. The heating circuit is regulated on return temperature, the mixer
circuits on flow temperature. Pure logic, no GUI.
"""

# name, mode param, end, foot, lowering, fixed value, visibility index, calc: setpoint / actual, "Return"/"Flow"
ALL_CIRCUITS = [
    ("Heating circuit", 103, 11, 12, 13, 17, 0, 12, 11, "return"),
    ("Mixer circuit 1", 120, 14, 15, 16, 18, 5, 22, 21, "flow"),
    ("Mixer circuit 2", 121, 141, 142, 143, 145, 6, 25, 24, "flow"),
    ("Mixer circuit 3", 781, 774, 775, 776, 778, 209, 136, 137, "flow"),
]
# Kept above for reference but not shown. Remove a name here to show its panel again.
DISABLED_CIRCUITS = {"Mixer circuit 1", "Mixer circuit 2", "Mixer circuit 3"}
CIRCUITS = [c for c in ALL_CIRCUITS if c[0] not in DISABLED_CIRCUITS]
HEATING_LIMIT_ON, HEATING_LIMIT_TEMP, CALC_OUTDOOR = 699, 700, 15
# (min, max, step) in tenths of a degree
R_END, R_FOOT, R_LOW, R_FIXED, R_LIMIT = (200, 700, 5), (50, 350, 5), (-150, 100, 5), (200, 650, 5), (50, 300, 10)


def curve(ta, foot, end):
    return foot + (end - 20) * (foot - ta) / (20 - (ta - foot) / 2)
