---
name: moonshot
description: Moonshot-scale improvements to an existing codebase - make it dramatically faster, delete a large share of the code, turn fixed bugs into property tests, find and prove implicit invariants. Every result needs replay or benchmark evidence. Use when the user says moonshot, "make it 1000x faster", "make this project much faster", "delete half the codebase", "slim down the codebase", "turn bugs into property tests", or "find invariants / formally prove".
---

# Moonshot

Four deliberately oversized goals: ① make it 1000x faster, ② delete half the code without breaking anything, ③ turn every fixed bug into a property test, ④ find the implicit invariants and prove them or give a counterexample.

The exaggeration is there to push you past small fixes and make you rethink the structure. But an unreachable goal tempts you to pad the numbers, so the core of this skill is not "how to go big" but "how to back every number with evidence". The evidence mechanisms below are adapted from fast-anything (port only the slowest functions, and prove the results are unchanged with recorded real calls).

`<skill dir>` below means the folder this file is in. The scripts there need only Python 3.9 or later.

## Iron rules

- **Numbers are a compass, not a KPI.** Report the real speedup and line count, even if it is only 3x or 12% fewer lines.
- **A result without evidence is not a result.** "Faster" must clear the noise band; "behavior unchanged" must replay identically. If the verdict is "inconclusive", write "inconclusive".
- **Never touch the evidence.** Do not delete or weaken tests, do not edit recorded cases or the baseline's answers, do not change the benchmark workload to make it faster. When something does not match, change the implementation, not the cases.
- **Safety net first, then the knife.** When several goals run together, the order is fixed: ③ → ④ → ① → ②.
- **One goal at a time.** Do the goal the user names. If none is named, assess all four first, recommend, and wait for the user to choose.
- **Ask first before:** changing public APIs, data formats, or persisted data; adding a dependency, tool, or build step (a native port adds all three); loosening the definition of "same" (such as a float tolerance); removing a feature.

## Evidence mechanisms (shared by all four goals)

### 1. Freeze the baseline

Before changing anything, pin the current version: note the commit, and keep an untouched copy with `git worktree add <temp dir> HEAD` (outside git, copy the directory; if the working tree has uncommitted changes, ask the user first). It has two uses: it is the **answer key** for replay and the **A** side of benchmarks. Never modify it afterwards. Clean it up at the end.

Freeze the version the user actually runs. If that is a release of a project someone else maintains, the default branch may already be months ahead of it: ① step 4 checks that before any code changes.

### 2. Differential replay: prove "behavior unchanged"

Before rewriting a function (optimizing, merging, replacing), collect cases first. Every expected answer comes **from running the baseline**, never from your own reasoning:

| Source | How |
|---|---|
| Recorded | Wrap the function in a recorder under a representative workload and capture the arguments and results of real calls, up to about 500 per function. If the workload contains sensitive data, record with sanitized or synthetic data |
| Edge | Empty input, 0, negatives, NaN, ±∞, -0.0, non-ASCII text, very long input. If the baseline does not return on one (timeout), drop it and note it |
| Derived | Scale up, scale down, or partially mutate the recorded arguments |
| Fresh random | Generated with a new seed **only after the new implementation is written**. An input that did not exist while the code was written cannot be special-cased |

For Python, use `<skill dir>/scripts/replay.py` when it is present: `record` on the baseline, `derive` on the baseline, then `check` on the new code (see its `--help`). Otherwise write a small recorder by hand that follows the same rules.

Rules:

