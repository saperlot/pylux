"""Weekly timers (Schaltuhren): which parameters hold which schedule, and how to decode and encode them.

Layout taken from the applet's schaltuhren/SU class. Pure logic, no GUI."""

# (title, index of the type parameter, channels per day, packed encoding, meaning of the slots)
# meaning: day = day-mode hours (night lowering outside), block = blocked hours, ? = not confirmed (shown as blocked)
ALL_TIMERS = [
    ("Heating circuit", 222, 3, False, "day"),
    ("Mixer circuit 1", 283, 3, False, "?"),
    ("Mixer circuit 2", 344, 3, False, "?"),
    ("Mixer circuit 3", 788, 3, False, "?"),
    ("Hot water", 405, 5, False, "block"),
    ("Circulation", 506, 5, False, "?"),
    ("Swimming pool", 607, 3, False, "?"),
    ("Ventilation", 895, 3, True, "?"),
]
# Timers kept above for reference but not shown. Remove a name here to show its tab again.
DISABLED_TIMERS = {"Mixer circuit 1", "Mixer circuit 2", "Mixer circuit 3", "Circulation", "Swimming pool"}
TIMERS = [t for t in ALL_TIMERS if t[0] not in DISABLED_TIMERS]
TYPES = ["Mon-Sun (one schedule)", "Mon-Fri / Sat-Sun", "Each day separately"]
NOTES = {
    "day": "Yellow = day-mode hours (all slots combined). The rest of the day is night lowering (Nachtabsenkung). Unused slot = 00:00 – 00:00.",
    "block": "Red = blocked hours (all slots combined); green = running allowed. Unused slot = 00:00 – 00:00.",
    "?": "Meaning of these slots not confirmed; shown as blocked hours (red). Unused slot = 00:00 – 00:00.",
}
GROUPS = [
    ["Mon-Sun"],
    ["Mon-Fri", "Sat-Sun"],
    ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"],
]


# ---- protocol helpers (layout taken from the applet's schaltuhren/SU class) -------------------
def slot_start(base, kan, packed, typ, night):
    m = 1 if packed else 2
    o = 1
    if typ > 0:
        o += kan * m
    if typ > 1:
        o += kan * m * 2
    if night:
        o += kan * m * 10
    return base + o


def decode(params, base, kan, packed, typ, night):
    """-> {param index: value} and [[(start_s, end_s) per channel] per group]"""
    ptr = slot_start(base, kan, packed, typ, night)
    groups = []
    for _ in GROUPS[typ]:
        chans = []
        for _ in range(kan):
            if packed:
                v = params[ptr]
                chans.append(((v & 0xFFFF) * 60, (v >> 16) * 60))
                ptr += 1
            else:
                chans.append((params[ptr], params[ptr + 1]))
                ptr += 2
        groups.append(chans)
    return groups


def encode(base, kan, packed, typ, night, groups):
    out = {}
    ptr = slot_start(base, kan, packed, typ, night)
    for chans in groups:
        for start, end in chans:
            if packed:
                out[ptr] = (start // 60) | ((end // 60) << 16)
                ptr += 1
            else:
                out[ptr], out[ptr + 1] = start, end
                ptr += 2
    return out


def fmt(sec):
    return "%02d:%02d" % (sec // 3600, sec % 3600 // 60)


def parse(text):
    h, m = text.strip().split(":")
    h, m = int(h), int(m)
    if not (0 <= h <= 23 and 0 <= m <= 59):
        raise ValueError
    return h * 3600 + m * 60


# ---- GUI ---------------------------------------------------------------------------------------
