# Workload: realistic mixed tables through common formats. Prints a hash of all output.
import hashlib, random, sys
from tabulate import tabulate
r = random.Random(42)
words = ["alpha", "beta", "γάμμα", "delta", "日本語", "x", "", "long-ish cell text here"]
rows = [[i, r.random()*1e4, r.choice(words), r.choice([None, 3, -1.5, "7", "n/a"]),
         r.randint(-10**6, 10**6), f"{r.random():.3f}", r.choice([True, False]), r.choice(words).upper()]
        for i in range(int(sys.argv[1]) if len(sys.argv) > 1 else 3000)]
h = hashlib.sha256()
for fmt in (sys.argv[2].split(",") if len(sys.argv) > 2 else ["simple", "grid", "pipe", "github", "plain"]):
    h.update(tabulate(rows, headers=["id","val","name","mixed","big","s","flag","NAME"], tablefmt=fmt).encode())
print(h.hexdigest())
