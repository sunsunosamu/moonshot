# Moonshot ① (make it much faster) — PyYAML 6.0.4, pure-Python path

Baseline: `yaml-baseline/` at 575f0e8 (frozen, untouched). Work: `yaml-work/`, branch `moonshot`, 4 commits.
Workload: `workloads/yaml_work.py` (frozen, default n=650), run as `PYTHONPATH=<tree>/lib venv/bin/python workloads/yaml_work.py`.
Machine: Darwin arm64, 10 cores, 2026-12-08, shared with another job (load average 8–16 during this run).
Tier climbed: **A only**. Tiers B and C were not approved (nobody to ask), so they are estimated below, not attempted.

## Result in one paragraph

Three tier-A changes are on the branch and their behavior is proven unchanged (replay identical: 1796 cases, 300 held out, plus 10,000 fresh-random cases), but **the speedup is not proven: the verdict is `noise` (inconclusive)**. Final whole-app benchmark of all changes together against the baseline: 4.881 s → 4.065 s, 1.20x paired median over 15 rounds, noise band ±11.3%, change -23.6% to -8.4% (`evidence/bench_03_final_whole_app_8977389.txt`); rerun: 3.649 s → 3.781 s, 1.20x, band ±17.5%, change -26.0% to -8.8%, verdict `noise` (`evidence/bench_05_final_whole_app_rerun_8977389.txt`). The new version's change reaches into the noise band in every run, so by the skill's rule this does not count as a result. In all seven runs that compared new code with the baseline the paired median was between 1.13x and 1.29x, none said `slower`, and the output hash was identical every time; the machine was shared and busy (the baseline varied against itself by 10% to 68%). The only verdict other than `noise` is at function level: the scanner+reader micro-workload with changes 1+2 was `faster`, 1.25x with a ±10.0% band. The honest summary is: probably about 1.2x, unproven. The tier-A ceiling for the functions targeted was 1.59x.

## 1. Ceiling table (computed before any change)

Unprofiled phase split of the baseline workload (`evidence/probe_split_baseline.txt`): loading (`safe_load` + `safe_load_all`) 78%, `safe_dump` 19%, the rest 3%.
Self-time shares below are from cProfile on the baseline at n=200 (`evidence/profile_baseline.txt`, 7.02 s profiled). A profiler inflates small functions, so these are for ranking only.

| function (group) | total share | self share p | ceiling 1/(1−p) | where the time goes | replayable? | attempted |
|---|---|---|---|---|---|---|
| Scanner token queue: `check_token`, `get_token`, `need_more_tokens`, `stale_possible_simple_keys`, `next_possible_simple_key` | 46% | 18.2% | 1.22x | own computation: the simple-key bookkeeping is redone about 9 times per token (971k `need_more_tokens` calls for 106k tokens fetched) | yes | change 1 |
| Reader primitives: `peek`, `forward`, `prefix`, `get_mark` | 9.8% | 9.8% | 1.11x | own computation, one call (or one loop turn) per character | yes, and stressed alone | changes 2, 3 |
| Scanner character loops: `scan_plain`, `scan_plain_spaces`, `scan_to_next_token`, `scan_line_break` | 32% (`fetch_more_tokens`) | 9.1% | 1.10x | own computation plus the Reader calls above | yes | change 2 |
| `fetch_more_tokens` dispatch chain | 32% | 3.0% | 1.03x | own computation (about 22 comparisons before a plain scalar) | yes | no: constant factor |
| Parser: `parse_node`, `check_event`, `parse_block_mapping_*` | 60% | 6.4% | 1.07x | own computation, flat | yes | only the `isinstance` loop in `check_event` |
| Composer, constructor, resolver: `compose_*`, `construct_object`, `resolve` | 66% | 6.9% | 1.07x | own computation, flat | yes | no |
| Dump side: emitter (`analyze_scalar`, `write_plain`, `emit`, `expect_*`), `serialize_node`, representer | 24% | about 15% | 1.18x | own computation, flat; largest single function 3.1% | yes | no |
| builtins (`isinstance`, `len`, `list.append`, `list.pop`) | n/a | 9.0% | n/a | called from all of the above | n/a | partly (change 1) |

Sum of p for the three groups attempted: 37.1%, so tier A on these targets could reach at most 1/(1−0.371) = **1.59x** even if they cost nothing afterwards. The profile is flat: no function is above 6.3% self time, so 1000x is out of reach in this tier by a factor of several hundred.

## 2. Tier table

