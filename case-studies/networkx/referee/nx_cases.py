"""Referee cases for networkx. nx_cases.py <seed> <n> prints one hash per case; SHOW=<i> prints case i in full.

Each case builds a small random graph (any of the four graph classes; weighted or not; self-loops, isolated
nodes, parallel edges; int, str or tuple nodes) and calls a few functions with random optional arguments.
Results are compared exactly: float bits, dict and list order, exception type and message. Sets are compared as sets.
"""
import hashlib, os, random, sys

import networkx as nx

seed, n = int(sys.argv[1]), int(sys.argv[2])
show = int(os.environ.get("SHOW", -1))
AIM = os.environ.get("AIM")  # AIM=1: only the functions behind cluster._triangles_and_degree_iter, on graphs and views with many self-loops
r = random.Random(seed)


def canon(x):
    if isinstance(x, (set, frozenset)):
        return ("set", sorted(repr(canon(i)) for i in x))
    if isinstance(x, dict):
        return ("dict", [(canon(k), canon(v)) for k, v in x.items()])
    if isinstance(x, (list, tuple)):
        return (type(x).__name__, [canon(i) for i in x])
    if isinstance(x, nx.Graph):
        return (type(x).__name__, list(x.nodes(data=True)), list(x.edges(keys=True, data=True)) if x.is_multigraph() else list(x.edges(data=True)), dict(x.graph))
    if hasattr(x, "__next__") or type(x).__name__.endswith("View") or type(x).__name__ in ("dict_keys", "dict_values", "dict_items", "map", "filter"):
        return ("iter", [canon(i) for i in x])
    return x


def attempt(f):
    try:
        return canon(f())
    except RecursionError:
        return "RecursionError"
    except Exception as e:
        return (type(e).__name__, str(e))


