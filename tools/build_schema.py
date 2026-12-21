#!/usr/bin/env python3
"""Build lux_schema.json from the CFR-decompiled applet sources.

  python3 tools/build_schema.py SRC_DIR LANG_EN_PROPERTIES

Extracts every `settings.add(ID_Param.X, "Text_label", ID_Visi.Y, access, ...)` declaration of the applet's generic
settings panels. Output entries:
  {panel, param, name, label, visi, access, kind: "num"|"enum", min,max,step,factor,unit  | options[]}
Numeric values are raw/factor on screen, exactly like the applet's Einstellung class.
"""
import json, re, sys
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "pylux" / "data"

SRC, LANG = sys.argv[1], sys.argv[2]
NAMES = json.load(open(DATA / "names.json"))
PARAM = {n: i for i, n in enumerate(NAMES["param"])}
VISI = {n: i - 2 for i, n in enumerate(NAMES["visi"])}      # applet: Connect.isVisible(ordinal - 2)

FORMATS = {  # applet's Einstellung.setFormatVars: format -> (factor, unit)
    0: (10, "h"), 1: (1, "min"), 2: (100, ""), 3: (10, "°C"), 4: (10, "K"), 5: (1, "m³/h"),
    6: (100, "V"), 7: (1, "%"), 8: (10, "%"), 9: (10, "kW"), 10: (1, "l/h"),
}
PANELS = {
    "einstellung/SystemEinstellung.java": "System",
    "einstellung/Temperaturen2.java": "Temperatures",
    "einstellung/Einst_Lueftung.java": "Ventilation",
    "einstellung/WMZ_Effizienzpumpe.java": "Heat meter / efficiency pump",
}

lang = {}
for line in open(LANG, encoding="latin-1"):
    if "=" in line:
        k, v = line.rstrip("\n").split("=", 1)
        lang[k] = re.sub(r"\\u([0-9a-fA-F]{4})", lambda m: chr(int(m[1], 16)), v)


def split_args(s):
    out, depth, cur, q = [], 0, "", False
    for ch in s:
        if ch == '"':
            q = not q
        if not q:
            if ch in "([{":
                depth += 1
            elif ch in ")]}":
                depth -= 1
                if depth < 0:           # end of the .add(...) call, e.g. ").setAlt(...)"
                    break
            elif ch == "," and depth == 0:
                out.append(cur.strip()); cur = ""; continue
        cur += ch
    out.append(cur.strip())
    return out


def text_of(expr):
    expr = expr.strip()
    parts = re.findall(r'"((?:[^"\\]|\\.)*)"', expr)
    if not parts:
        return None
    tr = [lang.get(p, p) if p.startswith("Text_") else p for p in parts]
    return " / ".join(tr) if "?" in expr and len(tr) > 1 else tr[0]


def load_items(src):
    arrays = {}
    for m in re.finditer(r"this\.(ITEM_\w+) = new String\[(\d+)\];", src):
        arrays[m[1]] = [None] * int(m[2])
    for m in re.finditer(r"this\.(ITEM_\w+)\[(\d+)\] = (.+?);\n", src):
        if m[1] in arrays and int(m[2]) < len(arrays[m[1]]):
            arrays[m[1]][int(m[2])] = text_of(m[3])
    for m in re.finditer(r"this\.(ITEM_\w+) = new String\[\]\{(.*?)\};", src, re.S):
        arrays[m[1]] = [text_of(x) for x in split_args(m[2])]
    return arrays


OVERRIDE_ARRAYS = {
    "ITEM_EINST_MEDIUM_WQ": [lang["Text_" + n] for n in ("Sole", "Wasser", "Nein", "Wasser_Sole")],
    "ITEM_EINST_WW_NH_Max": ["%.1fh" % (v / 10) for v in range(10, 101, 5)],      # buildOptListWithStep(10,100,5,10,"h")
    "Ctrl": [lang["Text_Manuell"], lang["Text_Automatik"]],
}


def num(s):
    try:
        return int(s)
    except ValueError:
        return None


entries, skipped = [], []
for path, panel in PANELS.items():
    src = open(f"{SRC}/{path}").read()
    arrays = load_items(src)
    for m in re.finditer(r"\.add\((ID_Param\.\w+),(.*?)\);\n", src, re.S):
        a = split_args(m[1] + "," + m[2])
        p = a[0].split(".")[1]
        if p not in PARAM or len(a) < 6:
            skipped.append((path, a[0], "short")); continue
        label = text_of(a[1]) or a[1]
        visi = a[2].split(".")[-1]
        e = {"panel": panel, "param": PARAM[p], "name": p, "label": label, "access": num(a[3]),
             "visi": "always" if visi == "ID_Visi_ImmerAnzeigen" else "never" if visi == "ID_Visi_NieAnzeigen" else VISI.get(visi)}
        rest = a[4:]
        nums = [num(x) for x in rest[:5]]
        if len(rest) == 5 and None not in nums and nums[3] in FORMATS:
            mn, mx, st, fmtn, _ = nums
            f, unit = FORMATS[fmtn]
            e.update(kind="num", min=mn, max=mx, step=st, factor=f, unit=unit)
        else:
            # options: either a single ITEM_ array reference or a list of labels
            opts = rest[1:]
            if len(opts) == 1 and "ITEM_" in opts[0]:
                arr = OVERRIDE_ARRAYS.get(re.search(r"ITEM_\w+", opts[0])[0]) or arrays.get(re.search(r"ITEM_\w+", opts[0])[0])
                if arr is None:
                    skipped.append((path, p, "unknown array " + opts[0])); continue
                e.update(kind="enum", options=arr)
            elif len(opts) == 1 and opts[0] in OVERRIDE_ARRAYS:
                e.update(kind="enum", options=OVERRIDE_ARRAYS[opts[0]])
            elif len(rest) == 5 and rest[3] == "EffType" and None not in (nums[0], nums[1], nums[2]):
                # the applet picks the pump signal type at runtime from the heat pump code (see WMZ_Effizienzpumpe)
                e.update(kind="num", min=nums[0], max=nums[1], step=nums[2], fmt="eff", factor=100, unit="V")
            elif opts and all(("\"" in o or o == "null") for o in opts):
                e.update(kind="enum", options=[text_of(o) if o != "null" else None for o in opts])
            else:
                skipped.append((path, p, "unparsed: " + ",".join(rest))); continue
        entries.append(e)

# one parameter declared several times: identical -> keep one; different (hardware dependent in the applet) -> ambiguous
by = {}
for e in entries:
    by.setdefault(e["param"], []).append(e)
entries = []
for p, group in by.items():
    key = lambda e: json.dumps({k: v for k, v in e.items() if k != "name"}, sort_keys=True)
    if len({key(e) for e in group}) == 1:
        entries.append(group[0])
    else:
        for e in group:
            e["ambiguous"] = True
            entries.append(e)
        print("  ambiguous:", p, [e["label"] for e in group])

json.dump(entries, open(DATA / "schema.json", "w"), indent=1, ensure_ascii=False)
print(len(entries), "settings;", len(skipped), "skipped")
for s in skipped:
    print("  skipped", s)