- **Hold out.** Move every 5th recorded case somewhere the implementer cannot see (outside the working directory), used only at acceptance. When a held-out case fails, report only "case N does not match" without values, or the answer leaks. If subagents are available, hand "write the implementation" to a subagent that only gets the visible cases, and do the acceptance yourself; if not, the "fresh random" source plays the same role.
- **Write down what "same" means first:** return value, exception type raised, in-place mutation of arguments, whether output order is part of the contract. Floats default to bit-identical (-0.0 ≠ 0.0, NaN vs NaN counts as the same). For a class that can be subclassed, the calls it makes to overridable methods are behavior too: a shortcut that skips them, or that reads an internal attribute where the old code used the public accessor, changes results for a subclass. Take the shortcut only for the stock class (an exact type check) and fall back for everything else.
- **Prove the harness can fail.** Before trusting a pass, plant a deliberate bug in a copy of the new code, one for each path you changed, and confirm the replay reports every one. Read the counts too: "0 calls seen", "0 cases", or most calls skipped means nothing was verified, whatever the exit code says.
- **Replay the baseline against its own cases first.** Pin what can be pinned on both sides (hash seed, random seed, clock, locale) and say what you pinned. A case whose answer still changes between two runs of the same code is nondeterministic: set it aside, say how many there were, and list the cause under bugs found.
- **Flip the options, not only the data.** Derive cases by changing each optional argument and mode the function accepts. A workload rarely exercises them, and a rewrite often gets exactly those wrong.
- **Aim cases at the code you changed.** When the change is a fast path or a special case with a fallback, most general inputs take the fallback and prove nothing about the new code. Generate inputs that satisfy the fast path's conditions, and report what share of all cases reached it. In one case study, 4,000 general cases let a planted bug through that aimed cases caught.
- **Stress each reimplemented primitive alone.** If the new code reimplements something the old code got from the language or a library (number formatting or parsing, string width, whitespace and case rules, integer range, sort order), compare the two directly on 100,000 or more random values plus the ties and boundaries.
- **Functions that cannot be replayed** (I/O, randomness, time, global state): first extract the pure logic into its own function and replay that; if it cannot be extracted, mark the report "equivalence unproven, tests pass only".
- **Evidence expires.** If a recorded function changed in the baseline, record again; if the implementation changed after passing replay, replay again.
- Keep the cases in a temp directory outside the repo by default. If the user wants them as regression tests, move them into the test directory then.

### 3. A/A benchmark: prove "actually faster"

Use the script in this skill's directory; do not time things by hand:

```bash
python3 <skill dir>/scripts/bench.py --base '<command that runs the app in the baseline copy>' --new '<command that runs the app in the working tree>'
```

Each round it runs three times: the baseline, the baseline again (A/A control), and the new version, in rotating order so drift is spread evenly. How much the baseline varies against itself is the noise band. Only when the new version's change lies entirely outside the noise band is the verdict `faster` or `slower`; otherwise it is `noise`. It also compares stdout: if the baseline prints the same thing every run and the new version differs, the verdict is `output_mismatch`.

- Use the workload the user normally runs the app with (a representative workload), not the test suite. For services, first write a fixed request script that exits on its own.
- Before starting, run the baseline against itself once; the result should be `noise`. If the noise band is above 10%, fix the measurement setup first (bigger workload, stop other processes), or none of the later numbers mean anything. If it cannot be fixed (a shared or busy machine), say so in the report and expect only large changes to be provable: more rounds make the noise band steadier, not narrower.
- **Function driver.** A function that takes microseconds per call cannot be timed directly (it is on the order of reading the clock). Write a driver: a script that calls that one function in a loop for 100ms or more per run, on inputs taken from the workload. Write it before you change the function, and check it against the baseline like any workload. A driver proves a function-level result, never a whole-workload one.
- A profiler inflates the cost of small functions, and fewer calls in a profile is not a speedup. Use it to find hot spots, and confirm results with a benchmark without the profiler.
- Run nothing else of your own while a benchmark runs: no replay, no tests, no second benchmark.
- Report every run, not the best one. Decide which run you will quote before you rerun. When runs disagree, quote the one with the narrowest noise band and list the others. A direction that repeats across runs is a reason to rerun on a quiet machine, not a proof.
- Report speedups together with the machine (the script prints OS, core count, and date): gains from parallelism vary with core count.

