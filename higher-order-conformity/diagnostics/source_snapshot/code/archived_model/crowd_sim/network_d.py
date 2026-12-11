"""Ring discussion network and the six-person matched grouping experiment."""

from itertools import combinations

import numpy as np

from .common_utils import (
    Edge,
    FaceTrade,
    MatchedNetworks,
    NetworkSpec,
    check_matched_networks,
    extract_triangles_from_edges,
    make_network,
)

FACES_A = ((0, 1, 2), (0, 3, 4), (1, 3, 5), (2, 4, 5))
FACES_B = ((0, 1, 3), (0, 2, 4), (1, 2, 5), (3, 4, 5))


def _perfect_matching(
    n_nodes: int, rng: np.random.Generator, forbidden: set[Edge]
) -> set[Edge]:
    # Reject the entire matching when necessary to keep the conditional sampling law.
    for _ in range(50_000):
        pairs = np.sort(rng.permutation(n_nodes).reshape(-1, 2), axis=1)
        selected = {tuple(row) for row in pairs.tolist()}
        if selected.isdisjoint(forbidden):
            return selected
    raise RuntimeError("Unable to sample a perfect matching under the edge restrictions")


def build_network_D(n_nodes: int, seed: int | np.random.Generator) -> NetworkSpec:
    if n_nodes < 8 or n_nodes % 2:
        raise ValueError("The ring requires an even N >= 8")
    rng = np.random.default_rng(seed)
    edges = {
        tuple(sorted((i, (i + distance) % n_nodes)))
        for i in range(n_nodes)
        for distance in (1, 2, 3)
    }
    edges.update(_perfect_matching(n_nodes, rng, edges))
    faces = [(i, (i + 1) % n_nodes, (i + 2) % n_nodes) for i in range(n_nodes)]
    net = make_network(n_nodes, edges, faces)
    if set(net.degree) != {7} or set(map(len, net.faces_of)) != {3}:
        raise RuntimeError("Ring degrees do not match the specified 7 edges and 3 faces per node")
    if not set(net.faces).issubset(extract_triangles_from_edges(net.edges, net.neighbors)):
        raise RuntimeError("A ring face is missing from the graph clique list")
    return net


def build_network_D_matched(
    n_nodes: int, seed: int | np.random.Generator
) -> MatchedNetworks:
    if n_nodes < 12 or n_nodes % 6:
        raise ValueError("The matched-block experiment requires N >= 12 divisible by six")
    rng = np.random.default_rng(seed)
    faces_a, faces_b, trades = [], [], []
    within_cell = set()
    for start in range(0, n_nodes, 6):
        faces_a.extend(tuple(start + i for i in face) for face in FACES_A)
        faces_b.extend(tuple(start + i for i in face) for face in FACES_B)
        trades.append(FaceTrade((start, start + 1, start + 2), (start + 3, start + 4, start + 5)))
        within_cell.update(combinations(range(start, start + 6), 2))
    edges = {edge for face in faces_a for edge in combinations(face, 2)}
    forbidden = within_cell.copy()
    for _ in range(3):
        cross_cell = _perfect_matching(n_nodes, rng, forbidden)
        edges.update(cross_cell)
        forbidden.update(cross_cell)
    first = make_network(n_nodes, edges, faces_a)
    second = make_network(n_nodes, edges, faces_b)
    check_matched_networks(first, second)
    if set(first.degree) != {7} or set(map(len, first.faces_of)) != {2}:
        raise RuntimeError("Matched-block degrees must be seven edges and two faces per node")
    return MatchedNetworks(first, second, tuple(trades))
