"""Poisson discussion events, common-reference choice and influence tracing."""

from collections.abc import Callable
from dataclasses import dataclass
from math import isclose, isfinite

import numpy as np

from .common_utils import NetworkSpec, graph_summary


@dataclass(frozen=True)
class ModelParams:
    n_observe: int = 5
    k: int = 2
    beta: float = 5.0
    h: float = 0.10
    mu: float = 0.25

    def __post_init__(self):
        if self.n_observe < 1 or self.k < 1:
            raise ValueError("n_observe and k must be positive")
        if not all(map(isfinite, (self.beta, self.h, self.mu))):
            raise ValueError("Model parameters must be finite")
        if self.beta < 0 or self.h <= 0 or not 0 < self.mu < 1:
            raise ValueError("Require beta >= 0, h > 0, and 0 < mu < 1")


@dataclass(frozen=True)
class ClockTape:
    start: float
    end: float
    times: np.ndarray
    marks: np.ndarray


@dataclass(frozen=True)
class EventRecord:
    time: float
    members: tuple[int, ...]
    reference: int
    reference_uniform: float
    before: tuple[float, ...]
    after: tuple[float, ...]


@dataclass(frozen=True)
class RewireUpdate:
    network: NetworkSpec
    dropped: int
    added: int
    errors: np.ndarray


@dataclass(frozen=True)
class Trajectory:
    times: np.ndarray
    states: np.ndarray
    event_counts: np.ndarray
    weights: np.ndarray
    clocks: list[dict]
    rewiring: list[dict]
    events: list[EventRecord]


Roster = tuple[np.ndarray, ...]
RewireRule = Callable[[NetworkSpec, np.ndarray, int], RewireUpdate]


def sample_observation_lists(
    network: NetworkSpec, n: int, rng: np.random.Generator
) -> Roster:
    lists = []
    for neighbors in network.observation_neighbors:
        values = sorted(neighbors)
        if len(values) > n:
            values = sorted(rng.choice(values, size=n, replace=False).tolist())
        lists.append(np.asarray(values, dtype=int))
    return tuple(lists)


def make_clock_tape(
    n_nodes: int, boundaries: tuple[float, ...], rng: np.random.Generator
) -> tuple[ClockTape, ...]:
    """Draw a rate-N/2 proposal process and independent marks."""
    tape = []
    for start, end in zip(boundaries, boundaries[1:]):
        count = rng.poisson(n_nodes * (end - start) / 2)
        times = np.sort(rng.uniform(start, end, count))
        tape.append(ClockTape(start, end, times, rng.random((count, 3))))
    return tuple(tape)


def event_rates(network: NetworkSpec, eta: float) -> tuple[float, float]:
    """Aggregate rates for pairs and triads. Reallocate triadic budget if faces vanish."""
    if not 0 <= eta <= 1:
        raise ValueError("eta must be in [0, 1]")
    if not network.edges:
        return 0.0, 0.0
    eta_effective = eta if network.faces else 0.0
    return (1 - eta_effective) * network.n_nodes / 2, eta_effective * network.n_nodes / 3


def support_kernel(distance, h: float):
    return np.maximum(0.0, 1.0 - distance / h)


def candidate_scores(
    group_values: np.ndarray,
    dispersals: np.ndarray,
    params: ModelParams,
    gamma: float,
) -> np.ndarray:
    scores = -params.beta * dispersals
    if len(group_values) == 3 and gamma > 0:
        differences = np.abs(group_values[:, None] - group_values[None, :])
        support = support_kernel(differences, params.h)
        np.fill_diagonal(support, 0.0)
        scores += gamma * support.sum(axis=1)
    return scores


def _dispersal(x: np.ndarray, member: int, roster: np.ndarray, k: int) -> float:
    if not roster.size:
        return 0.0
    distances = np.abs(x[roster] - x[member])
    if k < distances.size:
        distances = np.partition(distances, k - 1)[:k]
    return float(distances.mean())


def _reference_index(scores: np.ndarray, uniform: float) -> int:
    cumulative = np.cumsum(np.exp(scores - scores.max()))
    index = int(np.searchsorted(cumulative, uniform * cumulative[-1], side="right"))
    return min(index, scores.size - 1)


def terminal_weights(n_nodes: int, selections: list[tuple[tuple[int, ...], int]], mu: float):
    """Apply the row-stochastic event updates backwards to the population mean."""
    weights = np.full(n_nodes, 1.0 / n_nodes)
    for members, reference in reversed(selections):
        for member in members:
            if member != reference:
                weights[reference] += mu * weights[member]
                weights[member] *= 1.0 - mu
    return weights


