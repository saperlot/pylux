"""Command line tool for Luxtronic heat pump controllers (read-only unless `set ... --write`).

  python -m pylux.cli HOST dump [--json]          show parameters, calculated values, visibility with names
  python -m pylux.cli HOST backup FILE            save parameters in the applet's "index=value" format
  python -m pylux.cli HOST diff FILE              compare the controller with a backup file
  python -m pylux.cli HOST set INDEX VALUE --write   change ONE parameter (refuses without --write)
  python -m pylux.cli mock [BACKUP [DUMP]]        run a fake controller on 127.0.0.1:8889 for testing
"""
import json
import random
import re
import socket
import struct
import sys
import threading

from .protocol import NAMES, PORT, Lux, cname, pname, rint


def cmd_dump(host, as_json):
    lux = Lux(host)
    params = lux.parameters()
    status, calc = lux.calculated()
    visi = lux.visibility()
    if as_json:
        print(json.dumps({
            "parameters": {i: {"name": pname(i), "value": v} for i, v in enumerate(params)},
            "calculated": {i: {"name": cname(i), "value": v} for i, v in enumerate(calc)},
            "visibility": visi, "status": status}, indent=1))
        return
    print("# parameters (%d)" % len(params))
    for i, v in enumerate(params):
        print("%4d  %-34s %d" % (i, pname(i), v))
    print("\n# calculated values (%d), status %d" % (len(calc), status))
    for i, v in enumerate(calc):
        if cname(i) != "?":
            print("%4d  %-34s %d" % (i, cname(i), v))
    print("\n# visibility flags: %d, %d visible" % (len(visi), sum(1 for x in visi if x == 1)))


def cmd_backup(host, path):
    params = Lux(host).parameters()
    with open(path, "w") as f:
        for i in range(1, len(params)):
            f.write("%d=%d\n" % (i, params[i]))
    print("wrote %d parameters to %s" % (len(params) - 1, path))


def cmd_diff(host, path):
    params = Lux(host).parameters()
    n = 0
    for line in open(path):
        if "=" not in line:
            continue
        i, v = (int(x) for x in line.split("="))
        cur = params[i] if i < len(params) else None
        if cur != v:
            n += 1
            print("%4d  %-34s file=%d  controller=%s" % (i, pname(i), v, cur))
    print("%d difference(s)" % n)


def cmd_set(host, index, value, write):
    lux = Lux(host)
    params = lux.parameters()
    old = params[index]
    print("%d %s: %d -> %d" % (index, pname(index), old, value))
    if not write:
        print("dry run; add --write to apply. Take a `backup` first.")
        return
    lux.store(index, value)
    print("stored; now reads", Lux(host).parameters()[index])


def start_mock(backup=None, dump=None, host="127.0.0.1", port=PORT, background=False):
    """Fake controller for testing. `backup`/`dump` replay the output of the `backup` / `dump` commands.
    Returns the listening socket when background=True, otherwise serves forever."""
    params = [0] * 1123
    if backup:
        for line in open(backup):
            if "=" in line:
                i, v = (int(x) for x in line.split("="))
                params[i] = v
    calc = [random.randint(0, 500) for _ in range(len(NAMES["calc"]) + 10)]
    if dump:                                    # replay the calculated values of a `dump` output, with a little jitter
        calc = [0] * len(calc)
        sec = False
        for line in open(dump):
            if line.startswith("# calculated"):
                sec = True
            elif line.startswith("# visib"):
                sec = False
            elif sec:
                m = re.match(r"\s*(\d+)\s+\S+\s+(-?\d+)$", line)
                if m:
                    calc[int(m[1])] = int(m[2])
        calc = calc[:max(i for i, v in enumerate(calc) if v) + 1]   # a real controller sends only what it has
    jitter = range(10, 29)
    visi = [1] * len(NAMES["visi"])

    def serve(c):
        try:
            while True:
                cmd = rint(c); arg = rint(c)
                if cmd == 3002:
                    val = rint(c); params[arg] = val
                    c.sendall(struct.pack(">ii", 3002, arg))
                elif cmd == 3003:
                    c.sendall(struct.pack(">ii%di" % len(params), 3003, len(params), *params))
                elif cmd == 3004:
                    if dump:
                        for i in jitter:
                            if calc[i] not in (0, -500):
                                calc[i] += random.choice((-1, 0, 0, 1))
                    c.sendall(struct.pack(">iii%di" % len(calc), 3004, 0, len(calc), *calc))
                elif cmd == 3005:
                    c.sendall(struct.pack(">ii", 3005, len(visi)) + bytes(visi))
        except ConnectionError:
            pass

    srv = socket.create_server((host, port))

    def accept_loop():
        while True:
            try:
                c, _ = srv.accept()
            except OSError:
                return
            threading.Thread(target=serve, args=(c,), daemon=True).start()

    if background:
        threading.Thread(target=accept_loop, daemon=True).start()
        return srv
    print("mock controller on %s:%d" % (host, srv.getsockname()[1]))
    accept_loop()


def main(argv=None):
    a = list(sys.argv[1:] if argv is None else argv)
    if a[:1] == ["mock"]:
        start_mock(a[1] if len(a) > 1 else None, a[2] if len(a) > 2 else None)
    elif len(a) >= 2 and a[1] == "dump":
        cmd_dump(a[0], "--json" in a)
    elif len(a) == 3 and a[1] == "backup":
        cmd_backup(a[0], a[2])
    elif len(a) == 3 and a[1] == "diff":
        cmd_diff(a[0], a[2])
    elif len(a) >= 4 and a[1] == "set":
        cmd_set(a[0], int(a[2]), int(a[3]), "--write" in a)
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
