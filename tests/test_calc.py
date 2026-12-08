"""The calculator: C (engine/include/nd_calc.h) and Python (major/sample.py) agree with each other and with exact arithmetic."""
import ctypes
import os
import random
import subprocess
from decimal import ROUND_HALF_UP, Decimal

from major.sample import calc, said, uncomma

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_calc(tmp_path):
    (tmp_path / "c.c").write_text('#include "nd_calc.h"\nint run(const char *s, int n, char *r) { return nd_calc(s, (size_t)n, r, 32); }\nint unc(char *s, int n) { return (int)nd_calc_uncomma(s, (size_t)n); }\nint sd(const char *s, int n, const char *r) { return nd_calc_said(s, (size_t)n, r); }\n')
    subprocess.run(["cc", "-shared", "-fPIC", "-Wall", "-Werror", "-fsanitize=undefined", "-fno-sanitize-recover", "-I", f"{ROOT}/engine/include", str(tmp_path / "c.c"), "-o", str(tmp_path / "c.so")], check=True)
    lib = ctypes.CDLL(str(tmp_path / "c.so"))

    def c(t):
        b, r = t.encode(), ctypes.create_string_buffer(32)
        b = b[-64:]
        n = lib.run(b, len(b), r)
        return r.raw[:n].decode()

    for t, want in {"Thinking: 763 + 918 =": " 1681", "812 - 377 =": " 435", "a\n5 - 9 =": " -4", "4312 x 87 =": " 375144", "5000 / 13 =": " 384.62", "15 / 2 =": " 7.5", "3 / 0 =": " undefined", "2.5 x 4 =": " 10", "-4 + 9 =": " 5", "999999999 x 999999999 =": " 999999998000000001",
                    "1 + 2 + 3 =": "", "12 =": "", "= 4 + 5 =": "", "1234567890 + 1 =": "", "66 = 50 + 16 =": "", "": "", "=": "", "x =": "", "3 4 + 5 =": "", "7*8=": " 56", "1.234 + 1 =": "", "5 - -2 =": " 7", "5 -2 =": ""}.items():
        assert c(t) == want and calc(t) == want, (t, c(t), calc(t), want)
    rng = random.Random(1)
    for _ in range(60000):
        n = lambda: ("-" if rng.random() < .05 else "") + str(rng.randint(0, 10 ** rng.randint(1, 9) - 1)) + (f".{rng.randint(0, 10 ** 2 - 1):02d}" if rng.random() < .2 else "")
        a, b, o = n(), n(), rng.choice("+-x*/")
        got = c(f"Thinking: {a} {o} {b} =")
        assert got == calc(f"Thinking: {a} {o} {b} ="), (a, o, b, got)
        if got in ("", " undefined"):
            assert Decimal(b) == 0 and o == "/" or o in "x*" and ("." in a or "." in b), (a, o, b)
            continue
        x, y = Decimal(a), Decimal(b)
        v = x + y if o == "+" else x - y if o == "-" else x / y if o == "/" else x * y
        assert Decimal(got.strip()) == v.quantize(Decimal("0.01"), ROUND_HALF_UP), (a, o, b, got, v)
    for _ in range(60000):
        t = "".join(rng.choice("0123456789 +-x*/=.,a\n") for _ in range(rng.randint(0, 12))) + rng.choice(["=", " =", ""])
        assert c(t) == calc(t), (t, c(t), calc(t))

    def u(t):
        b = ctypes.create_string_buffer(t.encode())
        n = lib.unc(b, len(t))
        return b.raw[:n].decode()

    for t, want in {"1,250 plus 3,499": "1250 plus 3499", "1,234,567": "1234567", "1, 2, 3": "1, 2, 3", "1,2,3": "1,2,3", "in 1998,2000 came": "in 1998,2000 came", "a,123": "a,123", ",100": ",100", "5,": "5,"}.items():
        assert u(t) == want == uncomma(t), (t, u(t), uncomma(t))
    for _ in range(60000):
        t = "".join(rng.choice("0123456789,,, a") for _ in range(rng.randint(0, 14)))
        assert u(t) == uncomma(t), (t, u(t), uncomma(t))

    for t, r, want in (("5 + 6 = 11\nAnswer: 5 plus 6 is 11", " 11", 1), ("5 + 6 = 11\nAnswer: 5 plus 6 is 1", " 11", 0), ("10 / 10 = 1\nAnswer: 1", " 1", 0), ("3 + 8 = 11", " 11", 0), ("4 - 9 = -5\nAnswer: 4 minus 9 is -5", " -5", 1), ("7 / 2 = 3.5\nAnswer: 3.5", " 3.5", 0), ("16 - 15 = 1\nAnswer: 1", " 1", 0), ("2 x 12.50 = 25\nAnswer: 2 cost $25", " 25", 1), ("3 / 0 = undefined\nAnswer: 3", " undefined", 0)):
        assert lib.sd(t.encode(), len(t), r.encode()) == want == said(t, r), (t, r, want, said(t, r))
    for _ in range(60000):
        t = "".join(rng.choice(["1", "2", "12", "1", ".", " ", "-", "=", "\nAnswer:", "a"]) for _ in range(rng.randint(0, 12))); r = " " + rng.choice(["", "-"]) + rng.choice(["1", "2", "12", "11", "1.2", "21"])
        assert lib.sd(t.encode(), len(t), r.encode()) == said(t, r), (t, r, said(t, r))
