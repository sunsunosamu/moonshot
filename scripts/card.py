#!/usr/bin/env python3
"""Report card: one shareable picture of a moonshot speed result.

Every number on the card is read from saved tool output, never typed in:
  --bench   output of bench.py (save it with `| tee bench.txt`); the last run in the file is used
  --replay  one or more files with lines like "1097/1097 identical" (replay.py check, or your own harness)
  --tests   output of the project's test run (the pytest summary line)

The big number appears only when the benchmark verdict is `faster`, every replayed case is
identical, and no test failed. Otherwise the card says what is missing instead.

Usage: card.py --project NAME --bench bench.txt --replay replay.txt [--tests tests.txt]
               [--what "what the benchmark ran"] [--change "5 lines of Python"] [--lang en|zh] [--out card.svg]
--what defaults to "whole workload". Say so when the benchmark timed one function instead.
It writes the SVG and prints a plain-text version. Exit codes: 0 = verified faster, 1 = anything else.
"""
import argparse
import html
import re
import sys

REPO = "github.com/sunsunosamu/moonshot"
INK, INK2, DIM, LINE = "#efefef", "#9c9c9c", "#6f6f6f", "#303030"
GOOD, WARN, BAD = "#53c556", "#fbb315", "#dc3c3d"

T = {
    "en": {
        "title": "MOONSHOT · REPORT CARD", "tag": "EVIDENCE REQUIRED", "faster": "faster", "workload": "whole workload",
        "speed": "SPEED", "behavior": "BEHAVIOR", "tests": "TESTS", "change": "CHANGE",
        "outside": "outside the noise band (±{band}%, {rounds} paired rounds)",
        "inside": "inside the noise band (±{band}%, {rounds} paired rounds)",
        "slower": "slower than the baseline", "mismatch": "the program's output changed",
        "replay_ok": "{n} of {n} replayed cases identical", "replay_bad": "{bad} of {n} replayed cases differ",
        "replay_none": "no replayed cases: nothing was verified",
        "tests_ok": "{p} passed, 0 failed", "tests_bad": "{f} failed, {p} passed", "tests_none": "not supplied",
        "inconclusive": "inconclusive", "unverified": "not verified", "not_faster": "not faster",
        "spread": " · middle half of rounds: {lo}× to {hi}×",
    },
    "zh": {
        "title": "MOONSHOT · 成绩卡", "tag": "证据说话", "faster": "提速", "workload": "完整工作负载",
        "speed": "速度", "behavior": "行为", "tests": "测试", "change": "改动",
        "outside": "超出噪声带（±{band}%，{rounds} 轮配对测速）",
        "inside": "落在噪声带内（±{band}%，{rounds} 轮配对测速）",
        "slower": "比基线更慢", "mismatch": "程序输出变了",
        "replay_ok": "回放 {n} 条用例，全部一致", "replay_bad": "回放 {n} 条用例，{bad} 条不一致",
        "replay_none": "没有回放用例：什么也没验证",
        "tests_ok": "通过 {p} 项，失败 0 项", "tests_bad": "失败 {f} 项，通过 {p} 项", "tests_none": "未提供",
        "inconclusive": "无法确定", "unverified": "未通过验证", "not_faster": "没有变快",
        "spread": " · 中间一半轮次：{lo}× 到 {hi}×",
    },
}


def last(pattern, text):
    m = re.findall(pattern, text)
    return m[-1] if m else None


def read_bench(text):
    run = last(r"baseline ([\d.]+)s -> new ([\d.]+)s, ([\d.]+)x \(paired median of (\d+) rounds\)", text)
    verdict = last(r"verdict: (\w+)", text)
    if not run or not verdict:
        sys.exit("card: no bench.py result found in the --bench file")
    return {
        "base": float(run[0]), "new": float(run[1]), "x": float(run[2]), "rounds": run[3],
        "band": last(r"noise band ±([\d.]+)%", text) or "?", "machine": last(r"machine: (.+)", text) or "", "verdict": verdict,
        "spread": last(r"new version change ([+-][\d.]+)% to ([+-][\d.]+)%", text),
    }


def spread(bench, t):
    """The middle half of the rounds as a speedup range, so one lucky median cannot stand alone."""
    if not bench["spread"]:
        return ""
    lo, hi = sorted(1 / (1 + float(v) / 100) for v in bench["spread"] if float(v) > -100)
    return t["spread"].format(lo=f"{lo:.2f}" if lo < 10 else f"{lo:.1f}", hi=f"{hi:.2f}" if hi < 10 else f"{hi:.1f}")


def read_replay(texts):
    ok = total = 0
    for t in texts:
        for a, b in re.findall(r"(\d[\d,]*)\s*/\s*(\d[\d,]*) identical", t):
            ok += int(a.replace(",", ""))
            total += int(b.replace(",", ""))
    return ok, total


