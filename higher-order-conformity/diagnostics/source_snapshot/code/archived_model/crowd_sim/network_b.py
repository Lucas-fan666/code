"""Static Erdős–Rényi–Gilbert discussion and observation networks."""

import numpy as np

from .common_utils import NetworkSpec, make_network


def build_network_B(
    n_nodes: int,
    p: float,
    seed: int | np.random.Generator,
    *,
    edge_mode: str = "undirected",
) -> NetworkSpec:
    if n_nodes < 2 or not 0 <= p <= 1:
        raise ValueError("ER requires at least two nodes and 0 <= p <= 1")
    rng = np.random.default_rng(seed)
    i, j = np.triu_indices(n_nodes, k=1)
    forward = rng.random(i.size) < p
    if edge_mode == "undirected":
        return make_network(n_nodes, zip(i[forward], j[forward]))
    if edge_mode != "directed":
        raise ValueError("edge_mode must be undirected or directed")

    # A->B means A can observe B. A discussion can use either direction.
    backward = rng.random(i.size) < p
    projected = forward | backward
    arcs = list(zip(i[forward], j[forward])) + list(zip(j[backward], i[backward]))
    return make_network(n_nodes, zip(i[projected], j[projected]), arcs=arcs)


def probability_for_degree(n_nodes: int, degree: float, edge_mode: str) -> float:
    if n_nodes < 2 or not 0 <= degree <= n_nodes - 1:
        raise ValueError("Target projected degree must be in [0, N-1]")
    q = degree / (n_nodes - 1)
    return 1.0 - (1.0 - q) ** 0.5 if edge_mode == "directed" else q
