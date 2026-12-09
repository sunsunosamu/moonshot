"""Referee: run one case generator under two versions of a library, in separate processes, and compare line by line.

refdiff.py <cases.py> <baseline PYTHONPATH> <candidate PYTHONPATH> <seed> <n> [python]
Prints "N/M identical (seed S)". Exit 2 on any difference. The answers come from the baseline run.
"""
import os, subprocess, sys

cases, base, cand, seed, n = sys.argv[1:6]
py = sys.argv[6] if len(sys.argv) > 6 else sys.executable


def run(path):
    env = dict(os.environ, PYTHONPATH=path, PYTHONHASHSEED="0")
    p = subprocess.run([py, cases, seed, n], env=env, capture_output=True, text=True)
    if p.returncode:
        sys.exit(f"generator failed under {path}:\n{p.stderr[-2000:]}")
    return p.stdout.splitlines()


a, b = run(base), run(cand)
if len(a) != int(n):
    sys.exit(f"expected {n} cases from the baseline, got {len(a)}")
bad = [i for i in range(len(a)) if i >= len(b) or a[i] != b[i]]
print(f"{len(a) - len(bad)}/{len(a)} identical (seed {seed})")
if bad:
    print("first differing cases:", bad[:10])
    sys.exit(2)
