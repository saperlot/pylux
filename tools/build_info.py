#!/usr/bin/env python3
"""Build lux_info.json (the live measurements) from the decompiled applet's service/Informationen.java.

  python3 tools/build_info.py SRC_DIR LANG_EN_PROPERTIES

Each entry: {section, label, calc (raw index in the 3004 reply), visi, kind, ...}
kinds: num (factor, unit, prec) | onoff | duration (h:mm:ss) | raw | code (heat pump type) | software | state | hex |
       ip | average (value / calc[pulses], run time per start)
"""
import json, re, sys
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "pylux" / "data"

SRC, LANG = sys.argv[1], sys.argv[2]
NAMES = json.load(open(DATA / "names.json"))
CALC = {n: i + 10 for i, n in enumerate(NAMES["calc"])}          # raw index = enum position + 10
VISI = {n: i - 2 for i, n in enumerate(NAMES["visi"])}

lang = {}
for line in open(LANG, encoding="latin-1"):
    if "=" in line:
        k, v = line.rstrip("\n").split("=", 1)
        lang[k] = re.sub(r"\\u([0-9a-fA-F]{4})", lambda m: chr(int(m[1], 16)), v)

src = open(f"{SRC}/service/Informationen.java").read()
kod = re.search(r"public enum eKodierung\s*\{(.*?);", open(f"{SRC}/eNums/eKodierung.java").read(), re.S)[1]
kodierung = [m[1] for m in re.finditer(r"^\s*(\w+)\(", kod, re.M)]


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
                if depth < 0:
                    break
            elif ch == "," and depth == 0:
                out.append(cur.strip()); cur = ""; continue
        cur += ch
    out.append(cur.strip())
    return out


def literal(expr):
    m = re.fullmatch(r'"((?:[^"\\]|\\.)*)"', expr.strip())
    if not m:
        return None
    s = re.sub(r"\\u([0-9a-fA-F]{4})", lambda x: chr(int(x[1], 16)), m[1])
    return lang.get(s, s) if s.startswith("Text_") else s


def ist(expr):
    m = re.search(r"ID_Ist\.(\w+)", expr)
    return CALC.get(m[1]) if m else None, (m[1] if m else None)


def visi(expr):
    n = expr.strip().split(".")[-1]
    return "always" if n == "ID_Visi_ImmerAnzeigen" else "never" if n == "ID_Visi_NieAnzeigen" else VISI.get(n)


def pretty(idname):
    return re.sub(r"^ID_(WEB_)?", "", idname).replace("_", " ")


sections = re.findall(r'this\.Sammlung\[(\d)\] = new EContainer\("(\w+)"\)', src)
SECTION = {int(i): lang.get(n, n) for i, n in sections}
entries, skipped = [], []
for m in re.finditer(r"this\.Sammlung\[(\d)\]\.add\((.*?)\)(?:\.setAlt\(.*?\))?;\n", src, re.S):
    sec = int(m[1])
    if sec not in (0, 1, 2, 4, 5, 6):
        continue
    a = split_args(m[2])
    idx, idname = ist(a[1] if len(a) > 1 else a[0])
    if idx is None:
        skipped.append((sec, a)); continue
    label = literal(a[0]) or pretty(idname)
    e = {"section": SECTION[sec], "label": label, "calc": idx, "id": idname, "visi": visi(a[2]) if len(a) > 2 else "always"}
    n = len(a)
    if n == 3:
        e["kind"] = "onoff"
    elif n == 4:
        t = int(a[3])
        e["kind"] = {4: "duration", 5: "raw", 3: "code", 6: "software", 7: "state", 14: "hex", 1: "ip"}.get(t)
        if e["kind"] is None:
            skipped.append((sec, a)); continue
    elif n in (5, 6) and re.fullmatch(r"\d+", a[3]):
        e.update(kind="num", factor=int(a[3]), unit=(literal(a[4]) or "").strip(), prec=int(a[5]) if n == 6 else None)
    elif n == 5 and "ID_Ist" in a[3]:
        e.update(kind="average", pulses=ist(a[3])[0])
    else:
        skipped.append((sec, a)); continue
    entries.append(e)

# labels the applet picks at runtime from a variable (see the top of Informationen.initGUI)
LABELS = {
    "ID_WEB_LIN_ANSAUG_VERDAMPFER": lang["Text_Ansaug_Verdampfer"], "ID_WEB_Zaehler_BetrZeitSW": lang["Text_BStdSW"],
    "ID_WEB_AnalogIn": lang["Text_AnalogIn"], "ID_WEB_AnalogIn2": lang["Text_AnalogIn2"],
    "ID_WEB_AnalogOut1": lang["Text_AnalogOut1"], "ID_WEB_AnalogOut2": lang["Text_AnalogOut2"],
    "ID_WEB_Durchfluss_WQ": lang["Text_DurchflussWQ"],
}
VISIS = {"ID_WEB_AnalogIn2": VISI["ID_Visi_IN_Analog_2"], "ID_WEB_Durchfluss_WQ": VISI["ID_Visi_IN_Durchfluss"]}
for e in entries:
    e["label"] = LABELS.get(e["id"], e["label"])
    if e["visi"] is None:
        e["visi"] = VISIS[e["id"]]
# the applet shows either the SEC (inverter) state or the classic state; keep the classic one
entries = [e for e in entries if e["id"] != "ID_WEB_SEC_BZ"]
for e in entries:
    if e["kind"] == "num" and e["factor"] == 1 and e["unit"] == "":
        e["kind"] = "raw"
STATES = [lang.get("Text_" + k, k) for k in ("Heizen", "Warmwasser", "Schwimmbad", "EVU", "Abtauen", "KeineAnforderung",
                                             "Ext_Energ", "Kuhlbetrieb")]
json.dump({"entries": entries, "kodierung": kodierung, "states": STATES}, open(DATA / "info.json", "w"), indent=1, ensure_ascii=False)
print(len(entries), "entries,", len(skipped), "skipped")
for s in skipped:
    print("  skipped", s[0], s[1][:3])
import collections
print(collections.Counter((e["section"], e["kind"]) for e in entries))
