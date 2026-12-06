#!/usr/bin/env python3
"""Talk to the major_chat firmware over serial (real board or QEMU via
--tcp host:port). Measures on-device speed and memory, and collects replies.

  python tools/board.py --port /dev/ttyACM0 --bench --prompts evals/prompts_100.txt --limit 10
  python tools/board.py --tcp localhost:5555 --prompts p.txt --limit 2   # QEMU
"""
import argparse
import json
import re
import socket
import sys
import time


class Link:
    def __init__(self, port=None, tcp=None, baud=115200):
        if tcp:
            h, p = tcp.split(":")
            self.s = socket.create_connection((h, int(p)))
            self.s.settimeout(0.5)
            self.ser = None
        else:
            import serial
            self.ser = serial.Serial(port, baud, timeout=0.5)
        self.buf = ""

    def write(self, line):
        data = (line + "\n").encode()
        if self.ser:
            self.ser.write(data)
        else:
            self.s.sendall(data)

    def read(self):
        try:
            b = self.ser.read(4096) if self.ser else self.s.recv(4096)
        except (socket.timeout, TimeoutError):
            b = b""
        # The ESP-IDF console sends CRLF; normalise so patterns can use \n.
        return b.decode("utf-8", "replace").replace("\r\n", "\n").replace("\r", "")

    def until(self, pattern, timeout):
        t0 = time.time()
        while time.time() - t0 < timeout:
            self.buf += self.read()
            m = re.search(pattern, self.buf)
            if m:
                out, self.buf = self.buf[:m.end()], self.buf[m.end():]
                return out, m
        raise TimeoutError(f"no {pattern!r} within {timeout}s; got {self.buf[-500:]!r}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port")
    ap.add_argument("--tcp")
    ap.add_argument("--bench", action="store_true")
    ap.add_argument("--prompts")
    ap.add_argument("--limit", type=int, default=100)
    ap.add_argument("--timeout", type=float, default=600)
    ap.add_argument("--max-new", type=int, default=0, help="send /max N first")
    ap.add_argument("--out")
    a = ap.parse_args()
    link = Link(a.port, a.tcp)
    boot, _ = link.until(r"EVT READY[^\n]*\n", a.timeout)
    print(boot)
    rep = {"boot_log": boot, "turns": []}
    for m in re.finditer(r"EVT mem (\w+) ([^\n]*)", boot):
        rep[f"mem_{m.group(1)}"] = dict(kv.split("=") for kv in m.group(2).split())
    if a.max_new:
        link.write(f"/max {a.max_new}")
        link.until(r"EVT params[^\n]*\n", 60)
    if a.bench:
        link.write("/bench")
        out, m = link.until(r"EVT bench tokens=(\d+) ms=(\d+) ms_per_tok=(\d+)", a.timeout)
        rep["bench_ms_per_tok"] = int(m.group(3))
        print(out)
    if a.prompts:
        lines = [l.strip() for l in open(a.prompts) if l.strip() and not l.startswith("#")]
        for line in lines[:a.limit]:
            link.write("/reset")
            link.until(r"EVT params[^\n]*\n", 60)
            conv = []
            for turn in line.split("||"):
                link.write(turn)
                out, m = link.until(r"EVT done tokens=(\d+) ms=(\d+) tok_s=([\d.]+) "
                                    r"stack_free_min=(\d+)\n", a.timeout)
                reply = out[:out.rfind("EVT done")].strip()
                conv.append({"user": turn, "reply": reply, "tokens": int(m.group(1)),
                             "ms": int(m.group(2)), "tok_s": float(m.group(3)),
                             "stack_free_min": int(m.group(4))})
                print(f"> {turn}\n{reply}\n  [{m.group(1)} tok, {m.group(2)} ms]")
            rep["turns"].append(conv)
    link.write("/mem")
    out, m = link.until(r"EVT mem now ([^\n]*)\n", 60)
    rep["mem_end"] = dict(kv.split("=") for kv in m.group(1).split())
    if a.out:
        json.dump(rep, open(a.out, "w"), indent=1)
    print(json.dumps({k: v for k, v in rep.items() if k not in ("boot_log", "turns")}, indent=1))


if __name__ == "__main__":
    sys.exit(main())
