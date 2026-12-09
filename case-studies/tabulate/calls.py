# Referee app: imports tabulate the normal way and calls it with the same random tables as diff.py.
import random, sys, math, datetime as dt
import tabulate as T
sys.argv = ["diff", "-", "-", sys.argv[1], sys.argv[2]]
src = open(__file__.replace("calls.py", "diff.py")).read()
start = src.index("r = random.Random(seed)")
gen = src[start:src.index("def run(")]
seed, n = int(sys.argv[3]), int(sys.argv[4]); old = T
exec(gen)
r = random.Random(seed)
for i in range(n):
    ncol = r.randint(1, 6); kinds = [r.choice([0, 0, 1, 2, 3, 4]) for _ in range(ncol)]
    rows = [[col_cell(kd) for kd in kinds] for _ in range(r.randint(0, 12))]
    fmt = r.choice(T.tabulate_formats)
    kw = r.choice([{}, {}, {}, {"headers": [f"h{j}" for j in range(ncol)]}, {"headers": "firstrow"}, {"floatfmt": ".2f"}, {"missingval": "?"}])
    try: T.tabulate(rows, tablefmt=fmt, **kw)
    except Exception: pass