def simulate(
    network: NetworkSpec,
    initial: np.ndarray,
    rosters: Roster,
    tape: tuple[ClockTape, ...],
    checkpoints: tuple[float, ...],
    params: ModelParams,
    *,
    eta: float,
    gamma: float,
    record_events: bool = False,
    rewire: RewireRule | None = None,
    rewire_interval: float | None = None,
) -> Trajectory:
    x = np.asarray(initial, dtype=float).copy()
    if x.shape != (network.n_nodes,) or not np.all(np.isfinite(x) & (x >= 0) & (x <= 1)):
        raise ValueError("Pass one finite initial opinion in [0,1] per node")
    if not isfinite(gamma) or gamma < 0:
        raise ValueError("gamma must be finite and nonnegative")
    if rewire is not None and (rewire_interval is None or rewire_interval <= 0):
        raise ValueError("Rewiring requires a positive interval")

    states = [x.copy()]
    event_counts = [(0, 0)]
    completed_pairs = completed_triads = 0
    next_checkpoint = 1
    selections, events, clock_rows, rewire_rows = [], [], [], []
    current = network
    proposal_rate = network.n_nodes / 2

    for segment, window in enumerate(tape):
        pair_rate, triad_rate = event_rates(current, eta)
        pair_cutoff = pair_rate / proposal_rate
        accept_cutoff = min(1.0, (pair_rate + triad_rate) / proposal_rate)
        clock_rows.append({
            "start": window.start, "end": window.end,
            "edges": len(current.edges), "faces": len(current.faces),
            "pair_rate": pair_rate, "triad_rate": triad_rate,
            "lambda_edge": pair_rate / len(current.edges) if current.edges else 0.0,
            "lambda_face": triad_rate / len(current.faces) if current.faces else 0.0,
            "participant_rate": 2 * pair_rate + 3 * triad_rate,
            "effective_eta": 3 * triad_rate / network.n_nodes,
        })
        for time, (kind_mark, group_mark, reference_mark) in zip(window.times, window.marks):
            if kind_mark >= accept_cutoff:
                continue
            while next_checkpoint < len(checkpoints) and checkpoints[next_checkpoint] < time:
                states.append(x.copy())
                event_counts.append((completed_pairs, completed_triads))
                next_checkpoint += 1

            is_pair = kind_mark < pair_cutoff
            groups = current.edges if is_pair else current.faces
            members = groups[int(group_mark * len(groups))]
            member_ids = list(members)
            before = x[member_ids]
            local = np.array([
                _dispersal(x, member, rosters[member], params.k) for member in members
            ])
            index = _reference_index(candidate_scores(before, local, params, gamma), reference_mark)
            reference = members[index]
            after = before + params.mu * (before[index] - before)
            x[member_ids] = after
            selections.append((members, reference))
            completed_pairs += int(is_pair)
            completed_triads += int(not is_pair)
            if record_events:
                events.append(EventRecord(
                    float(time), members, reference, float(reference_mark),
                    tuple(before.tolist()), tuple(after.tolist()),
                ))

        while next_checkpoint < len(checkpoints) and checkpoints[next_checkpoint] <= window.end:
            states.append(x.copy())
            event_counts.append((completed_pairs, completed_triads))
            next_checkpoint += 1
        if rewire is not None:
            tick = window.end / rewire_interval
            if round(tick) >= 1 and isclose(tick, round(tick), rel_tol=0, abs_tol=1e-9):
                update = rewire(current, x, segment)
                before_edges = len(current.edges)
                before_faces = len(current.faces)
                current = update.network
                stats = graph_summary(current)
                rewire_rows.append({
                    "time": window.end,
                    "arcs_removed": update.dropped,
                    "arcs_added": update.added,
                    "arcs_after": stats["arcs"],
                    "edges_before": before_edges, "edges_after": len(current.edges),
                    "faces_before": before_faces, "faces_after": len(current.faces),
                    "mean_absolute_error": float(update.errors.mean()),
                    "max_degree": stats["max_degree"],
                    "degree_counts": stats["degree_counts"],
                    "components": stats["components"],
                    "isolates": stats["isolates"],
                })

    if next_checkpoint != len(checkpoints):
        raise ValueError("Event tape does not cover all checkpoints")
    weights = terminal_weights(network.n_nodes, selections, params.mu)
    if (
        np.any(weights < 0)
        or not np.isclose(weights.sum(), 1.0, rtol=0, atol=1e-10)
        or not np.isclose(weights @ initial, x.mean(), rtol=0, atol=1e-10)
    ):
        raise RuntimeError("Terminal influence weights do not reconstruct the group mean")
    return Trajectory(
        np.array(checkpoints), np.stack(states), np.asarray(event_counts),
        weights, clock_rows, rewire_rows, events,
    )