def read_tests(text):
    if text is None:
        return None
    n = lambda word: int(last(r"(\d+) " + word, text) or 0)
    return n("passed"), n("failed") + n("errors?")


def judge(bench, replay, tests, t):
    """Return (hero, hero_is_number, rows). Each row is (status, label, text); status is ok / warn / bad / none."""
    ok, total = replay
    fmt = dict(band=bench["band"], rounds=bench["rounds"])
    speed = {"faster": ("ok", t["outside"]), "noise": ("warn", t["inside"]), "slower": ("bad", t["slower"])}.get(
        bench["verdict"], ("bad", t["mismatch"])
    )
    rows = [(speed[0], t["speed"], speed[1].format(**fmt))]
    if total == 0:
        rows.append(("bad", t["behavior"], t["replay_none"]))
    elif ok == total:
        rows.append(("ok", t["behavior"], t["replay_ok"].format(n=f"{total:,}")))
    else:
        rows.append(("bad", t["behavior"], t["replay_bad"].format(n=f"{total:,}", bad=f"{total - ok:,}")))
    if tests is None:
        rows.append(("none", t["tests"], t["tests_none"]))
    elif tests[1] == 0 and tests[0] > 0:
        rows.append(("ok", t["tests"], t["tests_ok"].format(p=f"{tests[0]:,}")))
    else:
        rows.append(("bad", t["tests"], t["tests_bad"].format(p=f"{tests[0]:,}", f=f"{tests[1]:,}")))
    if any(r[0] == "bad" for r in rows[1:]) or bench["verdict"] == "output_mismatch":
        return t["unverified"], False, rows
    if bench["verdict"] == "noise":
        return t["inconclusive"], False, rows
    if bench["verdict"] != "faster":
        return t["not_faster"], False, rows
    x = bench["x"]
    return (f"{x:.2f}" if x < 10 else f"{x:.1f}" if x < 100 else f"{x:.0f}") + "×", True, rows


def icon(status, x, y):
    if status == "ok":
        return f'<path d="M{x} {y - 7} l7 7 l13 -15" fill="none" stroke="{GOOD}" stroke-width="3.5" stroke-linecap="round" stroke-linejoin="round"/>'
    if status == "bad":
        return f'<path d="M{x + 2} {y - 16} l16 16 m0 -16 l-16 16" fill="none" stroke="{BAD}" stroke-width="3.5" stroke-linecap="round"/>'
    if status == "warn":
        return f'<path d="M{x} {y - 8} h20" fill="none" stroke="{WARN}" stroke-width="3.5" stroke-linecap="round"/>'
    return f'<circle cx="{x + 10}" cy="{y - 8}" r="3" fill="{DIM}"/>'


def svg(project, bench, hero, is_number, rows, t, what):
    e = html.escape
    out = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 630" width="1200" height="630" '
        "font-family=\"-apple-system, 'Helvetica Neue', 'Segoe UI', 'PingFang SC', 'Microsoft YaHei', Arial, sans-serif\">",
        '<defs><radialGradient id="moon" cx="35%" cy="30%" r="75%"><stop offset="0" stop-color="#2b2e34"/>'
        '<stop offset="1" stop-color="#101216"/></radialGradient></defs>',
        '<rect width="1200" height="630" fill="#0a0c10"/>',
        '<circle cx="1120" cy="250" r="230" fill="url(#moon)"/>',
        '<circle cx="1040" cy="170" r="34" fill="#0a0c10" opacity="0.22"/><circle cx="1150" cy="300" r="54" fill="#0a0c10" opacity="0.18"/>'
        '<circle cx="1010" cy="330" r="18" fill="#0a0c10" opacity="0.2"/>',
        f'<text x="72" y="84" font-size="19" letter-spacing="6" fill="{INK2}">{e(t["title"])}</text>',
        f'<text x="72" y="160" font-size="38" font-weight="600" fill="{INK}">{e(project)}</text>',
    ]
    if is_number:
        # Two <text> elements, not <tspan>s: some renderers ignore a tspan's font-size. The word's x is an
        # estimate from the widest common system font, so it can sit further right but never overlaps.
        width = sum(0.3 if c == "." else 0.62 for c in hero) * 150
        out.append(f'<text x="66" y="318" font-size="150" font-weight="700" fill="{INK}">{e(hero)}</text>')
        out.append(f'<text x="{66 + width + 26:.0f}" y="318" font-size="50" fill="{INK2}">{e(t["faster"])}</text>')
    else:
        out.append(f'<text x="68" y="306" font-size="104" font-weight="700" fill="{INK}">{e(hero)}</text>')
    out.append(f'<text x="72" y="366" font-size="22" fill="{INK2}">{e(what)}: {bench["base"]:.2f} s → {bench["new"]:.2f} s{e(spread(bench, t)) if is_number else ""}</text>')
    out.append(f'<path d="M72 400 h56" stroke="{INK}" stroke-width="2"/><path d="M128 400 h1000" stroke="{LINE}" stroke-width="1"/>')
    for i, (status, label, text) in enumerate(rows):
        y = 448 + i * 38
        out.append(icon(status, 72, y))
        out.append(f'<text x="112" y="{y}" font-size="15" letter-spacing="3" fill="{INK2}">{e(label)}</text>')
        out.append(f'<text x="250" y="{y}" font-size="22" fill="{INK}">{e(text)}</text>')
    out.append(f'<text x="72" y="600" font-size="16" fill="{DIM}">{e(bench["machine"])}</text>')
    out.append(f'<text x="1128" y="600" font-size="16" text-anchor="end" fill="{INK2}">{REPO}</text>')
    out.append(f'<text x="1128" y="84" font-size="15" letter-spacing="5" text-anchor="end" fill="{INK2}">{e(t["tag"])}</text>')
    return "\n".join(out) + "\n</svg>\n"


