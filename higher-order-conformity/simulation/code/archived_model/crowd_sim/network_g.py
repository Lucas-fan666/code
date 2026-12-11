"""SocioPatterns discussion graphs and pair-matched changes to observed faces."""

from collections import Counter, defaultdict
from dataclasses import dataclass
import gzip
from pathlib import Path

import numpy as np

from .common_utils import (
    Edge,
    Face,
    FaceTrade,
    MatchedNetworks,
    NetworkSpec,
    check_matched_networks,
    extract_triangles_from_edges,
    make_network,
)


@dataclass(frozen=True)
class ContactGraph:
    network: NetworkSpec
    n_contact_bins: int
    first_timestamp: int
    last_timestamp: int
    n_synchronous_faces: int
    n_faces_after_min_bins: int


def build_network_G_from_sociopatterns(
    data_path: Path,
    *,
    start: int | None = None,
    end: int | None = None,
    min_edge_bins: int = 1,
    min_face_bins: int = 1,
) -> ContactGraph:
    """Aggregate contacts using same-timestamp triangle closure for filled faces."""
    if min_edge_bins < 1 or min_face_bins < 1 or (
        start is not None and end is not None and end <= start
    ):
        raise ValueError("Require positive frequency thresholds and start < end")
    open_file = gzip.open if data_path.suffix == ".gz" else open
    by_timestamp: dict[int, set[tuple[str, str]]] = defaultdict(set)
    with open_file(data_path, "rt", encoding="utf-8-sig") as stream:
        for line_number, line in enumerate(stream, 1):
            fields = line.replace(",", " ").split()
            if not fields or fields[0].startswith("#"):
                continue
            if fields[0].lower() in {"t", "time", "time_seconds", "timestamp"}:
                continue
            if len(fields) < 3:
                raise ValueError(f"Expected timestamp and two IDs at line {line_number}")
            try:
                timestamp = int(fields[0])
            except ValueError as exc:
                raise ValueError(f"Invalid timestamp at line {line_number}: {fields[0]}") from exc
            if (start is not None and timestamp < start) or (end is not None and timestamp >= end):
                continue
            i, j = fields[1:3]
            if i != j:
                by_timestamp[timestamp].add(tuple(sorted((i, j))))
    if not by_timestamp:
        raise ValueError("The selected interval contains no recorded pair contacts")

    raw_labels = {member for edges in by_timestamp.values() for edge in edges for member in edge}
    labels = tuple(sorted(raw_labels))
    node_ids = {label: index for index, label in enumerate(labels)}
    edge_counts: Counter[Edge] = Counter()
    face_counts: Counter[Face] = Counter()
    for edges in by_timestamp.values():
        local_adjacency: dict[int, set[int]] = defaultdict(set)
        binned_edges = set()
        for left, right in edges:
            i, j = node_ids[left], node_ids[right]
            binned_edges.add((i, j))
            local_adjacency[i].add(j)
            local_adjacency[j].add(i)
        edge_counts.update(binned_edges)
        face_counts.update(extract_triangles_from_edges(binned_edges, local_adjacency))

    retained_edges = {edge for edge, count in edge_counts.items() if count >= min_edge_bins}
    frequent_faces = {face for face, count in face_counts.items() if count >= min_face_bins}
    retained_faces = {
        (i, j, k)
        for i, j, k in frequent_faces
        if (i, j) in retained_edges and (i, k) in retained_edges and (j, k) in retained_edges
    }
    network = make_network(len(labels), retained_edges, retained_faces, labels=labels)
    return ContactGraph(
        network, len(by_timestamp), min(by_timestamp), max(by_timestamp),
        len(face_counts), len(frequent_faces),
    )


def _trade_options(
    anchor: Face,
    incidence: tuple[tuple[Face, ...], ...],
    used_nodes: set[int],
):
    a, b, c = anchor
    excluded = set(anchor) | used_nodes
    for first in incidence[a]:
        suffix_a = set(first) - {a}
        if suffix_a & excluded:
            continue
        for second in incidence[b]:
            suffix_b = set(second) - {b}
            if suffix_b & excluded or len(suffix_a & suffix_b) != 1:
                yield None
                continue
            d = next(iter(suffix_a & suffix_b))
            e = next(iter(suffix_a - {d}))
            f = next(iter(suffix_b - {d}))
            third = tuple(sorted((c, e, f)))
            original = {anchor, first, second, third}
            alternative = {
                tuple(sorted(face)) for face in ((a, b, d), (a, c, e), (b, c, f), (d, e, f))
            }
            yield original, alternative, FaceTrade(anchor, tuple(sorted((d, e, f))))


def match_observed_faces(
    observed: NetworkSpec,
    rng: np.random.Generator,
    *,
    max_trades: int = 20,
    candidate_budget: int = 250_000,
) -> MatchedNetworks:
    """Find disjoint four-face trades that preserve edge and face incidence by pair."""
    if max_trades < 1 or candidate_budget < 1:
        raise ValueError("Trade search budgets must be positive")
    filled = set(observed.faces)
    used_nodes: set[int] = set()
    trades = []
    checks = 0
    for position in rng.permutation(len(observed.faces)):
        anchor = observed.faces[position]
        if used_nodes.intersection(anchor):
            continue
        for option in _trade_options(anchor, observed.faces_of, used_nodes):
            checks += 1
            if option is not None:
                original, alternative, trade = option
                if original.issubset(filled) and alternative.isdisjoint(filled):
                    filled.difference_update(original)
                    filled.update(alternative)
                    trades.append(trade)
                    used_nodes.update(trade.nodes)
                    break
            if checks >= candidate_budget:
                break
        if len(trades) >= max_trades or checks >= candidate_budget:
            break

    if not trades:
        raise ValueError(
            "No admissible matched regrouping was found within the search budget. "
            "The g_contacts profile can evaluate support on the observed faces."
        )
    changed = make_network(
        observed.n_nodes, observed.edges, filled, arcs=observed.arcs, labels=observed.labels,
    )
    check_matched_networks(observed, changed)
    return MatchedNetworks(observed, changed, tuple(trades))
