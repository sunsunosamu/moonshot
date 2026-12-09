# Case study: networkx

![Report card: nx.clustering, 2.56x faster](card.svg)

**Project:** [networkx](https://github.com/networkx/networkx) 3.7, commit `49ca229`. 17,000 stars, about 300 million downloads a month, and the library with the most speed complaints of the 17 we looked at (54 issues).

**Request:** "Make this workload faster without changing behavior."

**Result:** `nx.clustering` is 2.3x to 2.6x faster from a 5-line change, with behavior identical on 70,000 referee cases. The whole 13-step workload did not get measurably faster: 1.09x, 1.21x and 0.96x in three referee runs, all `noise`. One more change was measured, came back `noise`, and was rolled back.

**Update, 2026-12-09:** no pull request was sent, because networkx's `main` branch already has the same fix. See [below](#the-same-fix-is-already-on-networkxs-main-branch).

This is what an honest small result looks like. The skill's ceiling table had said so before any code changed: about 1.10x was the most that same-language changes could give here.

![Report card: whole workload, inconclusive](card-whole.svg)

## How this round was run

Round 1 of the [corpus plan](../../docs/corpus-plan.md), with the same setup as the [PyYAML study](../pyyaml/README.md): a fresh agent with the skill, a frozen baseline, a frozen workload ([work.py](work.py)), 45 minutes and nobody to ask; then a referee with cases the agent never saw ([referee/nx_cases.py](referee/nx_cases.py)).

The workload builds a 16,000-node scale-free graph and runs an analytics pass: connected components, Louvain communities, sampled betweenness, core numbers, clustering, triangles, Dijkstra and BFS distances, shortest paths, strongly connected components, a minimum spanning tree, and degree and closeness centrality.

## What the agent did (36 minutes)

**Ceiling first.** Its table of the baseline run:

| Step | Share of the run | Removable waste found |
|---|---|---|
| Louvain (`_one_level`) | 22% | None: a per-node loop whose float additions must keep their order |
| Betweenness BFS | 13% | About 3%: two view objects built per visited node |
| `import networkx` | 11% | Not a code change |
| Clustering (`_triangles_and_degree_iter`) | 9.7% | About 7%: a set rebuilt for every pair of neighbors |
| Dijkstra | 7.6% | None found |
| Everything else | 37% | Each step under 7%, already tight |

Its conclusion before changing anything: same-language changes could reach about 1.10x.

**Kept: one change** ([kept-change.patch](kept-change.patch)), in `networkx/algorithms/cluster.py`:

```python
-        gen_degree = Counter(len(vs & (set(G[w]) - {w})) for w in vs)
+        gen_degree = Counter(len(vs & G_adj[w].keys()) - (w in G_adj[w]) for w in vs)
```

The old line built a new set of `w`'s neighbors for every (v, w) pair. The new line intersects with the dictionary's keys directly and subtracts one when `w` has a self-loop. It is behind `clustering`, `average_clustering`, `transitivity`, `triangles(nodes=...)` and `generalized_degree`.

**Rolled back: one change** ([rolled-back-betweenness.patch](rolled-back-betweenness.patch)). Reading the adjacency dict directly in the betweenness BFS replayed identically, but its own benchmark said `noise` (1.10x, band ±13.2%), so the agent reverted it.

**Its evidence:** 27,924 cases identical (15,912 held out on fresh seeds), a planted bug caught (369 mismatches), 600,000 direct comparisons of the old expression against the new, 9,600 extra cases on subgraph views, and the full test suite.

**A bug it found and did not fix:** some baseline results depend on Python's per-process string hash seed. With `PYTHONHASHSEED` unset, 204 of 11,400 cases changed between two runs of the unmodified library: key order from `generalized_degree`, the low bits of weighted `clustering`, and edge order in `edge_betweenness_centrality`, all on graphs with string node labels.

## What the referee found

**Behavior:**

| Check | Result |
|---|---|
| Project tests | 9,066 passed, 63 skipped, 741 xfailed: the same as the baseline |
| General cases, 10 fresh seeds | 30,000 of 30,000 identical |
| Cases aimed at the five clustering functions, 10 fresh seeds | 40,000 of 40,000 identical |
| Workload output hash | identical |
| Planted bug (self-loop correction removed) | caught by 47 of 3,000 general cases and 1,261 of 4,000 aimed cases |

Each case builds a small random graph (all four graph classes; weighted or not; self-loops, isolated nodes, parallel edges; int, str or tuple nodes) and calls four of about 50 functions with random optional arguments. Results must match exactly: float bits, dict and list order, exception type and message. Aimed cases add subgraph views and many self-loops.

**Speed** (files in [evidence/](evidence/)):

| What was timed | Median | Noise band | Verdict |
|---|---|---|---|
| `nx.clustering` on the workload graph, 8 passes, 9 rounds | 4.06 s → 1.49 s, 2.56x | ±24.0% | **faster** |
| Whole workload, 15 rounds, run 1 | 2.36 s → 2.10 s, 1.09x | ±18.5% | noise |
| Whole workload, 15 rounds, run 2 | 3.69 s → 3.07 s, 1.21x | ±27.7% | noise |
| Whole workload, 12 rounds, run 3 (a day later) | 3.24 s → 3.43 s, 0.96x | ±37.3% | noise |

The agent's own figures were 2.27x for the function (`faster`) and 1.06x for the whole workload (`noise`). The machine was shared with other work throughout; no run got under a 10% noise band. The function-level gain is large enough to clear even that.

## The same fix is already on networkx's main branch

The next step was meant to be a pull request. Checking `main` first showed there was nothing to send: networkx merged the same idea in [#8743](https://github.com/networkx/networkx/pull/8743) on 2026-09-25, four days after the 3.7 release that was the baseline here. The lines on `main` today (`f07485f`):

```python
        vs = G._adj[v].keys() - {v}
        gen_degree = Counter(len(vs & G._adj[w].keys()) - (w in G._adj[w]) for w in vs)
```

The second line is the agent's line. The agent worked from the frozen 3.7 tree and did not see the upstream change, so it found the same fix on its own. The credit for the fix belongs upstream.

| Check | Result |
|---|---|
| `nx.clustering` driver, release 3.7 → `main`, 9 rounds | 2.73 s → 1.01 s, 2.38x, noise band ±9.0%, `faster` |
| Same driver, the agent's version → `main`, 9 rounds | 1.05x, noise band ±20.6%, `noise` |
| Agent's version vs `main`, 12,000 aimed cases, dict key order ignored | 12,000 identical |
| Agent's version vs `main`, the same cases, compared exactly | 10,939 identical |

The exact comparison differs in one way. Upstream also changed how the set `vs` is built, which changes the order the set is walked in. As a result the Counter that `generalized_degree` returns lists its keys in a different order than in 3.7 in 200 of 2,702 calls. The counts are the same. `clustering`, `triangles`, `transitivity` and `average_clustering` are identical in every call. The agent's version keeps the 3.7 key order in all 2,702 calls. Key order in that Counter is not documented behavior, so this is a note and not a bug report.

So the numbers above stand as measurements against the 3.7 release. Anyone on `main`, or on the next release, already has the speedup.

**networkx's rules on AI-written contributions.** Its contributor guide asks that pull requests not come from AI tools unless a person has reviewed, understood and tested the change and can explain it; that AI use be stated; and that descriptions not be AI-written. Any future contribution from this project has to meet that.

## The next tiers, priced but not built

| Tier | Estimate | What it would cost |
|---|---|---|
| B. Native fast path for Louvain, betweenness and Dijkstra | about 2.0x (1.7x to 2.4x) | A Rust toolchain, wheels per platform, a second implementation of three algorithms. Inputs are graph objects, so the adjacency must be flattened and results rebuilt in the same order |
| C. Reuse results across runs, keyed by a hash of the graph | about 4x on a repeated run, 1.0x on a first run | Stale results if the key misses anything, disk space, a structural change |

Both are the agent's estimates. Nothing was built, because both need the owner's approval.

## What fast-anything offers here

Its scan (version 1.8.1) recommends porting four functions: the betweenness BFS (17% of the run), Louvain's `_one_level` (14%), `_dijkstra_multisource` (9%) and `_accumulate_basic` (3%). These are the same targets as the tier B estimate above. No port was run in this round, so there is no measured comparison. All four take a graph object, and in round 0 its recorder could not record arguments that are not plain data.

## What this changed in the skill

| Observation | Change |
|---|---|
| This agent rolled back a change whose benchmark said `noise`; the PyYAML agent kept such changes. The skill did not say which is right | Stop rule: keep a change only if some benchmark of it says `faster`; otherwise roll it back and save the patch |
| The only provable gain was at function level, and the card could only describe a whole workload | `card.py --what` names what was timed, and the card shows the spread across rounds |
| The referee recommended a pull request before looking at the project's main branch, where the fix had been merged ten weeks earlier | ① step 4: before writing anything, compare the hot files with the default branch and search merged and open pull requests. A fix that is already merged is reported as "upgrade or backport". Before proposing anything upstream, read the contribution rules |
| The ceiling table said 1.10x at best, which no run on this machine could have confirmed, and the budget still went to tier A | ① step 3: hold the ceiling against the noise band first, and tell the user when tier A cannot give a provable whole-workload result |
| The change reads `G._adj[w]` where the old code used `G[w]`, and the report could only list graph subclasses as unchecked | Replay rule: reading an internal attribute in place of the public accessor is a behavior change for subclasses. A shortcut applies to the stock class only |
| Results that depend on the string hash seed turned up in the baseline, and no rule said what to pin | Replay rule: pin hash seed, random seed, clock and locale on both sides, and list what still varies under bugs found |

## Reproduce

```bash
git clone https://github.com/networkx/networkx && cd networkx && git checkout 49ca229
git worktree add ../nx-baseline HEAD
git apply ../moonshot/case-studies/networkx/kept-change.patch
python3 ../moonshot/scripts/bench.py --rounds 9 \
  --base 'PYTHONPATH=../nx-baseline python3 ../moonshot/case-studies/networkx/referee/nx_clustering_driver.py' \
  --new  'PYTHONPATH=. python3 ../moonshot/case-studies/networkx/referee/nx_clustering_driver.py'
AIM=1 python3 ../moonshot/case-studies/networkx/referee/refdiff.py ../moonshot/case-studies/networkx/referee/nx_cases.py ../nx-baseline . 1 4000
```

Python 3.12 with numpy and scipy, macOS arm64, 10 cores. Not checked: graph subclasses that override `__getitem__` so that `G[w]` differs from `G._adj[w]`; graphs above 150 nodes other than the workload's own.
