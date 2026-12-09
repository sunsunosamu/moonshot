"""How far does PyYAML's own LibYAML path agree with its pure-Python path? Same inputs as the referee cases.

yaml_c_diff.py <seed> <n>   needs a PyYAML built with LibYAML. Prints counts per outcome.
"""
import collections, os, runpy, sys

seed, n = sys.argv[1], int(sys.argv[2])
sys.argv = ["yaml_cases.py", seed, "0"]
g = runpy.run_path(os.path.join(os.path.dirname(os.path.abspath(__file__)), "yaml_cases.py"))
import yaml

assert yaml.__with_libyaml__
count = collections.Counter()
for i in range(n):
    if i % 3 == 0:
        obj, o = g["data"](), g["opts"]()
        a = g["attempt"](lambda: yaml.dump(obj, Dumper=yaml.SafeDumper, **o))
        b = g["attempt"](lambda: yaml.dump(obj, Dumper=yaml.CSafeDumper, **o))
        kind = "dump"
    else:
        t = g["some_text"]()
        a = g["attempt"](lambda: yaml.load_all(t, Loader=yaml.SafeLoader))
        b = g["attempt"](lambda: yaml.load_all(t, Loader=yaml.CSafeLoader))
        kind = "load"
    err = lambda x: bool(x) and isinstance(x[-1], tuple) and len(x[-1]) == 2 and isinstance(x[-1][0], str) and x[-1][0].endswith("Error")
    if repr(a) == repr(b):
        count[kind, "identical"] += 1
    elif err(a) and err(b) and a[-1][0] == b[-1][0] and repr(a[:-1]) == repr(b[:-1]):
        count[kind, "same error type, different message"] += 1
    elif err(a) != err(b):
        count[kind, "one fails, the other does not"] += 1
    else:
        count[kind, "different result"] += 1
for k in sorted(count):
    print(f"{k[0]:5} {k[1]:36} {count[k]:5}")
