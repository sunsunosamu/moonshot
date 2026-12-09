#!/usr/bin/env python3
"""A/A benchmark.

Each round runs three times: the baseline, the baseline again as a control, and the new
version, in rotating order so drift is spread evenly across all three.
How much the baseline varies against itself is the noise band; the new version counts
as faster or slower only when its whole change lies outside that band.
It also compares stdout: if the baseline prints the same thing every run and the new
version differs, that is an output mismatch.
Method adapted from fast-anything's bench (https://github.com/EL4CTEO/fast-anything).

Usage: bench.py --base '<baseline command>' --new '<new command>' [--rounds 5]
Exit codes: 0 = faster or noise, 1 = slower, 2 = output mismatch or a command failed.
"""
import argparse
import os
import platform
import statistics
import subprocess
import sys
import time
from datetime import date


def quartiles(xs):
    """(q1, q3). With fewer than 4 samples, falls back to min and max."""
    if len(xs) < 4:
        return min(xs), max(xs)
    q1, _, q3 = statistics.quantiles(xs, n=4)
    return q1, q3


def verdict(aa, ab):
    """aa and ab are per-round % changes against the baseline; negative means faster. Returns (verdict, noise band)."""
    band = max(abs(q) for q in quartiles(aa))
    q1, q3 = quartiles(ab)
    return ("faster" if q3 < -band else "slower" if q1 > band else "noise"), band


def run(cmd):
    start = time.perf_counter()
    p = subprocess.run(cmd, shell=True, stdin=subprocess.DEVNULL, capture_output=True)
    wall = time.perf_counter() - start
    if p.returncode:
        err = p.stderr.decode(errors="replace")[-2000:]
        sys.exit(fail(f"command failed (exit {p.returncode}): {cmd}\n{err}"))
    return wall, p.stdout


def fail(msg):
    print(msg, file=sys.stderr)
    return 2


def first_diff(a, b):
    la, lb = a.splitlines(), b.splitlines()
    for n, (x, y) in enumerate(zip(la, lb), 1):
        if x != y:
            return f"line {n}: baseline {x[:200]!r}, new {y[:200]!r}"
    return f"line count differs: baseline {len(la)}, new {len(lb)}"


def selftest():
    aa = [-2.0, 1.0, 2.0, -1.0, 0.0]
    assert verdict(aa, [-50, -48, -52, -49, -51])[0] == "faster"
    assert verdict(aa, [20, 22, 19, 21, 25])[0] == "slower"
    assert verdict(aa, [1, -1, 2, 0, -2])[0] == "noise"
    # the change reaches into the noise band: a great median still does not count
    assert verdict(aa, [-90, -60, -30, 0, 1])[0] == "noise"
    assert first_diff(b"a\nb", b"a\nc").startswith("line 2")
    print("selftest ok")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", help="command that runs the baseline version")
    ap.add_argument("--new", help="command that runs the new version")
    ap.add_argument("--rounds", type=int, default=5, help="timed rounds, at least 3 (default 5)")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if not (a.base and a.new) or a.rounds < 3:
        ap.error("--base and --new are required, and --rounds must be at least 3")

    cmds = {"base": a.base, "ctrl": a.base, "new": a.new}
    order = ["base", "ctrl", "new"]
    _, ref = run(a.base)  # warm-up, not timed; its output is the reference for comparison
    run(a.new)
    rows, varies, bad = [], False, None
    for i in range(a.rounds):
        row = {}
        for k in order[i % 3:] + order[:i % 3]:
            row[k], out = run(cmds[k])
            if k == "new":
                bad = bad if bad is not None or out == ref else out
            else:
                varies |= out != ref
        rows.append(row)

    aa = [(r["ctrl"] - r["base"]) / r["base"] * 100 for r in rows]
    ab = [(r["new"] - r["base"]) / r["base"] * 100 for r in rows]
    v, band = verdict(aa, ab)
    q1, q3 = quartiles(ab)
    med = statistics.median
    print(f"baseline {med(r['base'] for r in rows):.3f}s -> new {med(r['new'] for r in rows):.3f}s, "
          f"{med(r['base'] / r['new'] for r in rows):.2f}x (paired median of {a.rounds} rounds)")
    print(f"noise band ±{band:.1f}% (baseline vs itself), new version change {q1:+.1f}% to {q3:+.1f}%")
    if band > 10:
        print("note: the noise band is above 10%, so this machine is busy; smaller changes cannot be confirmed. Rerun when it is quiet.")
    print(f"machine: {platform.system()} {platform.machine()}, {os.cpu_count()} cores, {date.today()}")
    if varies:
        print("output: the baseline prints something different every run, so output cannot be compared; rely on replay for behavior")
    elif bad is not None:
        print(f"output: differs. {first_diff(ref, bad)}")
        print("verdict: output_mismatch")
        return 2
    else:
        print("output: identical")
    print(f"verdict: {v}")
    return 1 if v == "slower" else 0


if __name__ == "__main__":
    sys.exit(main())
