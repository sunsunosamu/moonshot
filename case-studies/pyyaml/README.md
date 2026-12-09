# Case study: PyYAML

![Report card: PyYAML 6.0.4, 1.26x faster](card.svg)

**Project:** [PyYAML](https://github.com/yaml/pyyaml) 6.0.4, commit `575f0e8`. About 1.4 billion downloads a month. `yaml.safe_load` and `yaml.safe_dump` run its pure-Python implementation by default.

**Request:** "Make this workload faster without changing behavior."

**Result:** about 1.2x to 1.45x on the whole workload from 77 added and 20 removed lines of Python, with behavior identical on 80,000 referee cases. The gain was confirmed (`faster`) in two of five referee runs; the other three came back `noise`. The larger finding cost no code: the C path that already ships inside the PyYAML wheel is 5.3x faster on this workload and prints the same output, but it is not a drop-in replacement.

## How this round was run

This is round 1 of the [corpus plan](../../docs/corpus-plan.md). The setup differs from the tabulate study:

- **A fresh agent did the work.** It got the skill, the frozen baseline, the frozen workload ([work.py](work.py)) and a 45-minute budget. It got no hints and nobody to ask, so tiers B and C, which need approval, were priced but not built.
- **A referee checked it afterwards** with cases the agent never saw: [referee/yaml_cases.py](referee/yaml_cases.py), run through [referee/refdiff.py](referee/refdiff.py).

The workload loads and dumps the kinds of files people keep in YAML: 650 Kubernetes-style manifests, 650 CI pipeline files with comments, anchors, merge keys and block scalars, and one large API description.

## What the agent did (33 minutes)

| Commit | Change | Lines |
|---|---|---|
| `eb83ca0` | `need_more_tokens` returns at once when no simple key is pending (86% of its calls); `check_token` and `check_event` use one `isinstance` | +5 −6 |
| `3bac992`, `de85e49` | Spaces, comments and the end of a plain scalar are found with one regular expression instead of one call per character. The original loops stay as the fallback | +62 −14 |
| `8977389` | `Reader.forward(n)` steps over a printable run at once | +10 −0 |

The combined patch is [kept-change.patch](kept-change.patch).

Its own verdict: **"the speedup is not proven"**. All seven of its benchmark runs against the baseline had a median between 1.13x and 1.29x, but the machine was busy (noise band 10% to 68%), and every whole-app verdict was `noise`. It reported that, kept the commits as "correct but unproven", and named a mistake of its own: its replay jobs had overlapped its first two benchmark runs.

Its evidence for unchanged behavior: 1,796 recorded cases (300 held out) and 10,000 fresh random cases identical, a planted bug caught, and 1,287 tests passing. Its full report is in [evidence/agent_report.md](evidence/agent_report.md).

## What the referee found

**Behavior:**

| Check | Result |
|---|---|
| Project tests | 1,287 passed, the same as the baseline |
| General cases, 10 fresh seeds | 40,000 of 40,000 identical |
| Cases aimed at the changed scanner paths, 10 fresh seeds | 40,000 of 40,000 identical |
| Workload output hash | identical |

Each case compares one of: dumped text under random formatting options, loaded values from three loaders, the token, event and node streams with every mark, or `emit` and `serialize` output. About half the inputs are malformed, and there the exception type and full message must match. Inputs arrive as str, bytes in three encodings, and text and byte streams.

**The referee can fail.** Three bugs planted in copies of the agent's code, one per changed path:

| Planted bug | Caught by general cases (of 4,000) | Caught by aimed cases (of 4,000) |
|---|---|---|
| A byte-order mark inside a comment advances the column | **0** | 27 |
| `?` no longer ends a plain scalar inside `[...]` | 3 | 34 |
| `forward(n)` treats every run as printable | 99 | 362 |

The first row is the reason the skill asks for aimed cases: 4,000 general cases passed a real bug.

**Speed, whole workload** (15 paired rounds each, 12 in run 5; files in [evidence/](evidence/)):

| Run | Median | Noise band | Verdict |
|---|---|---|---|
| 1 | 3.11 s → 2.46 s, 1.26x | ±6.2% | **faster** |
| 2 | 3.70 s → 3.00 s, 1.35x | ±22.3% | noise |
| 3 | 4.15 s → 3.29 s, 1.20x | ±18.4% | noise |
| 4 | 3.54 s → 2.90 s, 1.31x | ±14.4% | noise |
| 5 | 5.30 s → 3.33 s, 1.45x | ±17.7% | **faster** |

The card above quotes run 1 because it has the narrowest noise band, and it is the only run under the skill's 10% limit. The machine was shared with other work the whole time, and I could not quiet it. The median was at least 1.2x in all five runs, so the direction is consistent. The size is uncertain: somewhere between 1.2x and 1.45x.

Run 5 came from an experiment a day later: it timed CPU seconds next to wall-clock seconds in the same rounds, to see whether CPU time is a quieter measure on a busy machine. It is not by much (noise band ±12.5% against ±17.7%), so `bench.py` keeps measuring wall-clock time.

## The native tier already ships

The agent priced tier B (native code) at about 6x and noted that upstream already has a binding to LibYAML. That path was outside its brief, so it did not measure it. The referee did.

PyYAML wheels include `CSafeLoader` and `CSafeDumper`. `safe_load` and `safe_dump` do not use them. [referee/yaml_c_workload.py](referee/yaml_c_workload.py) runs the same frozen workload with those three entry points bound to the C classes:

| | Result |
|---|---|
| Whole workload | 4.80 s → 0.92 s, **5.31x**, verdict `faster` (noise band ±26.2%, 9 rounds) |
| Workload output hash | identical |
| Agent's estimate for a native tier | about 6x (3.6x to 8.5x) |

So on valid input with default options, a one-line change in the calling code is worth more than any edit to the library. It is not a drop-in replacement, though. On 6,000 referee inputs ([referee/yaml_c_diff.py](referee/yaml_c_diff.py)):

| | Identical | Same error type, different message | One fails, the other does not | Different result |
|---|---|---|---|---|
| Loading (4,000 inputs, about half malformed) | 1,760 | 2,103 | 80 | 57 |
| Dumping with random formatting options (2,000) | 1,231 | 0 | 0 | 769 |

If your code shows YAML error messages to users, dumps with non-default formatting, or loads unusual documents, replay your own inputs before switching.

## What fast-anything offers here

Nothing, in version 1.8.1. Its scan marks `safe_load` and `safe_dump` as "time is in callees" and every hot function as a method, which it does not port yet.

## What this changed in the skill

| Miss | Change |
|---|---|
| The agent's own replay jobs ran during two of its benchmarks | Benchmark rule: run nothing else of your own while a benchmark runs |
| Four runs disagreed on the verdict, and nothing said which one to quote | Benchmark rule: decide before the rerun which run will be quoted; when runs disagree, quote the one with the narrowest noise band and list them all. `bench.py` now prints a warning when the band is above 10% |
| Changes stayed on the branch although no benchmark of the third one said `faster` | Stop rule: keep a change only if some benchmark of it says `faster`; otherwise roll it back and save the patch |
| A native path existed and was estimated, not measured | ① step 4: see what already exists before writing anything. Measure a native path the project already ships, and replay it |
| The ceiling table said 1.59x at best, the noise band was 10% or more, and the whole budget still went to tier A | ① step 3: hold the ceiling against the noise band first, and tell the user when tier A cannot give a provable whole-workload result |
| The agent planted one bug. The referee planted one in each changed path, and general cases missed one of the three | Replay rule: plant a bug in each path you changed |
| Change 1 makes fewer calls to two scanner methods that a subclass could override. The agent replayed five overriding subclasses for the other methods (4,500 runs, call counts identical) but could only list these two as unverified | Replay rule: calls to overridable methods are behavior. A shortcut applies to the stock class only and falls back otherwise |

## Reproduce

```bash
git clone https://github.com/yaml/pyyaml && cd pyyaml && git checkout 575f0e8
git worktree add ../yaml-baseline HEAD
git apply ../moonshot/case-studies/pyyaml/kept-change.patch
python3 ../moonshot/scripts/bench.py --rounds 15 \
  --base 'PYTHONPATH=../yaml-baseline/lib python3 ../moonshot/case-studies/pyyaml/work.py' \
  --new  'PYTHONPATH=lib python3 ../moonshot/case-studies/pyyaml/work.py'
python3 ../moonshot/case-studies/pyyaml/referee/refdiff.py ../moonshot/case-studies/pyyaml/referee/yaml_cases.py ../yaml-baseline/lib lib 1 4000
AIM=1 python3 ../moonshot/case-studies/pyyaml/referee/refdiff.py ../moonshot/case-studies/pyyaml/referee/yaml_cases.py ../yaml-baseline/lib lib 1 4000
```

Python 3.12, macOS arm64, 10 cores. Not run: other Python versions, other machines, real multi-megabyte files.
