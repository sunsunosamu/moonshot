<p align="center">
  <img src="assets/banner-en.jpg" alt="MOONSHOT: not 10% better, 1000× faster" width="100%">
</p>

<p align="center"><b>English</b> · <a href="README.zh-CN.md">简体中文</a></p>

<p align="center">
  <b>Give your coding agent moonshot goals, and make it back every number with evidence.</b>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Claude%20Code-skill-d97757" alt="Claude Code skill">
  <img src="https://img.shields.io/badge/Agent%20Skills-compatible-555" alt="Agent Skills compatible">
  <img src="https://img.shields.io/badge/python-3.9%2B%20·%20no%20dependencies-3776ab" alt="Python 3.9+, no dependencies">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-555" alt="MIT"></a>
</p>

## Why

It started with a four-line prompt, adapted from [a post by lauren (@poteto)](https://x.com/poteto/status/2126754224843473374) that opens with *"your prompts should feel a little delusional"*:

> Make the project 1000× faster.<br>
> Delete half the codebase without breaking anything.<br>
> Turn every bug we have ever fixed into a property test.<br>
> Find every implicit invariant, then formally prove it or find a counterexample.

These goals are out of reach on purpose. They push the agent past small fixes and make it rethink the structure.

Out-of-reach goals also tempt an agent to fake the result: delete tests to "shrink" the code, tweak the benchmark to "speed it up", call something proven when it is not. **moonshot keeps the ambition and requires evidence for every result.** If the code only got 3× faster, it reports 3×. If it cannot tell, it says "inconclusive".

## Four goals

| Goal | What the agent does | What counts |
|---|---|---|
| **① Faster** | Profiles for hot spots and computes the ceiling with Amdahl's law first. Fixes the algorithm in the same language, then prices a native (Rust) fast path as an option you approve | The replay matches, and the benchmark result is outside the noise band |
| **② Smaller** | Removes dead code, duplicate implementations, hand-rolled replacements for the standard library, needless abstraction | All tests pass and every rewritten function replays identically. Removing a feature is only proposed; a person decides |
| **③ Bug → property test** | Walks the git history and generalizes each fixed bug into a property | With the original fix reverted, the test must fail |
| **④ Invariants** | Turns each "always" and "never" in comments and assertions into a checkable statement | A type guarantee, a formal proof, or a counterexample. Anything backed only by tests is labeled "unproven" |

When several goals run together, the order is fixed: ③ → ④ → ① → ②. The safety net goes up before anything is cut.

## The evidence loop

All four goals share one loop, and every change goes through it:

```mermaid
flowchart LR
    A[Freeze baseline] --> B[Change one thing]
    B --> C{Differential replay<br>same behavior?}
    C -- mismatch --> R[Roll back]
    C -- match --> D{A/A benchmark<br>outside the noise band?}
    D -- slower or output differs --> R
    D -- inconclusive --> N[Does not count:<br>roll back, save the patch]
    D -- faster --> K[Keep<br>one commit per step]
```

- **Frozen baseline.** Before touching anything, an untouched copy of the original is set aside. It is the answer key for replay and the control for benchmarks.
- **Differential replay.** Before a function is rewritten, test cases are collected, and every expected answer comes from running the original: calls recorded under a real workload, edge inputs (NaN, -0.0, empty values, non-ASCII text), mutations of the recorded inputs, and random inputs generated only after the new code is written.
- **Held-out cases.** Every fifth recorded case is hidden from whoever writes the code. A failure there is reported by index only, without values, so the answer does not leak.
- **A/A benchmark.** How much the original varies against itself is the noise band. A change counts as faster or slower only when it falls entirely outside that band.
- **One reversible step at a time.** One commit per change. At most three attempts per target, and after two inconclusive results in a row the agent stops and reports.
- **Look before writing.** Before any speed work, the agent compares the hot code with the project's main branch, searches its pull requests, and looks for a native path the project already ships. A fix that is already merged is reported as an upgrade, not claimed.

## A/A benchmark script

[`scripts/bench.py`](scripts/bench.py) uses only the Python standard library. Each round runs the baseline, the baseline again, and the new version, in rotating order so drift is spread evenly across all three.

```console
$ python3 scripts/bench.py --base 'sleep 0.2' --new 'sleep 0.05'
baseline 0.217s -> new 0.068s, 3.18x (paired median of 5 rounds)
noise band ±4.4% (baseline vs itself), new version change -69.7% to -68.2%
machine: Darwin arm64, 10 cores, 2026-12-08
output: identical
verdict: faster
```

| Verdict | Meaning | Exit code |
|---|---|---|
| `faster` | The whole change is faster than the noise band | 0 |
| `noise` | The change does not clear the noise band: inconclusive | 0 |
| `slower` | The whole change is slower than the noise band | 1 |
| `output_mismatch` | The baseline prints the same thing every run, and the new version prints something else | 2 |

The script also works on its own, without the skill.

## Report card

When a speed run ends, the skill makes a card you can post:

![Report card: python-tabulate with a native fast path, 7.38x faster](case-studies/tabulate/card-native.svg)

[`scripts/card.py`](scripts/card.py) reads every number from saved tool output: the benchmark, the replay check and the test run. Nothing on it is typed in. The big number appears only when the benchmark says `faster`, every replayed case is identical and no test failed. Otherwise the card says what is missing:

![Report card: networkx whole workload, inconclusive](case-studies/networkx/card-whole.svg)

```bash
python3 scripts/card.py --project 'my-lib 1.2' --bench bench.txt --replay replay.txt --tests tests.txt --change '5 lines of Python'
```

Add `--lang zh` for a Chinese card. On macOS, `sips -s format png card.svg --out card.png` turns it into a PNG.

## Install

Moonshot is a plain [Agent Skills](https://agentskills.io) folder: one `SKILL.md` plus a few Python scripts. Any agent that reads the format can use it. Clone it into the folder your agent reads:

| Agent | Command |
|---|---|
| Claude Code | `git clone https://github.com/sunsunosamu/moonshot ~/.claude/skills/moonshot` |
| Codex, DeepSeek Harness (dsh), Cursor, GitHub Copilot, Gemini CLI, OpenCode, and others that read the shared folder | `git clone https://github.com/sunsunosamu/moonshot ~/.agents/skills/moonshot` |

For one project only, clone into `.claude/skills/moonshot` or `.agents/skills/moonshot` inside it. If you use several agents, clone once and link the other folder to it: `ln -s ~/.agents/skills/moonshot ~/.claude/skills/moonshot`.

Start a new session, then type `/moonshot` (where your agent supports it), or just ask: "make this project much faster". If you do not name a goal, it assesses all four first and waits for you to pick one.

Tested on 2026-12-10: Claude Code and Codex load it and run its scripts. The other agents are listed from their documentation and were not run.

The full rules are in [`SKILL.md`](SKILL.md), about 190 lines. Worth a read. A Chinese version is in [`SKILL.zh-CN.md`](SKILL.zh-CN.md).

## Status and roadmap

Stated plainly:

- [x] How to pursue each of the four goals, and the shared evidence loop
- [x] The A/A benchmark script, with every verdict exercised
- [x] A full run on a real project, with published results: [python-tabulate](case-studies/tabulate/README.md). 1.46x from a 5-line change in Python, 7.9x with a native fast path, output byte-for-byte identical in both
- [x] Round 0 against fast-anything on the same project, and what it changed in the skill: [corpus plan and scoreboard](docs/corpus-plan.md)
- [x] Round 1 on two widely used libraries, each run by a fresh agent and checked by a referee: [PyYAML](case-studies/pyyaml/README.md) (about 1.26x; the C loader it already ships is 5.3x on the same workload) and [networkx](case-studies/networkx/README.md) (`nx.clustering` 2.56x over release 3.7 from 5 lines, a fix the maintainers had already merged on `main`; the whole workload came back inconclusive)
- [x] The report card, generated from saved evidence only
- [ ] Record-and-replay tools. The Python one exists and served as the referee in round 0, but it is not published here yet; JS/TS and Swift are not started. Until then the agent writes a recorder on the spot, following `SKILL.md`
- [ ] A verdict with more power on a busy machine, once its false-positive rate has been measured
- [ ] A native-tier round on a mature library, where same-language changes ran out at 1.1x to 1.6x
- [ ] More projects in the corpus, rerun after every change to the skill

Issues and pull requests are welcome, especially reports from real projects.

## Credits

The idea comes from [lauren](https://github.com/poteto) ([@poteto](https://x.com/poteto) on X). [Her post](https://x.com/poteto/status/2126754224843473374) argued that prompts should feel a little delusional, and listed the four goals this skill is built around. Her original said 100x; we turned it up to 1000x. moonshot is our attempt to keep that ambition and add the evidence to back it.

The evidence loop is adapted from [fast-anything](https://github.com/EL4CTEO/fast-anything): recording real calls and replaying them, held-out cases, the A/A noise control, and skipping functions under 2% of the run all come from it. For the native tier, moonshot uses fast-anything's flow when it is installed, and adds its own acceptance checks on top.

Built by [sunsunosamu](https://github.com/sunsunosamu) with Claude.

## License

[MIT](LICENSE)