### 4. One reversible step at a time, and know when to stop

- With the user's agreement, work on a separate branch, one commit per change, so any step can be undone on its own.
- Each change goes through "replay → benchmark → keep or roll back" before the next one starts:

  | Benchmark verdict | What to do |
  |---|---|
  | `faster` | Keep the change |
  | `slower` or `output_mismatch` | Roll it back |
  | `noise` | Not a result. Keep the change only if its function driver says `faster`, and report it as a function-level result with the whole-workload verdict beside it. Otherwise roll it back and save the patch: unproven speed is not worth the diff |

- At most 3 attempts per target. A version that is correct but slower is not kept; if no version is both correct and faster, restore the original.
- After two candidates in a row come back `noise`, stop and report instead of forcing it. For ①, that report includes the estimate for the next tier.

## ③ Every fixed bug → a property test

1. Find the bugs: `git log -i -E --grep='fix|bug|regress|crash|hotfix'`, linked issues, existing regression tests.
2. For each bug, ask: "What **general** rule did it break?" Generalize the specific case into a property: round trip (decode(encode(x)) == x), idempotence, monotonicity, conservation, agreement with a simple reference implementation, no crash on any input.
3. Use the project's existing property-testing library; if there is none, use the language's mainstream one (Hypothesis / fast-check / proptest / QuickCheck / SwiftCheck, etc.). Generators must cover the inputs in the "Edge" row above; pin the input that originally triggered the bug as an explicit case.
4. **Prove the test has teeth:** temporarily revert that fix (or reintroduce the bug by hand), confirm the property test fails, then restore. If it does not catch it, the property is wrong.
5. Output table: `commit | bug in one sentence | property | caught with the fix reverted?`

## ④ Implicit invariants: prove them or find counterexamples

1. Where to dig: assertions, "must / always / never" in comments, validation functions, constraints the types do not express (non-empty, sorted, unique, value ranges, legal state-machine transitions, lock ordering, conservation of amounts).
2. Write each as one decidable statement with its code location.
3. Handle them from cheapest to most expensive, and stop at the first level that settles it:
   - Expressible in types → change the type (the cheapest proof).
   - Write the invariant as an assertion and run it under a representative workload or replay it on recorded real calls → the cheapest source of counterexamples.
   - Property tests → empirical evidence, labeled "**unproven**".
   - Small, critical pure logic → formalize it (Dafny / Lean / TLA+ / Alloy / Kani / CBMC, whichever the project can adopt most easily).
4. A counterexample is a bug: give a minimal reproduction and report it first; do not fix it in passing.
5. Output table: `invariant | location | status (proven / guaranteed by types / supported by tests / counterexample) | evidence`.

## ① 1000x faster

1. **Define the workload and the metric.** Ask the user or find the critical path (startup, a given endpoint, a batch job) and write it as one repeatable command. No benchmark, no changes.
2. **Profile, and rank functions by self time** (excluding callees). If fast-anything is installed you can use `fast-anything scan -- <run command>` directly; it needs only the app's own runtime.
3. **Compute the ceiling first, then decide whether it is worth doing.** If a piece of code's own share of total time is p, optimizing it to zero makes the whole thing at most 1/(1−p) faster. Make a table and show it to the user first:

   `function | total share | self share p | ceiling 1/(1−p) | where the time goes (own computation / callees or I/O) | replayable?`

   - Skip anything under 2% of the run; the difference would not be visible.
   - High total share but low self share: the time is spent in a database, the network, or a third-party library. Changing the function body will not help; only making fewer calls will (batching, caching, concurrency, removing N+1).
   - The sum of the optimizable p values is the ceiling **of the tier you are in** (step 5), not of the program. To make the whole thing 1000x faster, the hot spots must account for 99.9% of the time.
   - **Hold the ceiling against the noise band before changing anything.** A ceiling of 1.10x is a 9% change, and a ±15% noise band cannot confirm it. When the largest gain the table allows is inside the noise band, tier A cannot give a provable whole-workload result on this machine: tell the user now, not after the work. What is still worth doing: a function-level result for a function users call directly, step 4, and the estimates for tiers B and C. A flat profile is a finding, not a failure, and it is the normal state of a mature library.
