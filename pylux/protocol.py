"""Client for the Luxtronic controller's binary protocol (TCP 8889), as used by the old wp.jar applet.

All values are big-endian int32 (see docs/protocol.md):
  3002 STORE_PARAMETER  send 3002, index, value        reply 3002, index
  3003 PARAMETERS       send 3003, 0                    reply 3003, count, count * int32
  3004 CALCULATED       send 3004, 0                    reply 3004, status, count, count * int32
  3005 VISIBILITY       send 3005, 0                    reply 3005, count, count * int8
Calculated values are indexed by enum position + 10, parameters by enum position.
"""
import json
import socket
import struct
from pathlib import Path

PORT = 8889
DATA = Path(__file__).resolve().parent / "data"
NAMES = json.load(open(DATA / "names.json"))


def recv_exact(s, n):
    buf = b""
    while len(buf) < n:
        chunk = s.recv(n - len(buf))
        if not chunk:
            raise ConnectionError("connection closed")
        buf += chunk
    return buf


def rint(s):
    return struct.unpack(">i", recv_exact(s, 4))[0]


class Lux:
    def __init__(self, host, port=PORT):
        self.s = socket.create_connection((host, port), timeout=10)

    def _req(self, cmd, arg=0):
        self.s.sendall(struct.pack(">ii", cmd, arg))
        if rint(self.s) != cmd:
            raise IOError("unexpected reply to %d" % cmd)

    def parameters(self):
        self._req(3003)
        n = rint(self.s)
        return list(struct.unpack(">%di" % n, recv_exact(self.s, 4 * n)))

    def calculated(self):
        self._req(3004)
        status = rint(self.s)
        n = rint(self.s)
        return status, list(struct.unpack(">%di" % n, recv_exact(self.s, 4 * n)))

    def visibility(self):
        self._req(3005)
        n = rint(self.s)
        return list(recv_exact(self.s, n))

    def close(self):
        self.s.close()

    def store(self, index, value):
        self.s.sendall(struct.pack(">iii", 3002, index, value))
        if rint(self.s) != 3002 or rint(self.s) != index:
            raise IOError("store failed")


def pname(i):
    p = NAMES["param"]
    return p[i] if i < len(p) else "?"


def cname(i):
    c = NAMES["calc"]
    return c[i - 10] if 0 <= i - 10 < len(c) else "?"
