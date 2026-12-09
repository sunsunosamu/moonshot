"""Frozen workload for networkx: a graph-analytics pass of the kind run on a knowledge or social graph.

python nx_work.py [n]   prints a sha256 of every result.
Only algorithms implemented in Python inside networkx are used (no SciPy-backed ones).
"""
import hashlib
import sys

import networkx as nx

N = int(sys.argv[1]) if len(sys.argv) > 1 else 16000

G = nx.powerlaw_cluster_graph(N, 4, 0.3, seed=1)  # scale-free with triangles, like most real graphs
for u, v in G.edges():
    G[u][v]["weight"] = 1 + (u * 31 + v * 17) % 9
D = nx.DiGraph()
D.add_weighted_edges_from((u, v, d["weight"]) for u, v, d in G.edges(data=True) if (u + v) % 3)
D.add_weighted_edges_from((v, u, d["weight"]) for u, v, d in G.edges(data=True) if (u * v) % 2)

out = []
out.append(sorted(len(c) for c in nx.connected_components(G)))
out.append(sorted(sorted(c)[:5] for c in nx.community.louvain_communities(G, weight="weight", seed=3)))
out.append(sorted(nx.betweenness_centrality(G, k=24, seed=2).items()))
out.append(sorted(nx.core_number(G).items()))
out.append(sorted(nx.clustering(G).items()))
out.append(sorted(nx.triangles(G).items()))
out.append([sorted(nx.single_source_dijkstra_path_length(G, s, weight="weight").items()) for s in range(0, N, N // 6)])
out.append([sorted(nx.single_source_shortest_path_length(G, s).items()) for s in range(1, N, N // 6)])
out.append([nx.shortest_path(G, s, N - 1 - s, weight="weight") for s in range(0, 40)])
out.append(sorted(len(c) for c in nx.strongly_connected_components(D)))
out.append(sorted(nx.minimum_spanning_tree(G, weight="weight").edges(data="weight")))
out.append(sorted(nx.degree_centrality(G).items()))
out.append(sorted(nx.closeness_centrality(G, u=s) for s in range(0, 12)))
print(hashlib.sha256(repr(out).encode()).hexdigest())