4. **See what already exists before you write anything.**
   - **Upstream.** If the hot code belongs to a project someone else maintains, compare the hot files with its default branch and search its merged and open pull requests. A fix that is already merged is the cheapest speedup there is: measure it, report it as "upgrade or backport", and do not present it as yours.
   - **A native path.** An optional C extension, an accelerated class, or a compiled backend that the workload does not use (details under tier B).
5. **Climb the tiers in order, and price the next one before you stop.**

   | Tier | What changes | What it costs the user |
   |---|---|---|
   | A. Same language | Lower algorithmic complexity → eliminate repeated work → batching → parallelism | A small diff |
   | B. Native fast path | The hot path reimplemented in a compiled language (Rust by default), with the original kept as the fallback | A toolchain, a build step, a binary to ship, and a second implementation to maintain. Ask first |
   | C. Reuse, don't recompute | Caching across runs, incremental computation, precomputation, a different architecture. Every feature and every result stays; the work is reused instead of repeated | Results can go stale, extra memory or disk, a structural change. Ask first |

   - Tier A always comes first. It is the cheapest, and waste that gets ported to native code is still waste.
   - Constant-factor tuning in an interpreted language comes last. It rarely clears the noise band.
   - Tier C never removes a feature or changes a result; removing features is a separate decision under ②. Its own risk is a stale answer, so replay must include "change the input, then ask again": a stale answer is a mismatch.
   - When tier A runs out, do not report "this is the ceiling". Report the tier A result **and** an estimate for tiers B and C, so the user can choose. For tier B: if p is the share of the run inside the code that would move, and that code gets k times faster, the whole run gets 1/((1−p) + p/k) times faster. Interpreter-bound code on plain data often gains k = 5 to 50. Give the figure for a low and a high k as well as the one you assumed, and label them all estimates.
6. **Start from the outermost loop you can change.** The further out the optimization boundary, the fewer boundary crossings: one batched call beats a million single calls, whether for caching, batched I/O, or a native port. Inner functions covered by an outer change do not need separate work.
7. For each change: differential replay → A/A benchmark → keep or roll back.
8. Output table: `tier | change | function speedup | whole-app speedup | noise band | replay (passed/total, of which held out) | cost and risk`. Report both the function and the whole-app speedup: a function 11x faster while the app is only 3x faster is common. State each speedup at the level where it was proven: "`f` is 2.5x faster; the whole workload is unchanged within noise" is a complete result.

### Tier B: a native fast path

**It fits when** all three hold:

- The time is in the program's own interpreted code, not in I/O, a database, or a library that is already native.
- The hot inputs are plain data, or can be narrowed to plain data (see "Narrow fast path" below).
- The project can ship a compiled artifact. Ask: which platforms, is there CI to build them, and must some users stay on a pure-source install?

**Look for one that already exists.** Step 4 checks whether the project already ships a native path that the workload does not use. Switching to it is the cheapest tier B. Measure it instead of estimating, and replay it, because such paths often differ on error messages and edge cases.

**Mechanics.** If fast-anything is installed, use its flow (scan → port → verify → enable): it profiles, records real calls, scaffolds and builds the crate, and swaps it in reversibly. Otherwise use the ecosystem's standard binding (PyO3, napi-rs, and so on). Either way, the design and the acceptance below are your job.

**Design:**

