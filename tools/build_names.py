#!/usr/bin/env python3
"""Build pylux/data/names.json (parameter, calculated-value and visibility names) from the decompiled applet.

  java -jar cfr.jar wp.jar --outputdir src
  python3 tools/build_names.py src

The position of a name in its enum is its index in the protocol (calculated values: position + 10).
"""
import json
import sys
from pathlib import Path

SRC = Path(sys.argv[1])
DATA = Path(__file__).resolve().parents[1] / "pylux" / "data"


def enum_names(path):
    body = path.read_text().split("{", 1)[1].split(";", 1)[0]
    return [n.strip() for n in body.split(",") if n.strip()]


names = {"param": enum_names(SRC / "eNums/ID_Param.java"),
         "calc": enum_names(SRC / "eNums/ID_Ist.java"),
         "visi": enum_names(SRC / "eNums/ID_Visi.java")}
json.dump(names, open(DATA / "names.json", "w"))
print({k: len(v) for k, v in names.items()})