def graph():
    cls = r.choice([nx.Graph] * (12 if AIM else 3) + [nx.DiGraph, nx.DiGraph, nx.MultiGraph, nx.MultiDiGraph])
    size = r.choice([0, 1, 2, 3, 5, 8, 12, 20, 30, 45])
    kind = r.random()
    if kind < 0.6:
        nodes = list(range(size))
    elif kind < 0.8:
        nodes = [f"n{i}" for i in range(size)]
    else:
        nodes = [(i % 4, i // 4) for i in range(size)]
    r.shuffle(nodes)
    G = cls()
    G.add_nodes_from(nodes[: r.randint(0, size)])
    wkind = r.choice(["none", "int", "int", "float", "some", "w", "neg", "zero"])
    dens = r.choice([0.03, 0.08, 0.15, 0.3, 0.6])
    for u in nodes:
        for v in nodes:
            if r.random() < dens and (u != v or r.random() < (0.6 if AIM else 0.15)):
                d = {}
                if wkind == "int":
                    d["weight"] = r.randint(1, 9)
                elif wkind == "float":
                    d["weight"] = r.choice([0.1, 0.25, 1.5, 2.0, 1 / 3, 7.7])
                elif wkind == "some" and r.random() < 0.5:
                    d["weight"] = r.randint(1, 5)
                elif wkind == "w":
                    d["w"] = r.randint(1, 9)
                elif wkind == "neg":
                    d["weight"] = r.randint(-1, 6)
                elif wkind == "zero":
                    d["weight"] = r.choice([0, 0, 1, 2])
                G.add_edge(u, v, **d)
                if G.is_multigraph() and r.random() < 0.2:
                    G.add_edge(u, v, **d)
    if r.random() < 0.3 and size > 6:  # make a second component
        G.remove_nodes_from(nodes[: size // 3])
        G.add_nodes_from(nodes[: size // 6])
    if AIM and len(G) > 2:
        keep = set(list(G)[:: r.choice([1, 2, 3])])
        k = r.random()
        if k < 0.15:
            G = G.subgraph(keep)
        elif k < 0.3:
            G = nx.subgraph_view(G, filter_node=lambda x: x in keep, filter_edge=lambda *e: hash(e[:2]) % 5 != 0)
        elif k < 0.4 and not G.is_multigraph():
            G = G.edge_subgraph(list(G.edges())[::2])
        elif k < 0.5 and G.is_directed():
            G = G.to_undirected(as_view=True)
    return G, wkind


def pick(G):
    return r.choice(list(G)) if len(G) and r.random() < 0.95 else "missing"


def calls(G, wkind):
    w = r.choice([None, "weight", "weight", "w" if wkind == "w" else "weight"])
    sd = r.randint(0, 5)
    C, S, A = nx.community, nx.shortest_paths, nx.algorithms
    nodes = lambda: r.choice([None, None, pick(G), list(G)[:4], list(G)[::-1], [pick(G), pick(G)], []])
    if AIM:
        return [
            ("clustering", lambda: nx.clustering(G, nodes=nodes(), weight=r.choice([None, None, "weight"]))),
            ("triangles", lambda: nx.triangles(G, nodes=nodes())),
            ("average_clustering", lambda: nx.average_clustering(G, nodes=r.choice([None, list(G)[:5]]), weight=r.choice([None, None, "weight"]), count_zeros=r.random() < 0.7)),
            ("transitivity", lambda: nx.transitivity(G)),
            ("generalized_degree", lambda: nx.generalized_degree(G, nodes=nodes())),
            ("iter", lambda: list(nx.algorithms.cluster._triangles_and_degree_iter(G, r.choice([None, list(G)[:6]])))),
        ]
    return [
        ("connected_components", lambda: list(nx.connected_components(G))),
        ("number_connected_components", lambda: nx.number_connected_components(G)),
        ("node_connected_component", lambda: nx.node_connected_component(G, pick(G))),
        ("is_connected", lambda: nx.is_connected(G)),
        ("louvain", lambda: C.louvain_communities(G, weight=w, resolution=r.choice([1, 1, 0.5, 2.5]), threshold=r.choice([1e-7, 1e-7, 0.01]), seed=sd, max_level=r.choice([None, None, 1, 2]))),
        ("louvain_partitions", lambda: list(C.louvain_partitions(G, weight=w, resolution=r.choice([1, 0.7]), seed=sd))),
        ("modularity", lambda: C.modularity(G, C.louvain_communities(G, seed=sd), weight=w or "weight")),
        ("betweenness", lambda: nx.betweenness_centrality(G, k=r.choice([None, None, 1, 3, len(G)]), normalized=r.random() < 0.6, weight=w, endpoints=r.random() < 0.3, seed=sd)),
        ("edge_betweenness", lambda: nx.edge_betweenness_centrality(G, k=r.choice([None, 2]), normalized=r.random() < 0.6, weight=w, seed=sd)),
        ("betweenness_subset", lambda: nx.betweenness_centrality_subset(G, sources=list(G)[:3], targets=list(G)[-3:], normalized=r.random() < 0.5, weight=w)),
        ("core_number", lambda: nx.core_number(G)),
        ("k_core", lambda: nx.k_core(G, k=r.choice([None, 1, 2]))),
        ("clustering", lambda: nx.clustering(G, nodes=r.choice([None, None, pick(G), list(G)[:4]]), weight=w)),
        ("triangles", lambda: nx.triangles(G, nodes=r.choice([None, None, pick(G), list(G)[:4]]))),
        ("average_clustering", lambda: nx.average_clustering(G, weight=w, count_zeros=r.random() < 0.7)),
        ("transitivity", lambda: nx.transitivity(G)),
        ("square_clustering", lambda: nx.square_clustering(G)),
        ("dijkstra_length", lambda: nx.single_source_dijkstra_path_length(G, pick(G), cutoff=r.choice([None, None, 3, 7.5]), weight=w or "weight")),
        ("dijkstra", lambda: nx.single_source_dijkstra(G, pick(G), target=r.choice([None, pick(G)]), cutoff=r.choice([None, 6]), weight=w or "weight")),
        ("dijkstra_pred", lambda: nx.dijkstra_predecessor_and_distance(G, pick(G), cutoff=r.choice([None, 5]), weight=w or "weight")),
        ("multi_source_dijkstra", lambda: nx.multi_source_dijkstra(G, set(list(G)[:2]), weight=w or "weight")),
        ("all_pairs_dijkstra_length", lambda: list(nx.all_pairs_dijkstra_path_length(G, cutoff=r.choice([None, 4]), weight=w or "weight"))),
        ("bidirectional_dijkstra", lambda: nx.bidirectional_dijkstra(G, pick(G), pick(G), weight=w or "weight")),
        ("dijkstra_path", lambda: nx.dijkstra_path(G, pick(G), pick(G), weight=w or "weight")),
        ("dijkstra_fn_weight", lambda: nx.single_source_dijkstra_path_length(G, pick(G), weight=lambda u, v, d: None if d.get("weight", 1) == 3 else 2)),
        ("shortest_path", lambda: nx.shortest_path(G, source=r.choice([None, pick(G)]), target=r.choice([None, pick(G)]), weight=w, method=r.choice(["dijkstra", "dijkstra", "bellman-ford"]))),
        ("shortest_path_length", lambda: nx.shortest_path_length(G, source=r.choice([None, pick(G)]), target=r.choice([None, pick(G)]), weight=w)),
        ("has_path", lambda: nx.has_path(G, pick(G), pick(G))),
        ("bfs_length", lambda: nx.single_source_shortest_path_length(G, pick(G), cutoff=r.choice([None, None, 0, 1, 2]))),
        ("bfs_target_length", lambda: nx.single_target_shortest_path_length(G, pick(G), cutoff=r.choice([None, 2]))),
        ("bfs_path", lambda: nx.single_source_shortest_path(G, pick(G), cutoff=r.choice([None, 2]))),
        ("all_pairs_bfs_length", lambda: list(nx.all_pairs_shortest_path_length(G, cutoff=r.choice([None, 2])))),
        ("bidirectional_bfs", lambda: nx.bidirectional_shortest_path(G, pick(G), pick(G))),
        ("average_shortest_path_length", lambda: nx.average_shortest_path_length(G, weight=w)),
        ("eccentricity", lambda: nx.eccentricity(G)),
        ("scc", lambda: list(nx.strongly_connected_components(G))),
        ("number_scc", lambda: nx.number_strongly_connected_components(G)),
        ("wcc", lambda: list(nx.weakly_connected_components(G))),
        ("condensation", lambda: nx.condensation(G)),
        ("mst", lambda: nx.minimum_spanning_tree(G, weight=w or "weight", algorithm=r.choice(["kruskal", "kruskal", "prim", "boruvka"]), ignore_nan=r.random() < 0.2)),
        ("mst_edges", lambda: list(nx.minimum_spanning_edges(G, algorithm=r.choice(["kruskal", "prim"]), weight=w or "weight", keys=r.random() < 0.5, data=r.random() < 0.5))),
        ("max_st", lambda: nx.maximum_spanning_tree(G, weight=w or "weight")),
        ("degree_centrality", lambda: nx.degree_centrality(G)),
        ("in_degree_centrality", lambda: nx.in_degree_centrality(G)),
        ("out_degree_centrality", lambda: nx.out_degree_centrality(G)),
        ("closeness", lambda: nx.closeness_centrality(G, u=r.choice([None, None, pick(G)]), distance=w, wf_improved=r.random() < 0.7)),
        ("harmonic", lambda: nx.harmonic_centrality(G, distance=w)),
        ("degree", lambda: [list(G.degree()), list(G.degree(weight=w)), G.number_of_edges(), list(G.adjacency())]),
        ("views", lambda: [list(G.nodes(data=True)), list(G.edges(data=w or True)), {u: list(G[u]) for u in G}, list(G.neighbors(pick(G)))]),
        ("copies", lambda: [G.copy(), G.subgraph(list(G)[::2]).copy(), G.to_undirected() if G.is_directed() else G.to_directed(), nx.Graph(G)]),
        ("generators", lambda: [nx.powerlaw_cluster_graph(r.randint(3, 30), r.randint(1, 3), r.random(), seed=sd), nx.gnm_random_graph(r.randint(0, 20), r.randint(0, 40), seed=sd, directed=r.random() < 0.3)]),
        ("build", lambda: (lambda H: (H.add_weighted_edges_from([(u, v, d.get("weight", 1)) for u, v, d in G.edges(data=True)]), H.remove_edges_from(list(H.edges())[:2]), H)[2])(type(G)())),
    ]


for i in range(n):
    G, wkind = graph()
    menu = calls(G, wkind)
    chosen = [menu[r.randrange(len(menu))] for _ in range(4)]
    c = (type(G).__name__, wkind, len(G), G.number_of_edges(), [(name, attempt(f)) for name, f in chosen])
    if i == show:
        print(repr(c))
    print(hashlib.sha1(repr(c).encode("utf-8", "backslashreplace")).hexdigest()[:16])
