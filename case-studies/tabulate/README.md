# Case study: python-tabulate

Moonshot's goal ③ (faster), run on a real project: [python-tabulate](https://github.com/astanin/python-tabulate). It is a widely used pure-Python library that turns rows into text tables. The run started from commit `268615a`.

**Result:** 1.4x faster end to end on a mixed 20,000-row workload, from a 5-line change, with output byte-for-byte identical. Two other attempts were measured, landed inside the noise band, and were rolled back.

Nowhere near 1000x. The skill is supposed to report exactly that.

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
- **Remaining cost:** decimal alignment (`_afterpoint`) re-parses every formatted cell, and row assembly adds more. Even if those halved, Amdahl's law caps the whole-app gain near the noise band on this machine, so the run stopped there instead of forcing it.
- **One workload, one machine:** other table shapes, Python versions and machines will give different numbers.

## Reproduce

```bash
git clone https://github.com/astanin/python-tabulate tabulate && cd tabulate
git checkout 268615a && git worktree add ../baseline HEAD
git apply /path/to/kept-change.patch
cd .. && python diff.py baseline tabulate 101 5000
python <moonshot>/scripts/bench.py --base "PYTHONPATH=baseline python work.py 20000" \
                                   --new  "PYTHONPATH=tabulate python work.py 20000"
```