def plain(project, bench, hero, is_number, rows, t, what):
    mark = {"ok": "[ok]", "bad": "[!!]", "warn": "[~~]", "none": "[  ]"}
    head = f"{hero} {t['faster']}" if is_number else hero
    lines = [t["title"], f"{project}: {head}  ({what}: {bench['base']:.2f} s -> {bench['new']:.2f} s{spread(bench, t) if is_number else ''})"]
    lines += [f"  {mark[s]} {label}: {text}" for s, label, text in rows]
    return "\n".join(lines + [f"  {bench['machine']} · {REPO}"])


def build(project, bench_text, replay_texts, tests_text, change, lang, what=None):
    t = T[lang]
    what = what or t["workload"]
    bench = read_bench(bench_text)
    hero, is_number, rows = judge(bench, read_replay(replay_texts), read_tests(tests_text), t)
    if change:
        rows.append(("none", t["change"], change))
    return svg(project, bench, hero, is_number, rows, t, what), plain(project, bench, hero, is_number, rows, t, what), is_number


def selftest():
    from xml.dom import minidom

    b = "baseline 2.133s -> new 0.259s, 7.95x (paired median of 9 rounds)\nnoise band ±14.8% (baseline vs itself), new version change -87.9% to -85.9%\nmachine: Darwin arm64, 10 cores, 2026-12-08\noutput: identical\nverdict: {}\n"
    good = ["t.t: 1097/1097 identical (400 recorded)", "4,000/4,000 identical (seed 1)"]
    s, p, ok = build("demo <1>", b.format("faster"), good, "366 passed, 17 skipped in 2.0s", "5 lines", "en")
    minidom.parseString(s)
    assert ok and "7.95×" in s and "5,097 of 5,097" in s and "366 passed" in p and "demo &lt;1&gt;" in s, p
    assert "7.09× to 8.26×" in s and "whole workload" in s, p
    s, p, ok = build("demo", b.format("faster"), good, None, None, "en", what="f() 8 times")
    assert "f() 8 times: 2.13 s" in s and "whole workload" not in s, p
    s, p, ok = build("demo", b.format("noise"), good, None, None, "en")
    assert not ok and "inconclusive" in s and "7.95×" not in s and "not supplied" in s, p
    s, p, ok = build("demo", b.format("faster"), ["1090/1097 identical"], "366 passed", None, "en")
    assert not ok and "not verified" in s and "7.95×" not in s and "7 of 1,097 replayed cases differ" in s, p
    s, p, ok = build("demo", b.format("faster"), ["nothing here"], "366 passed", None, "en")
    assert not ok and "nothing was verified" in s, p
    s, p, ok = build("demo", b.format("faster"), good, "1 failed, 364 passed in 2s", None, "zh")
    minidom.parseString(s)
    assert not ok and "未通过验证" in s and "失败 1 项" in s, p
    s, p, ok = build("demo", b.format("output_mismatch"), good, None, None, "en")
    assert not ok and "not verified" in s and "output changed" in s, p
    print("selftest ok")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--project")
    ap.add_argument("--bench")
    ap.add_argument("--replay", nargs="+", default=[])
    ap.add_argument("--tests")
    ap.add_argument("--what")
    ap.add_argument("--change")
    ap.add_argument("--lang", choices=sorted(T), default="en")
    ap.add_argument("--out", default="card.svg")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if not (a.project and a.bench and a.replay):
        ap.error("--project, --bench and --replay are required")
    read = lambda p: open(p, encoding="utf-8").read()
    s, p, ok = build(a.project, read(a.bench), [read(f) for f in a.replay], read(a.tests) if a.tests else None, a.change, a.lang, a.what)
    with open(a.out, "w", encoding="utf-8") as f:
        f.write(s)
    print(p + f"\n  -> {a.out}")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
