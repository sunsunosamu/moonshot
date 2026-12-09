# Case study: python-tabulate

![Report card: python-tabulate, 1.38x faster](card.svg)

Moonshot's goal ① (faster), run on a real project: [python-tabulate](https://github.com/astanin/python-tabulate). It is a widely used pure-Python library that turns rows into text tables. The run started from commit `268615a`.

**Result:** 1.4x faster end to end on a mixed 20,000-row workload, from a 5-line change, with output byte-for-byte identical. Two other attempts were measured, landed inside the noise band, and were rolled back.

Nowhere near 1000x. The skill is supposed to report exactly that.

**Follow-up (round 0):** the same project was then given to fast-anything. A native fast path in Rust reached 7.9x, and moonshot's checks found two bugs in it that the porting tool's own verify had passed. That round changed the skill. See [Round 0](#round-0-a-native-fast-path) below.

## Setup

- **Baseline:** an untouched `git worktree` at `268615a`, used as both the answer key and the control group.
- **Workload ([work.py](work.py)):** 20,000 rows × 8 mixed columns (ints, floats, short and non-ASCII strings, None, bools, numeric strings), rendered as `simple`, `grid`, `pipe`, `github` and `plain`. It prints one SHA-256 of all the output.
- **Differential replay ([diff.py](diff.py)):** random tables through the baseline and the candidate side by side, comparing exact output or exception type. Tables are built from edge cells (NaN, ±inf, `-0.0`, `"1e23456"`, `"1,000"`, ANSI color codes, `|`, LaTeX specials, CJK text, emoji, combining marks, newlines, bytes, dates) mixed with homogeneous numeric, bool and numeric-string columns. Each case also gets a random format from all of `tabulate_formats` and random options (`headers`, `floatfmt`, `numalign`, `disable_numparse`, `missingval`, `showindex`, `maxcolwidths`).
- **Benchmark:** `scripts/bench.py`. Each round runs the baseline, the baseline again, and the candidate. A change counts only if it clears the baseline-vs-itself noise band.
- **Machine:** Apple Silicon (arm64, 10 cores), Python 3.12, a laptop with other work running.

## Where the time went

`cProfile` on the baseline put about 40% of the run in column type inference: `_column_type` calls `_type` on every cell. Each call tries `int(...)`, `float(...)` and a regex on strings.

The inference reduces each column to its most generic type, in the order None < bool < int < float < bytes < str. Once a column reaches `str`, no later cell can change the answer, yet the code kept checking every one of them.

## Changes

| # | Change | Whole app | Noise band | Replay | Kept |
|---|---|---|---|---|---|
| 1 | `_column_type`: stop scanning once the column type is `str` | **1.43x** | ±4.3% | 3,000/3,000 identical | yes |
| 2 | Escape `github`/`latex` cells with `str.translate` instead of a per-character function | 1.04x vs. step 1 (1.08x on github+latex only) | ±4.1% (±9.3%) | 3,000/3,000 identical | no, noise |
| 3 | Fast path in `_type` for exact `int`, `float` and `bool` | 1.01x vs. step 1, 15 rounds | ±6.0% | 3,000/3,000 identical | no, noise |

The kept change is [kept-change.patch](kept-change.patch). It is 5 lines in one function, and it also removes the now-unused `reduce` import.

Changes 2 and 3 cut call counts sharply under `cProfile`: change 2 removed about 4 million `escape_char` calls. Neither showed up in wall-clock time beyond noise. Profiler call counts are not speedups.

## Final verification of the kept change

- **Existing tests:** 366 passed, 17 skipped, the same as the baseline.
- **Replay:** 5,000/5,000 identical on a fresh seed (101) that was generated after the change was written. With the earlier seeds 1, 7, 11 and 23, the total is 16,000 identical cases.
- **Benchmark:** the machine got busier during the final runs, so all five runs are listed:

| Run | Rounds | Paired median | Noise band | Verdict |
|---|---|---|---|---|
| 1 | 5 | 1.43x | ±4.3% | faster |
| 2 | 5 | 1.50x* | ±3.0% | faster |
| 3 | 15 | 1.39x | ±24.5% | noise |
| 4 | 9 | 1.44x | ±16.3% | noise |
| 5 | 9 | 1.45x | ±13.3% | faster |

\*Run 2 included change 2, which was later shown to be noise.

The median gain is steady at 1.39–1.45x, and the three runs taken while the machine was quiet all cleared the band. The honest summary is **about 1.4x on this workload**.

## Limits of this result

- **Depends on string columns:** the gain comes from columns that contain text. A table that is entirely numbers still scans every cell and gets essentially nothing.
- **Remaining cost:** decimal alignment (`_afterpoint`) re-parses every formatted cell, and row assembly adds more. Even if those halved, Amdahl's law caps the whole-app gain near the noise band on this machine, so the run stopped there instead of forcing it. That was the ceiling of same-language changes only. The run should also have priced a native port, and did not; round 0 below shows what that left on the table.
- **One workload, one machine:** other table shapes, Python versions and machines will give different numbers.

## Round 0: a native fast path

After the run above, the same commit and workload went to [fast-anything](https://github.com/EL4CTEO/fast-anything) 1.8.1, which ports hot functions to Rust. Scoring used the same referee for both tools. The full scoreboard and protocol are in [docs/corpus-plan.md](../../docs/corpus-plan.md).

| Version | Whole app | Noise band | Project tests | What it costs |
|---|---|---|---|---|
| moonshot, same-language change | 1.46x | ±14.0% | 366 passed | 5 lines of Python |
| fast-anything port, as enabled by the tool | 7.95x | ±14.8% | 365 passed, **1 failed** | 675 lines of Rust, a Rust toolchain, a 608 KB binary |
| The same port behind a Python wrapper | 7.93x | ±4.9% | 366 passed | The above, plus a short Python wrapper |

All three print the same output hash as the baseline. Each row is 9 paired rounds on the same machine.

![Report card: python-tabulate with the native fast path, 7.38x faster](card-native.svg)

**Reruns for the report cards** (9 rounds each, on a busier machine; outputs in [evidence/](evidence/)):

| Version | Run | Noise band | Verdict |
|---|---|---|---|
| Same-language change | 2.97 s → 2.07 s, 1.38x | ±14.6% | faster |
| Port behind a wrapper | 2.37 s → 0.29 s, 8.98x | ±26.6% | faster |
| Port behind a wrapper, again | 3.13 s → 0.41 s, 7.38x | ±16.4% | faster |

The cards are generated from these files by [`scripts/card.py`](../../scripts/card.py). The native card quotes the run with the narrower noise band. Both reruns also passed 17,097 replayed cases and the 366 project tests.

**How the port is built** ([lib.rs](fast-anything-port/lib.rs)):

- **Narrow fast path:** a list of equal-length rows whose cells are exact None, bool, int, float or str; headers as a list of strings; 14 of the table formats; every other option at its default.
- **Complete fallback:** anything else calls the original Python `tabulate`, which the Rust module captures when it is imported.
- **Borrowed semantics:** how a numeric-looking string parses, and the display width of non-ASCII text, are asked of the original helpers and cached per distinct string.
- **Algorithm first:** the port keeps the early exit from the 5-line change. Waste ported to Rust is still waste.

**The failing test** was `test_tabulate_signature`, which asserts that `tabulate` is a Python function with a given signature. The tool's swap replaces it with a builtin. Wrapping the native function restores it:

```python
_python_tabulate = tabulate

@functools.wraps(_python_tabulate)
def tabulate(*args, **kwargs):
    return _native_tabulate(*args, **kwargs)
```

The wrapper's cost was inside the noise band (0.97x against the unwrapped port, ±9.6%).

**Two bugs passed the tool's own verify** (106/106) and were caught afterwards:

| Bug | Share of inputs | Caught by | Missed by |
|---|---|---|---|
| A cell containing a tab gives `wcwidth.wcswidth` = -1. Python carries the negative width into the line drawing; the port clamped it to 0 | About 0.2% of fast-path inputs | [diff_fast.py](diff_fast.py): random tables restricted to what the fast path accepts | The tool's verify, 15,000 general random tables, and 1,097 replayed cases recorded on the original |
| `repr` of some 17-digit floats: when two shortest strings both round-trip, Python picks the one closest to the exact value, and Rust's shortest formatting sometimes picked the other | 26 of about 207,000 random floats | A direct stress test of the float formatter against Python | Everything else |

Only 210 of the 1,097 general referee cases (19%) took the Rust path at all. The rest exercised the fallback, which is the original code, so they could not fail.

After both fixes, on fresh seeds: 20,000 general and 28,000 fast-path random tables identical (8,000 of each through the wrapper), 1,097 replayed cases identical, and 414,932 floats formatted identically.

**Amdahl check:** by the tool's own measurement the port made each `tabulate()` call 13x to 15x faster, and `tabulate()` is about 96% of the run. That predicts roughly 9x for the whole app. The measured figure was 7.95x.

**What this changed in the skill:**

1. Speed work is now a ladder of tiers: same-language changes, then a native fast path, then reusing results instead of recomputing them. The agent must price the next tier before it stops.
2. A native port follows fixed design rules: narrow fast path, complete fallback, borrowed semantics, a host-language wrapper, one switch to turn it off.
3. Replay must be aimed at the changed code, each reimplemented primitive must be stressed alone, and the harness must be shown to fail on a planted bug.

## Reproduce

```bash
git clone https://github.com/astanin/python-tabulate tabulate && cd tabulate
git checkout 268615a && git worktree add ../baseline HEAD
git apply /path/to/kept-change.patch
cd .. && python diff.py baseline tabulate 101 5000
python <moonshot>/scripts/bench.py --base "PYTHONPATH=baseline python work.py 20000" \
                                   --new  "PYTHONPATH=tabulate python work.py 20000"
```
