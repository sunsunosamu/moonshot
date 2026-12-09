"""Function-level driver: nx.clustering and nx.transitivity on the workload's graph, 8 times. Prints a sha256."""
import hashlib

import networkx as nx

G = nx.powerlaw_cluster_graph(16000, 4, 0.3, seed=1)
h = hashlib.sha256()
for i in range(8):
    h.update(repr(sorted(nx.clustering(G).items())).encode())
h.update(repr(nx.transitivity(G)).encode())
print(h.hexdigest())
