#!/usr/bin/env python3
"""A/A 对照基准。

每轮跑三次：基线、基线对照、新版，顺序轮换让漂移均摊到三方。
基线对自己的波动就是噪声带；新版的变化整体落在噪声带之外才判更快或更慢。
同时比较标准输出：基线自己每次一致而新版不同，判输出不一致。
方法取自 fast-anything 的 bench（https://github.com/EL4CTEO/fast-anything）。

用法: bench.py --base '<基线命令>' --new '<新版命令>' [--rounds 5]
退出码: 0 = faster 或 noise，1 = slower，2 = 输出不一致或命令失败。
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
    """(q1, q3)。不足 4 个样本时退化为最小值和最大值。"""
    if len(xs) < 4:
        return min(xs), max(xs)
    q1, _, q3 = statistics.quantiles(xs, n=4)
    return q1, q3


def verdict(aa, ab):
    """aa、ab 是每轮相对基线的变化百分比，负数表示更快。返回 (判定, 噪声带)。"""
    band = max(abs(q) for q in quartiles(aa))
    q1, q3 = quartiles(ab)
    return ("faster" if q3 < -band else "slower" if q1 > band else "noise"), band


def run(cmd):
    start = time.perf_counter()
    p = subprocess.run(cmd, shell=True, stdin=subprocess.DEVNULL, capture_output=True)
    wall = time.perf_counter() - start
    if p.returncode:
        err = p.stderr.decode(errors="replace")[-2000:]
        sys.exit(fail(f"命令失败（退出码 {p.returncode}）: {cmd}\n{err}"))
    return wall, p.stdout


def fail(msg):
    print(msg, file=sys.stderr)
    return 2


def first_diff(a, b):
    la, lb = a.splitlines(), b.splitlines()
    for n, (x, y) in enumerate(zip(la, lb), 1):
        if x != y:
            return f"第 {n} 行: 基线 {x[:200]!r}，新版 {y[:200]!r}"
    return f"行数不同: 基线 {len(la)} 行，新版 {len(lb)} 行"


def selftest():
    aa = [-2.0, 1.0, 2.0, -1.0, 0.0]
    assert verdict(aa, [-50, -48, -52, -49, -51])[0] == "faster"
    assert verdict(aa, [20, 22, 19, 21, 25])[0] == "slower"
    assert verdict(aa, [1, -1, 2, 0, -2])[0] == "noise"
    # 变化范围跨进噪声带：中位数再好看也不算
    assert verdict(aa, [-90, -60, -30, 0, 1])[0] == "noise"
    assert first_diff(b"a\nb", b"a\nc").startswith("第 2 行")
    print("selftest ok")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", help="运行基线版本的命令")
    ap.add_argument("--new", help="运行新版本的命令")
    ap.add_argument("--rounds", type=int, default=5, help="计时轮数，至少 3（默认 5）")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if not (a.base and a.new) or a.rounds < 3:
        ap.error("需要 --base 和 --new，且 --rounds 至少为 3")

    cmds = {"base": a.base, "ctrl": a.base, "new": a.new}
    order = ["base", "ctrl", "new"]
    _, ref = run(a.base)  # 预热，不计时；它的输出作为比较基准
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
    print(f"基线 {med(r['base'] for r in rows):.3f}s → 新版 {med(r['new'] for r in rows):.3f}s，"
          f"{med(r['base'] / r['new'] for r in rows):.2f}×（{a.rounds} 轮配对中位数）")
    print(f"噪声带 ±{band:.1f}%（基线对自己），新版变化 {q1:+.1f}% 到 {q3:+.1f}%")
    print(f"机器: {platform.system()} {platform.machine()}，{os.cpu_count()} 核，{date.today()}")
    if varies:
        print("输出: 基线自己每次输出都不同，无法比较整体输出，行为一致性只能靠回放")
    elif bad is not None:
        print(f"输出: 不一致。{first_diff(ref, bad)}")
        print("判定: output_mismatch")
        return 2
    else:
        print("输出: 一致")
    print(f"判定: {v}")
    return 1 if v == "slower" else 0


if __name__ == "__main__":
    sys.exit(main())
