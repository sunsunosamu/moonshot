---
name: moonshot
description: Moonshot-scale improvements to an existing codebase - make it dramatically faster, delete a large share of the code, turn every fixed bug into a property test, and find implicit invariants and prove them or find counterexamples. Every result must be backed by replay or benchmark evidence; "looks faster" does not count. Use when the user says moonshot, "make it 1000x faster", "make this project much faster", "delete half the codebase", "slim down the codebase", "turn bugs into property tests", or "find invariants / formally prove".
---

# Moonshot

Four deliberately oversized goals: ① make it 1000x faster, ② delete half the code without breaking anything, ③ turn every fixed bug into a property test, ④ find the implicit invariants and prove them or give a counterexample.

The exaggeration is there to push you past small fixes and make you rethink the structure. But an unreachable goal tempts you to pad the numbers, so the core of this skill is not "how to go big" but "how to back every number with evidence". The evidence mechanisms below are adapted from fast-anything (port only the slowest functions, and prove the results are unchanged with recorded real calls).

## Iron rules

- **Numbers are a compass, not a KPI.** Report the real speedup and line count, even if it is only 3x or 12% fewer lines.
- **A result without evidence is not a result.** "Faster" must clear the noise band; "behavior unchanged" must replay identically. If the verdict is "inconclusive", write "inconclusive".
- **Never touch the evidence.** Do not delete or weaken tests, do not edit recorded cases or the baseline's answers, do not change the benchmark workload to make it faster. When something does not match, change the implementation, not the cases.
- **Safety net first, then the knife.** When several goals run together, the order is fixed: ③ → ④ → ① → ②.
- **One goal at a time.** Do the goal the user names. If none is named, assess all four first, recommend, and wait for the user to choose.
- **Ask first before:** changing public APIs, data formats, or persisted data; adding a dependency or tool; loosening the definition of "same" (such as a float tolerance); removing a feature.

## Evidence mechanisms (shared by all four goals)

### 1. Freeze the baseline

Before changing anything, pin the current version: note the commit, and keep an untouched copy with `git worktree add <temp dir> HEAD` (outside git, copy the directory; if the working tree has uncommitted changes, ask the user first). It has two uses: it is the **answer key** for replay and the **A** side of benchmarks. Never modify it afterwards. Clean it up at the end.

### 2. Differential replay: prove "behavior unchanged"

Before rewriting a function (optimizing, merging, replacing), collect cases first. Every expected answer comes **from running the baseline**, never from your own reasoning:

| Source | How |
|---|---|
| Recorded | Wrap the function in a recorder under a representative workload and capture the arguments and results of real calls, up to about 500 per function. If the workload contains sensitive data, record with sanitized or synthetic data |
| Edge | Empty input, 0, negatives, NaN, ±∞, -0.0, non-ASCII text, very long input. If the baseline does not return on one (timeout), drop it and note it |
| Derived | Scale up, scale down, or partially mutate the recorded arguments |
| Fresh random | Generated with a new seed **only after the new implementation is written**. An input that did not exist while the code was written cannot be special-cased |

Rules:

- **Hold out.** Move every 5th recorded case somewhere the implementer cannot see (outside the working directory), used only at acceptance. When a held-out case fails, report only "case N does not match" without values, or the answer leaks. If subagents are available, hand "write the implementation" to a subagent that only gets the visible cases, and do the acceptance yourself; if not, the "fresh random" source plays the same role.
- **Write down what "same" means first:** return value, exception type raised, in-place mutation of arguments, whether output order is part of the contract. Floats default to bit-identical (-0.0 ≠ 0.0, NaN vs NaN counts as the same).
- **Functions that cannot be replayed** (I/O, randomness, time, global state): first extract the pure logic into its own function and replay that; if it cannot be extracted, mark the report "equivalence unproven, tests pass only".
- **Evidence expires.** If a recorded function changed in the baseline, record again; if the implementation changed after passing replay, replay again.
- Keep the cases in a temp directory outside the repo by default. If the user wants them as regression tests, move them into the test directory then.

### 3. A/A benchmark: prove "actually faster"

Use the script in this skill's directory; do not time things by hand:

```bash
python3 <skill dir>/scripts/bench.py --base '<command that runs the app in the baseline copy>' --new '<command that runs the app in the working tree>'
```

Each round it runs three times: the baseline, the baseline again (A/A control), and the new version, in rotating order so drift is spread evenly. How much the baseline varies against itself is the noise band. Only when the new version's change lies entirely outside the noise band is the verdict `faster` or `slower`; otherwise it is `noise`. It also compares stdout: if the baseline prints the same thing every run and the new version differs, the verdict is `output_mismatch`. The script prints its report in Chinese; the verdict line uses these English words.

- Use the workload the user normally runs the app with (a representative workload), not the test suite. For services, first write a fixed request script that exits on its own.
- Before starting, run the baseline against itself once; the result should be `noise`. If the noise band is above 10%, fix the measurement setup first (bigger workload, more rounds, stop other processes), or none of the later numbers mean anything.
- `noise`: does not count as a result. `slower` or `output_mismatch`: roll back this step.
- A function that takes only a few microseconds per call cannot be measured reliably (it is on the order of reading the clock): put it in a loop that runs for 100ms or more before measuring.
- A profiler inflates the cost of small functions. Use it to find hot spots, and confirm results with a benchmark without the profiler.
- Report speedups together with the machine (the script prints OS, core count, and date): gains from parallelism vary with core count.

### 4. One reversible step at a time, and know when to stop

- With the user's agreement, work on a separate branch, one commit per change, so any step can be undone on its own.
- Each change goes through "replay → benchmark → keep or roll back" before the next one starts.
- At most 3 attempts per target. A version that is correct but slower is not kept; if no version is both correct and faster, restore the original.
- After two candidates in a row come back `noise`, stop and report instead of forcing it.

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
   - The sum of the optimizable p values is the overall ceiling under the current structure. To make the whole thing 1000x faster, the hot spots must account for 99.9% of the time. Going past that ceiling is only possible by "not doing the work" (caching, incremental computation, precomputation, a different architecture); confirm such changes with the user first.
4. **Start from the outermost loop you can change.** The further out the optimization boundary, the fewer boundary crossings: one batched call beats a million single calls, whether for caching, batched I/O, or a native port. Inner functions covered by an outer change do not need separate work.
5. **Pick techniques by payoff, largest first:** lower algorithmic complexity → eliminate work → batching → parallelism → native port → constant-factor tuning. A native port only suits hot spots that are "deterministic pure functions taking plain data, with nothing left to gain algorithmically", which is exactly what fast-anything is for: suggest installing it to the user and follow its own flow (scan → port → verify → enable); it has record-and-replay and hold-out built in.
6. For each change: differential replay → A/A benchmark → keep or roll back.
7. Output table: `change | function speedup | whole-app speedup | noise band | replay (passed/total, of which held out) | cost and risk`. Report both the function and the whole-app speedup: a function 11x faster while the app is only 3x faster is common.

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
- List bugs found but not fixed, and anything unverified, each separately.
