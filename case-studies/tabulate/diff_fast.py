# Differential replay: same inputs through baseline and candidate tabulate; outputs must match exactly.
import importlib.util, random, sys, math, datetime as dt
def load(name, path):
    s = importlib.util.spec_from_file_location(name, path + "/tabulate/__init__.py"); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
old = load("t_old", sys.argv[1])
if sys.argv[2].startswith("import:"):  # import normally, so an installed shim (e.g. a Rust port) is active
    sys.path.insert(0, sys.argv[2][len("import:"):]); import tabulate as new
    print("candidate tabulate():", type(new.tabulate).__name__)
else:
    new = load("t_new", sys.argv[2])
seed, n = int(sys.argv[3]), int(sys.argv[4])
r = random.Random(seed)
EDGE = [None, "", " ", "0", "-0", "-0.0", 0, -0.0, 1.0, float("nan"), float("inf"), "inf", "NaN", "1e23456", "1,000", "1,0000",
        "1,000.5", "+3", "True", "False", True, False, b"bytes", b"12", "\x1b[31m42\x1b[0m", "|pipe|", "a&b%c$d#e_f{g}h~i^j\\k",
        "日本語", "γάμμα", "é", "😀", "line\nbreak", "\t", 10**30, -1, 3.14159, dt.date(2020, 1, 2), "0x1F", "1_000", " 5 "]
EDGE = [e for e in EDGE if not isinstance(e, (bytes, dt.date)) and not (isinstance(e, int) and abs(e) >= 2**63)
        and not (isinstance(e, str) and any(c in e for c in "\x1b\n\r\x01"))]
FAST_FMTS = ["simple","plain","grid","simple_grid","rounded_grid","heavy_grid","double_grid","fancy_grid","outline","pipe","github","orgtbl","presto","psql"]
def cell():
    k = r.random()
    if k < .35: return r.choice(EDGE)
    if k < .55: return r.randint(-10**9, 10**9)
    if k < .7: return r.uniform(-1e6, 1e6)
    if k < .85: return "".join(r.choice("abc|&$_ 019.,-éx日\t\x1c ") for _ in range(r.randint(0, 9)))
    return str(r.choice([r.randint(-999, 999), round(r.uniform(-99, 99), r.randint(0, 4))]))
def col_cell(kind):  # homogeneous columns too, so numeric/bool paths get exercised
    return {0: cell, 1: lambda: r.randint(-10**6, 10**6), 2: lambda: r.uniform(-1e3, 1e3), 3: lambda: r.choice([True, False, None]),
            4: lambda: str(r.randint(-99, 99))}[kind]()
def run(m, *a, **k):
    try: return ("ok", m.tabulate(*a, **k))
    except Exception as e: return ("err", type(e).__name__)
bad = 0
for i in range(n):
    ncol = r.randint(1, 6); kinds = [r.choice([0, 0, 1, 2, 3, 4]) for _ in range(ncol)]
    rows = [[col_cell(kd) for kd in kinds] for _ in range(r.randint(0, 12))]
    fmt = r.choice(FAST_FMTS)
    kw = r.choice([{}, {"headers": [f"h{j}" for j in range(ncol)]}, {"headers": [r.choice(["名前", "x", "", "a|b", "γ"]) for j in range(r.randint(0, ncol))]}])
    if not rows: rows = [[col_cell(kd) for kd in kinds]]
    a, b = run(old, rows, tablefmt=fmt, **kw), run(new, rows, tablefmt=fmt, **kw)
    if a != b:
        bad += 1
        if bad <= 3: print("MISMATCH", fmt, kw, rows[:2], a[1][:80], b[1][:80])
print(f"{n - bad}/{n} identical (seed {seed})")
sys.exit(1 if bad else 0)