- **Narrow fast path, complete fallback.** Write down the exact conditions the native code accepts: types, value ranges, options at their defaults, supported modes. Everything else calls the original, untouched. Never port the whole surface.
- **Borrow the hard semantics.** Where exact behavior is intricate (parsing numbers out of strings, Unicode display width, locale rules), call the original helper from the native code and cache the answer per distinct value. Reimplement only what you can stress-test exhaustively.
- **Keep the function's identity.** The public name stays a function in the host language, with the original signature and docstring, and calls the native code inside. Swapping in a builtin changes `help()`, introspection, and every test that checks them.
- **Respect runtime state.** If the original reads module-level settings or tables that callers can change at runtime, read them on every call, or fall back when they differ from what the port assumed.
- **Reversible and visible.** One switch (an environment variable) runs the original. If the binary fails to load, fall back to the original and make that visible: a silent fallback benchmarks as `noise`.

**Acceptance.** The porting tool's own verify is necessary, not sufficient:

1. The project's full test suite passes with the native path on.
2. General differential replay passes, as for any change.
3. Replay aimed at the fast path passes, and each reimplemented primitive passes its own stress test (rules under "Differential replay").
4. Under the real workload, count the calls that took the fast path and the calls that fell back. Then run the A/A benchmark against the baseline.
5. The report gives: lines of native code, toolchain and artifact size, fast-path share, what falls back, and how to switch it off.

## ② Delete half the code without breaking anything

Three kinds of deletion, with different evidence requirements:

| Kind | Examples | Evidence required |
|---|---|---|
| Dead code | Unreferenced files, exports, branches, fully rolled-out flags | Static tools (knip / ts-prune / vulture / deadcode / periphery, etc.) + full-text search for strings, reflection, dynamic imports, and references in config and templates. Zero calls under a representative workload is only supporting evidence. Ask the user before removing public exports |
| Behavior-preserving rewrites | Merging duplicate implementations, replacing hand-rolled code with the standard library or an installed dependency, removing interfaces with a single implementation and pass-through wrappers | Differential replay, with the old implementation as the answer key. Two "almost identical" pieces of code often turn out, under replay, not to be identical: the difference is either a bug (report it) or a requirement (keep it) |
| Removing features | Features or config options nobody uses | This is a product decision. Only list them and ask the user; do not remove them yourself |

After each batch of deletions: the full pre-change test suite (including tests added in ③④) passes, and the A/A benchmark says `noise` or `faster` with identical output. For areas with low coverage that cannot be replayed, add tests before deleting. When merging, keep each side's error handling and validation.

Count logical lines with `cloc` or `tokei`, before and after. Count test code separately and do not include it in the result; the number of assertions must not go down. These do not count as deletion: moving code into a new dependency, squashing it into an unreadable one-liner, removing comments and blank lines. Generated code and vendored third-party code are not counted and not touched.

## Final report

- For each goal: achieved vs. target, with an honest account of the gap and why (compare speedups against the ceiling computed in step 3).
- Label each result with its evidence level: proven / replay identical (N cases, M of them held out) / tests pass only / inconclusive.
- Attach the noise band and machine info to benchmark results.
- How to undo each change on its own.
- Before proposing a change upstream: repeat the check in ① step 4, read the project's contribution rules, including any on AI-written changes, and tell the user what they require. Opening the pull request is the user's decision.
- For ①: the tier you stopped at, and the estimate and cost of each tier you did not climb.
- For ①, end with the report card. Save the final benchmark, the replay check and the test run to files (`... | tee bench.txt`), then run:

  ```bash
  python3 <skill dir>/scripts/card.py --project '<name and version>' --bench bench.txt --replay replay.txt --tests tests.txt --change '<the change in one line>'
  ```

  Add `--what '<what was timed>'` when the benchmark timed one function and not the whole workload. Make the card from the run you decided to quote. It reads every number from those files and writes `card.svg` plus a text version. The big number appears only when the verdict is `faster`, every replayed case is identical, and no test failed; otherwise the card says what is missing. Show the user the text version and the path. Never type a number into a card or draw one yourself.
- List bugs found but not fixed, and anything unverified, each separately.
