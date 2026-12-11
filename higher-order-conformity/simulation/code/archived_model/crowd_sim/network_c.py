"""Adaptive observation ties with an undirected discussion projection."""

import numpy as np

from .common_utils import NetworkSpec, make_network, random_stream
from .dynamics import ClockTape, ModelParams, RewireUpdate, Roster, Trajectory, simulate
from .network_b import build_network_B


def build_network_C_init(
    n_nodes: int,
    p: float,
    seed: int | np.random.Generator,
    *,
    edge_mode: str = "undirected",
) -> NetworkSpec:
    base = build_network_B(n_nodes, p, seed, edge_mode=edge_mode)
    arcs = base.arcs
    if arcs is None:
        arcs = (*base.edges, *((j, i) for i, j in base.edges))
    return make_network(n_nodes, base.edges, base.faces, arcs=arcs, is_dynamic=True)


def rewire_step(
    network: NetworkSpec,
    opinions: np.ndarray,
    theta: float,
    n_sample: int,
    rng: np.random.Generator,
) -> RewireUpdate:
    """Make all directed decisions from a single snapshot of current errors."""
    if network.arcs is None or not network.is_dynamic:
        raise ValueError("Pass an adaptive network with directed observation arcs")
    errors = np.abs(opinions - theta)
    arcs = []
    dropped, added = 0, 0
    for i, neighbors in enumerate(network.observation_neighbors):
        retained = {j for j in neighbors if errors[j] <= errors[i]}
        dropped += len(neighbors) - len(retained)
        possible = np.ones(network.n_nodes, dtype=bool)
        possible[i] = False
        possible[list(retained)] = False
        # Draw ranks even for nodes with too few candidates. A shared seed then
        # assigns the same priorities when eligible sets differ between treatments.
        priorities = rng.random(network.n_nodes)
        eligible = np.flatnonzero(possible)
        chosen = eligible[np.argsort(priorities[eligible], kind="stable")[:n_sample]]
        recruited = {int(j) for j in chosen if errors[j] < errors[i]}
        added += len(recruited)
        arcs.extend((i, j) for j in retained | recruited)

    next_graph = make_network(
        network.n_nodes, arcs, arcs=arcs, labels=network.labels, is_dynamic=True,
    )
    return RewireUpdate(next_graph, dropped, added, errors)


def run_adaptive_simulation(
    network: NetworkSpec,
    initial: np.ndarray,
    rosters: Roster,
    tape: tuple[ClockTape, ...],
    checkpoints: tuple[float, ...],
    params: ModelParams,
    *,
    eta: float,
    gamma: float,
    interval: float,
    n_sample: int,
    theta: float,
    seed: int,
    network_id: int,
    task: int,
    record_events: bool,
) -> Trajectory:
    if n_sample < 1 or not 0 <= theta <= 1:
        raise ValueError("Rewiring requires a positive candidate cap and truth in [0,1]")

    def rewire(current, opinions, epoch):
        rng = random_stream(seed, 40, network_id, task, epoch)
        return rewire_step(current, opinions, theta, n_sample, rng)

    return simulate(
        network, initial, rosters, tape, checkpoints, params,
        eta=eta, gamma=gamma, record_events=record_events,
        rewire=rewire, rewire_interval=interval,
    )
