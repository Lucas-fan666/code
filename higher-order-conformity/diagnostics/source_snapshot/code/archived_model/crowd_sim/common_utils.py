"""Common network representation, topology statistics and validation."""

from collections import Counter
from collections.abc import Iterable, Mapping, Sequence, Set
from dataclasses import dataclass
from itertools import combinations
from math import isclose

import numpy as np

Edge = tuple[int, int]
Face = tuple[int, int, int]


@dataclass(frozen=True)
class NetworkSpec:
    n_nodes: int
    edges: tuple[Edge, ...]
    faces: tuple[Face, ...]
    neighbors: tuple[frozenset[int], ...]
    faces_of: tuple[tuple[Face, ...], ...]
    observation_neighbors: tuple[frozenset[int], ...]
    labels: tuple[str, ...]
    arcs: tuple[Edge, ...] | None
    is_dynamic: bool

    @property
    def degree(self) -> tuple[int, ...]:
        return tuple(map(len, self.neighbors))


@dataclass(frozen=True)
class FaceTrade:
    # The first side has the all-anchor group. The second has the all-other group.
    anchor: Face
    other: Face

    @property
    def nodes(self) -> tuple[int, ...]:
        return self.anchor + self.other


@dataclass(frozen=True)
class MatchedNetworks:
    first: NetworkSpec
    second: NetworkSpec
    trades: tuple[FaceTrade, ...]


def extract_triangles_from_edges(
    edges: Iterable[Edge], neighbors: Sequence[Set[int]] | Mapping[int, Set[int]]
) -> tuple[Face, ...]:
    """List graph cliques once, by the lowest two labels in each triangle."""
    return tuple(
        (i, j, k)
        for i, j in edges
        for k in sorted(neighbors[i] & neighbors[j])
        if k > j
    )


def _canonical_groups(groups, size: int, n_nodes: int):
    result = set()
    for members in groups:
        group = tuple(sorted(map(int, members)))
        if len(group) != size or len(set(group)) != size:
            raise ValueError(f"Expected {size} distinct nodes in {group}")
        if group[0] < 0 or group[-1] >= n_nodes:
            raise ValueError(f"Node outside network in {group}")
        result.add(group)
    return tuple(sorted(result))


def make_network(
    n_nodes: int,
    edges: Iterable[Edge],
    faces: Iterable[Face] | None = None,
    *,
    arcs: Iterable[Edge] | None = None,
    labels: tuple[str, ...] | None = None,
    is_dynamic: bool = False,
) -> NetworkSpec:
    if n_nodes < 1:
        raise ValueError("A network requires at least one node")
    edge_list = _canonical_groups(edges, 2, n_nodes)
    labels = tuple(map(str, range(n_nodes))) if labels is None else labels
    if len(labels) != n_nodes or len(set(labels)) != n_nodes:
        raise ValueError("Expected one unique label per node")

    adjacency = [set() for _ in range(n_nodes)]
    for i, j in edge_list:
        adjacency[i].add(j)
        adjacency[j].add(i)
    neighbors = tuple(frozenset(row) for row in adjacency)
    face_list = (
        extract_triangles_from_edges(edge_list, neighbors)
        if faces is None
        else _canonical_groups(faces, 3, n_nodes)
    )
    incidence = [[] for _ in range(n_nodes)]
    for face in face_list:
        if any(j not in neighbors[i] for i, j in combinations(face, 2)):
            raise ValueError(f"Face {face} is missing an edge in its pairwise projection")
        for member in face:
            incidence[member].append(face)

    arc_list = None
    observation_neighbors = neighbors
    if arcs is not None:
        arc_list = tuple(sorted({(int(i), int(j)) for i, j in arcs}))
        if _canonical_groups(arc_list, 2, n_nodes) != edge_list:
            raise ValueError("Undirected discussion edges must equal the projection of the arcs")
        outgoing = [set() for _ in range(n_nodes)]
        for i, j in arc_list:
            outgoing[i].add(j)
        observation_neighbors = tuple(frozenset(row) for row in outgoing)

    return NetworkSpec(
        n_nodes, edge_list, face_list, neighbors, tuple(map(tuple, incidence)),
        observation_neighbors, labels, arc_list, is_dynamic,
    )


def face_pair_counts(faces: Iterable[Face]) -> Counter:
    """Count pair co-participation with multiplicity over all filled faces."""
    return Counter(edge for face in faces for edge in combinations(face, 2))


def check_matched_networks(first: NetworkSpec, second: NetworkSpec) -> None:
    if first.labels != second.labels or first.edges != second.edges or first.arcs != second.arcs:
        raise ValueError("Matched groups must share nodes, edges and observation connections")
    if first.faces == second.faces:
        raise ValueError("Matched groups must use different filled faces")
    if face_pair_counts(first.faces) != face_pair_counts(second.faces):
        raise ValueError("Matched groups must preserve each pair's triadic co-participation count")
    if tuple(map(len, first.faces_of)) != tuple(map(len, second.faces_of)):
        raise ValueError("Matched groups must preserve each node's triadic participation count")


def graph_summary(net: NetworkSpec) -> dict:
    degrees = net.degree
    remaining = set(range(net.n_nodes))
    component_sizes = []
    while remaining:
        stack = [remaining.pop()]
        size = 0
        while stack:
            node = stack.pop()
            size += 1
            found = net.neighbors[node] & remaining
            remaining.difference_update(found)
            stack.extend(found)
        component_sizes.append(size)
    return {
        "nodes": net.n_nodes,
        "edges": len(net.edges),
        "faces": len(net.faces),
        "arcs": None if net.arcs is None else len(net.arcs),
        "mean_degree": 2 * len(net.edges) / net.n_nodes,
        "max_degree": max(degrees),
        "degree_counts": dict(sorted(Counter(degrees).items())),
        "mean_face_degree": 3 * len(net.faces) / net.n_nodes,
        "face_degree_counts": dict(sorted(Counter(map(len, net.faces_of)).items())),
        "isolates": degrees.count(0),
        "observation_isolates": sum(not row for row in net.observation_neighbors),
        "components": len(component_sizes),
        "largest_component": max(component_sizes),
    }


def polarization(mean: float, variance: float) -> float:
    """Normalized population variance, with zero for constant boundary opinions."""
    denominator = mean * (1.0 - mean)
    return float(np.clip(variance / denominator, 0.0, 1.0)) if denominator > 0 else 0.0


def time_grid(duration: float, step: float) -> tuple[float, ...]:
    """Include zero and the actual endpoint, including a final partial interval."""
    if duration <= 0 or step <= 0:
        raise ValueError("Duration and grid step must be positive")
    stops = [0.0]
    for index in range(1, int(duration / step) + 1):
        value = index * step
        if value < duration and not isclose(value, duration, rel_tol=0, abs_tol=1e-10):
            stops.append(value)
    stops.append(duration)
    return tuple(stops)


def random_stream(seed: int, *keys: int) -> np.random.Generator:
    return np.random.default_rng(np.random.SeedSequence([seed, *keys]))