| Tier | What changes | Status | Speedup | Cost to the user |
|---|---|---|---|---|
| A. Same language | Eliminate repeated bookkeeping; batch character loops | Done (3 changes + 1 guard) | 1.20x whole app, noise band ±11.3%, verdict `noise` (inconclusive) | 77 lines added, 20 removed in 3 files; no new dependency; public API of all 16 modules unchanged (498 names with every class attribute and signature compared, `evidence/api_surface.txt`); 6 private names added to `yaml.scanner` |
| B. Native fast path | Reader + scanner + parser + composer + emitter + serializer in compiled code, pure Python kept as fallback | **Not attempted (needs approval). Estimate only** | **about 6x** (3.6x to 8.5x): share moved p = 0.90, assumed k = 15 (k = 5 gives 3.6x, k = 50 gives 8.5x), 1/((1−p)+p/k) | A C or Rust toolchain, a build step, one binary per platform and Python version, and a second implementation to maintain. Upstream already has this shape (the LibYAML binding, not built here and excluded by this run's constraints); its error messages and marks differ from the pure-Python ones in places, so every error path and every subclass that overrides a Scanner/Parser/Emitter method would have to fall back to the Python code |
| C. Reuse, don't recompute | Content-addressed cache of load results across runs (sha256 of the text + loader class + library version → stored result, deep-copied on every hit) | **Not attempted (needs approval). Estimate only** | **about 3x on a warm cache, 1.0x or slightly slower on a cold one**. Basis: the 78% load share drops by an assumed 10x on a hit, 1/(0.22+0.78/10) = 3.4x; the dump share (19%) is not reusable because every dumped object is new | Disk or memory for the cache, a deep copy per hit (results are mutable), and a stale-answer risk whenever constructors, implicit resolvers or the library change at runtime (`add_constructor`, `add_implicit_resolver`); no gain for inputs never seen before |

## 3. Output table (one row per change)

| tier | change (commit) | function speedup (scanner+reader micro-workload, vs baseline) | whole-app speedup (vs baseline, cumulative) | noise band | replay (passed/total, of which held out) | cost and risk | kept? |
|---|---|---|---|---|---|---|---|
| A | 1. Token queue: `need_more_tokens` returns at once when no simple key is pending (86% of its calls in the workload); `check_token` / `check_event` use one `isinstance` with the tuple (eb83ca0) | 1.13x (noise, band ±10.3%) | 1.13x (noise, band ±68.0%) | ±68.0% | 1796/1796, 300 held out; fresh random 2500/2500 | 5 lines added, 6 removed. A subclass that overrides `stale_possible_simple_keys` or `next_possible_simple_key` is no longer called from `need_more_tokens` when there is no pending key (the result is the same, the call count is not) | kept on the branch; whole-app speedup **inconclusive** (does not count as a result) |
| A | 2. Scanner batching: spaces + comment skipped with one regexp in `scan_to_next_token`, indentation after a line break skipped at once in `scan_plain_spaces`, end of a plain-scalar chunk found with one regexp in `scan_plain`; original loops kept as the fallback (3bac992, guard de85e49) | 1.25x (faster, band ±10.0%) (cumulative) | 1.26x (noise, band ±23.1%) (cumulative) | ±23.1% | 1796/1796, 300 held out; fresh random 2 × 2500 identical | 64 lines added, 16 removed; 6 private module names in `yaml.scanner`. Whitespace fast path only for the stock Reader with the whole input buffered (str and bytes input; file-like streams keep the original loop until EOF has been read) | kept on the branch; whole-app speedup **inconclusive** (does not count as a result) |
| A | 3. `Reader.forward(n)` advances over a printable run in one step (8977389) | 1.29x (noise, band ±23.1%) (cumulative) | 1.20x (noise, band ±11.3%) (cumulative, 15 rounds); rerun 1.20x (noise, band ±17.5%) | ±11.3% / ±17.5% | 1796/1796, 300 held out; fresh random 2500/2500; `forward` stressed alone on 454,716 calls | 10 lines added. None known | kept on the branch; whole-app speedup **inconclusive** (does not count as a result) |

"Function speedup" is `harness/mb_scan.py` (tokenize the workload-shaped texts 30 times, about 1 s) run through the same A/A benchmark; it measures the Reader+Scanner code only. Whole-app figures are cumulative because the A side of every benchmark is the frozen baseline.

## 4. Every benchmark run (none omitted)

| # | file in `evidence/` | what | rounds | paired median | noise band | new version change (q1 to q3) | verdict |
|---|---|---|---|---|---|---|---|
| 0 | `bench_00_baseline_vs_baseline.txt` | baseline vs itself (setup check) | 9 | 5.688 s → 6.859 s, 0.83x | ±52.1% | -18.9% to +47.0% | noise |
| 1 | `bench_01_change1_eb83ca0.txt` | whole app, change 1 (snapshot eb83ca0) | 9 | 5.710 s → 4.397 s, 1.13x | ±68.0% | -33.6% to +8.1% | noise |
| 2 | `bench_02_change1+2_3bac992.txt` | whole app, changes 1+2 (snapshot 3bac992) | 9 | 10.452 s → 6.063 s, 1.26x | ±23.1% | -42.0% to -13.6% | noise |
| 3 | `bench_03_final_whole_app_8977389.txt` | whole app, FINAL: all kept changes, working tree at 8977389 | 15 | 4.881 s → 4.065 s, 1.20x | ±11.3% | -23.6% to -8.4% | noise |
| 4 | `bench_04_function_scan_3bac992.txt` | function level (scan only), changes 1+2 | 9 | 0.762 s → 0.609 s, 1.25x | ±10.0% | -24.9% to -10.9% | faster |
| 5 | `bench_04_function_scan_8977389.txt` | function level (scan only), changes 1+2+3 | 9 | 0.987 s → 0.763 s, 1.29x | ±23.1% | -34.1% to -14.3% | noise |
| 6 | `bench_04_function_scan_eb83ca0.txt` | function level (scan only), change 1 | 9 | 0.734 s → 0.638 s, 1.13x | ±10.3% | -19.0% to -8.1% | noise |
| 7 | `bench_05_final_whole_app_rerun_8977389.txt` | whole app, FINAL rerun, same tree | 12 | 3.649 s → 3.781 s, 1.20x | ±17.5% | -26.0% to -8.8% | noise |

Runs 0 and 1 overlapped with my own recording and replay jobs (my mistake; from run 2 on nothing of mine heavier than a sub-second script ran during a benchmark), and every run overlapped with the other job on this machine (load average 8 to 16 on 10 cores). A noise band above the skill's 10% limit means the run cannot support a claim in either direction. Only run 4 (function level, changes 1+2, band ±10.0%) reached a verdict other than `noise`.

In run 7 the two medians printed by the tool point the other way from its 1.20x: they are medians of each column taken separately during a run in which the load swung, while 1.20x is the median of the per-round ratios. That run is `noise` either way.

Rule for the final figure, fixed before the rerun (run 7) was read: the rerun replaces the 15-round run only if its noise band is within 10%; otherwise the whole-app verdict stays `noise` and the 15-round run is the one quoted. The rerun's band was wider, so run 3 is quoted.

**Why I stopped:** two candidates in a row (runs 1 and 2) came back `noise`, and what is left in tier A is constant-factor tuning with ceilings of about 3% each (the `fetch_more_tokens` dispatch chain, `Emitter.analyze_scalar`), which cannot clear this machine's noise. Change 3 was already written when run 2 came back; I verified it and measured it as part of the final runs instead of as a third separate candidate. Candidates considered and not attempted: dispatch shortcut for plain scalars in `fetch_more_tokens`, a narrow fast path in `Emitter.analyze_scalar`, batching the quoted-scalar loops, resolving a scalar once instead of twice in `Serializer.serialize_node`.

## 5. Evidence that behavior is unchanged

What "same" means here (written before the changes): for each input text, in each of 7 input forms (str, UTF-8 bytes, UTF-16 bytes, `StringIO`, `BytesIO`, and two streams that return 7 characters / 5 bytes per `read`), the following must be identical to the baseline: the full token stream of `yaml.scan`, the event stream of `yaml.parse`, and the node graph of `yaml.compose_all`, each with every mark (name, index, line, column, pointer, snippet); the values of `safe_load`, `safe_load_all`, `load_all` with `FullLoader` and `BaseLoader` (compared by `repr`, which shows types); the text of `safe_dump_all`, `safe_dump`, `dump_all`, `emit` and `serialize_all` under 8 option sets (defaults, block, flow + width + indent, double-quoted + explicit start/end, canonical, literal style + CRLF + version, single-quoted + narrow width, UTF-16 bytes output); and for failures the exception class and its full message. Harness: `harness/yh.py`.

| source | cases | identical | notes |
|---|---|---|---|
| Recorded on the baseline with `replay.py record` (577 seed texts: about 510 files of PyYAML's own `tests/legacy_tests/data`, workload-shaped manifests / CI files / API description, hand-written edge texts; plus 923 seeded mutants of them) | 1500 recorded; 4 nondeterministic on the baseline itself and set aside (probably `set` ordering under hash randomization; not investigated); 1496 used, 300 of them held out | 1496/1496, held out 300/300 | `evidence/replay_03_change3.txt`, `evidence/replay_04_final_clean_head.txt` |
| Edge cases derived by `replay.py derive` (answers from the baseline) | 300 | 300/300 | same files |
| Fresh random, new seed chosen after each change was written (seeds 91001–91004, `harness/fuzz.py`, run in two processes with `PYTHONHASHSEED=0`) | 4 × 2500 = 10,000, about 69% of them raise in at least one section | 10,000/10,000 (the last 2500 are on the final code) | `evidence/replay_0*.txt`; seed 91002 was run on an earlier form of change 2 and its log was overwritten by the re-run with seed 91003, the raw outputs `fuzz_*_91002.jsonl` remain |
| `Reader.forward` stressed alone against a verbatim copy of the baseline loop | 120,000 random texts, 454,716 calls, state compared after every call (pointer, index, line, column, buffer, eof, raw_buffer, exception type); about 33,488 of them eligible for the fast path | all identical | `evidence/stress_forward.txt`; also checked exhaustively over all 1,114,112 code points that no printable character is a line break, CR or BOM, which is what the fast path relies on |
| Subclasses that override Reader/Scanner/Parser methods (23 methods counted, plus one subclass per single override of `peek`, `forward`, `update`, `prefix`) | 900 texts (str input) × 5 subclasses = 4500 runs | tokens, errors and per-method call counts identical in 4500/4500 | `evidence/override_check.txt` |
| Project test suite | 1287 tests | 1287 passed, 0 failed (same as baseline) | `evidence/tests_final.txt` |
| Frozen workload hash | 1 | identical (`7fd9bfbf…cdc8`) in every benchmark run | `evidence/bench_*.txt` |

Share of the 2500 final fresh-random cases that reached each changed path (`evidence/fastpath_coverage.txt`): early return in `need_more_tokens` 97% of cases (2.99M hits; the full check still ran 297k times); batched space/comment skip 97%; plain-scalar regexp 63% conclusive, and 16% of cases also hit the "match reached the end of the buffer, use the original loop" fallback (the small-chunk streams exist to force this); batched indentation skip in `scan_plain_spaces` 16%; `forward` fast path 86%.

**The harness can fail:** I planted one bug in a copy of the final code (the flow-context plain-scalar regexp forgets that `?` ends a chunk). `replay.py check` exited 2 with mismatches including a held-out case, and the fresh-random differential reported 54 of 2500 cases different (`evidence/planted_bug.txt`).

## 6. How to undo each change on its own

All on branch `moonshot` in `yaml-work/`; each is one commit and reverts cleanly in reverse order:

- `git revert 8977389` — change 3 (`Reader.forward`).
- `git revert de85e49 3bac992` — change 2 and its guard (scanner batching).
- `git revert eb83ca0` — change 1 (token queue).

The baseline copy `yaml-baseline/` was provided frozen and is left exactly as it was (clean at 575f0e8). Recorded cases, harness and raw outputs are in `yaml-scratch/` (`cases/`, `harness/`, `evidence/raw/`), outside the repository.

## 7. Bugs found but not fixed

None in PyYAML. (One oddity seen and left alone: the baseline's `Reader.forward` raises `IndexError` half-way, with partly advanced state, when asked to move past the end of input; the new code reproduces that exactly.)

## 8. Not verified

- The speedup itself: every whole-app verdict is `noise`. Rerun `tools/bench_locked.py` on a quiet machine before claiming any number.
- Per-change whole-app speedups: both per-change runs were `noise` with bands of ±68% and ±23% (machine busy, and my own replay jobs overlapped runs 0 and 1).
- Why 4 of the 1500 recorded cases are nondeterministic on the baseline itself: not investigated (probably `set` ordering under hash randomization); they were set aside, not compared.
- Subclasses that override `stale_possible_simple_keys` or `next_possible_simple_key`: not replayed; they see fewer calls after change 1 (see output table).
- File-like input larger than one 4096-character read: covered only through the small-chunk stream modes (7 characters / 5 bytes per read) and `StringIO`/`BytesIO` of small texts, not with real multi-megabyte files.
- Speed for file-like streams: not benchmarked. The whitespace fast paths are off for them until EOF has been read, so the gain there is smaller than for str/bytes input.
- Other Python versions, other machines, and the LibYAML (C) path: not run. Only CPython 3.12 on this arm64 Mac.
- Tier B and C figures are estimates from the profile shares and an assumed k; nothing was built or measured.
