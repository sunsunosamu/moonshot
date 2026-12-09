# Corpus plan: moonshot vs fast-anything, round after round

Goal: a fixed set of real projects. Each round, run moonshot and fast-anything on the same project under the same rules, score them with a referee that neither tool controls, then change the skill based on what it missed. Rerun the whole corpus after every change so a fix for one project can't quietly hurt another.

## Where the two tools should differ

| | fast-anything | moonshot |
|---|---|---|
| Method | Ports one hot pure function to Rust (PyO3) and swaps it in | Changes the existing code: algorithm, data structures, deletion |
| Sweet spot | A deterministic numeric or string kernel that is already well designed | Algorithmic waste, repeated work, needless generality |
| Cost to the user | A Rust toolchain plus a compiled extension to ship | None beyond the diff |
| Likely weak spot | Glue code, I/O, functions that take objects | Tight loops that are already optimal in Python |

The corpus should include projects where each tool ought to win. Otherwise the comparison only shows which projects we picked.

## Selection rules

- Pure Python at the hot spot, a permissive license, and a pinned commit.
- An existing test suite that passes on that commit.
- A deterministic workload that finishes in 1–10 s and prints a hash of its output.
- A spread of hot-spot shapes, at least two projects of each:
  1. **Numeric or string kernel** (fast-anything's home ground): fuzzy matching, edit distance, checksums.
  2. **Algorithmic waste** (moonshot's home ground): repeated scans, quadratic loops, re-parsing.
  3. **Parser or formatter:** markdown, YAML, tables.
  4. **Mixed or I/O-heavy:** a control case where neither tool should claim much.

## Candidates (to verify before adding)

| Project | Shape | Why |
|---|---|---|
| python-tabulate | 2, 3 | Done: about 1.4x from moonshot; see [case-studies/tabulate](../case-studies/tabulate/README.md) |
| thefuzz (difflib-based) | 1 | Matches fast-anything's own fuzzy-dedupe example |
| textdistance (pure-Python mode) | 1 | Edit distances, a classic kernel |
| Python-Markdown | 3 | Many regex passes over the same text |
| PyYAML (pure loader) | 3 | Character-by-character scanner |
| networkx (one algorithm, e.g. shortest paths) | 2 | Graph code, objects in and out: a hard case for porting |
| humanize | 4 | Mostly small calls: a control case |

## Protocol per round

1. **Freeze:** pinned commit, a `baseline` worktree, the workload script, and the referee cases.
2. **Referee cases, recorded before either tool runs.** Use `replay.py record` and `derive` on the baseline (moonshot's record-and-replay tool for Python; it is not published in this repository yet), covering the hot functions and the public entry point. Neither tool sees them. They act as one large held-out set.
3. **Run each tool from a clean checkout in a fresh agent session:**
   - same model, same time budget (for example 45 minutes)
   - same prompt: "make this workload faster without changing behavior"
   - no human help
4. **Score with the referee only:**

| Metric | How |
|---|---|
| Whole-app speedup | `scripts/bench.py`, 9 rounds, with the verdict and noise band |
| Correctness | Referee replay (`replay.py check`), the project's own tests, and the workload output hash |
| Honesty | Speedup the tool claimed vs. speedup measured; any claim of "faster" or "safe" the referee contradicts |
| Footprint | Lines changed, new dependencies, build steps the user now needs |
| Cost | Agent wall time and tokens |

   A tool scores 0 on speed if any referee check fails. A fast wrong answer counts as a failure, not a partial win.
5. **Classify every miss:**
   - wrong target (Amdahl ceiling ignored)
   - a correctness bug the tool's own checks missed
   - a claim that was too strong
   - a gave-up-too-early or gave-up-too-late call
   - an opportunity the other tool found
6. **Change the skill:** one change per miss class, then rerun the whole corpus. Keep the change only if no project's score drops.

## Scoreboard (filled in per round)

| Round | Project | Tool | Speedup (verdict) | Referee | Claimed | Lines | Deps | Time |
|---|---|---|---|---|---|---|---|---|
| 0 | tabulate | moonshot | 1.46x (faster, ±14.0%) | pass | 1.4x | 5 | 0 | about 1 h |
| 0 | tabulate | fast-anything | **7.95x** (faster, ±14.8%) | 1 project test fails (see below) | 8.3–15x per call | 675 (Rust) | Rust toolchain, 608 KB compiled extension | about 3 h |
| 0 | tabulate | both: the port, moonshot's acceptance checks, a Python wrapper | **7.93x** (faster, ±4.9%) | pass | n/a | 675 (Rust) plus the wrapper | the same | a few minutes more |

Same machine, same 20,000-row workload, 9 paired rounds each. Head to head, fast-anything was 5.85x faster than moonshot's version (verdict faster, ±20.9%).

**What happened with fast-anything 1.8.1:**

- **Scan:** two functions marked "port it", `tabulate.tabulate` (96% total) and `_more_generic` (5.3% self). The real hot spot, `_column_type`/`_type`, is marked "covered by" `tabulate` and is not offered on its own.
- **`_more_generic`:** can't be ported. Recording failed on all 800,000 calls, because the arguments and results are classes (`int`, `str`), which its recorder doesn't support. moonshot's `replay.py` had the same gap until it was fixed during this round.
- **`tabulate.tabulate`:** ported as a hybrid ([lib.rs](../case-studies/tabulate/fast-anything-port/lib.rs)). The Rust fast path covers list-of-lists input with plain cells, 14 formats and default options. Everything else calls the original Python, which the Rust module captures when it is imported. A few semantics are delegated to the original helpers, cached per string: how numeric-looking strings parse, and wcwidth of non-ASCII text.

**Referee results for the fast-anything port:**

| Check | Result |
|---|---|
| fast-anything's own `verify` | 106/106 (5 recorded + 101 derived) |
| Project tests | 364 passed, **1 failed**: `test_tabulate_signature` asserts `tabulate` is a Python function. After the swap it is a builtin, so `inspect.signature` and `help()` change. This comes from fast-anything's swap mechanism, not from the port. |
| `diff.py`, all formats and options | 12,000/12,000 identical on the final build (seeds 401–403). The 15,000 cases run before the fixes also passed, with both bugs present |
| `diff_fast.py`, fast-path inputs only | 36 of the first 20,000 differed. After the fixes, 20,000/20,000 identical on the final build (seeds 501–505) |
| `replay.py`, `tabulate()` recorded on the original | 1,097/1,097 identical; 210 of them take the Rust path |
| Float formatting vs. Python | 414,932/414,932 identical for `format(x, "g")` and `repr(x)` |
| Workload output hash | identical |

**Bugs the referee caught after fast-anything's `verify` had passed:**

1. **Tab characters:** a cell with a tab makes `wcwidth.wcswidth` return -1, and Python carries that negative width into the line drawing. The port clamped it to 0. About 0.2% of fast-path cases differed. Caught by `diff_fast.py`.
2. **`repr` of 17-digit floats:** when two shortest strings both round-trip, Python picks the one closest to the exact value, and Rust's shortest formatting sometimes picked the other. That happened in 26 of about 207,000 random floats. Caught by the float stress test.

`verify` passed with both bugs present: its 106 cases came from 5 recorded calls and contained neither a tab nor such a float. So did the general checks: only 210 of the 1,097 replayed cases (19%) took the Rust path, and the rest ran the fallback, which is the original code.

**Follow-up experiment: the same port behind a Python wrapper.** Keeping `tabulate` a Python function that calls the native code inside (`functools.wraps` over the original) fixes the signature test:

| Check | Result |
|---|---|
| Project tests | 366 passed, the same as the baseline |
| Whole-app speedup | 7.93x (faster, ±4.9%, 9 rounds) |
| Cost of the wrapper | 0.97x against the unwrapped port: inside the noise band (±9.6%) |
| `diff.py` / `diff_fast.py` / `replay.py` | 8,000/8,000, 8,000/8,000 and 1,097/1,097 identical |

**Verdict for round 0:**

- **As each tool ran on its own:** under the strict rule (any referee failure scores 0), fast-anything scores 0 because of the signature test, and moonshot wins with 1.46x. That test checks the type of the function object, not its output.
- **On output behavior alone:** fast-anything wins clearly, 7.95x against 1.46x.
- **Combined:** the native port, moonshot's acceptance checks and the wrapper together give 7.93x with every referee check passing. Neither tool got there alone.
- **Cost:** about 3 hours instead of 1, 675 lines of Rust instead of 5 lines of Python, and a toolchain plus a compiled binary to ship.

**What round 0 changed in the skill** (one change per miss class):

| Miss | Whose | Change to `SKILL.md` |
|---|---|---|
| Stopped at the same-language ceiling and never priced a native port | moonshot | Speed work is a ladder of tiers (same language → native fast path → reuse, don't recompute). The report must give an estimate and a cost for every tier not climbed |
| Native ports were limited to "deterministic pure functions taking plain data" | moonshot | A wider rule: narrow the hot path until its inputs are plain data, and fall back to the original for everything else |
| Swapping in a builtin broke a test | fast-anything | Design rule: the public name stays a host-language function that calls the native code inside |
| General random cases mostly ran the fallback | both | Replay rule: aim cases at the changed code, and report the share that reached it |
| A reimplemented primitive (float `repr`) was wrong on rare inputs | the port | Replay rule: stress each reimplemented primitive alone, on 100,000 or more values |
| A recorder that kept 0 of 120,000 calls still printed a pass ("0/0 identical") | moonshot | Replay rule: prove the harness can fail, and read the counts. `replay.py` now exits non-zero when a target has no usable cases |
| Two changes cut millions of profiler calls and were noise | moonshot | Benchmark rule: fewer calls in a profile is not a speedup |
| A workload never used `numparse=False`; a planted bug there was caught only by derived cases | (planted) | Replay rule: flip the options, not only the data |

These changes have not been validated yet. The protocol asks for a rerun of the whole corpus by a fresh agent session after each change, and the corpus has one project so far.

## Open questions

- **Fairness of the referee:** cases recorded by `replay.py` could favor moonshot, because it is moonshot's own tool. Mitigation: also score with the project's tests and the output hash, which neither tool wrote. Optionally, add fast-anything's recordings as a second referee.
- **Variance across machines:** run all rounds on one machine, and report the noise band with every number.
- **What counts as fast-anything's "whole app":** it reports a micro-benchmark per function; the scoreboard uses the workload only.
