"""Compiled event updates and adaptive projection for the full simulation batch."""

from dataclasses import dataclass
from math import exp, isclose

import numpy as np
from numba import njit
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components

from .common_utils import NetworkSpec, random_stream
from .dynamics import Trajectory


@dataclass(frozen=True)
class ArrayGraph:
    edges: np.ndarray
    faces: np.ndarray
    arcs: np.ndarray

    @classmethod
    def from_network(cls, graph: NetworkSpec):
        arcs = np.zeros((graph.n_nodes, graph.n_nodes), dtype=bool)
        for i, j in graph.arcs or ():
            arcs[i, j] = True
        return cls(
            np.asarray(graph.edges, dtype=np.int16).reshape(-1, 2),
            np.asarray(graph.faces, dtype=np.int16).reshape(-1, 3),
            arcs,
        )


def roster_matrix(rosters):
    padded = np.full((len(rosters), max(map(len, rosters))), -1, dtype=np.int16)
    for i, roster in enumerate(rosters):
        padded[i, :len(roster)] = roster
    return padded


@njit(cache=True)
def _advance(
    x, rosters, times, marks, edge, face, checkpoints, states, counts,
    history, history_count, proposal_start, state_index, pairs, triads,
    accept_pair, accept_total, k, beta, h, mu, gamma,
):
    local_best = np.empty(k, dtype=np.float64)
    members = np.empty(3, dtype=np.int16)
    old = np.empty(3, dtype=np.float64)
    score = np.empty(3, dtype=np.float64)
    for proposal, time in enumerate(times):
        kind, selector, reference_mark = marks[proposal]
        if kind >= accept_total:
            continue
        while state_index < len(checkpoints) and checkpoints[state_index] < time:
            states[state_index] = x
            counts[state_index, 0] = pairs
            counts[state_index, 1] = triads
            state_index += 1
        if kind < accept_pair:
            group_index = int(selector * len(edge))
            members[0], members[1] = edge[group_index]
            members[2] = -1
            size = 2
            pairs += 1
        else:
            group_index = int(selector * len(face))
            members[:] = face[group_index]
            size = 3
            triads += 1
        for slot in range(size):
            node = members[slot]
            old[slot] = x[node]
            seen = 0
            local_best[:] = np.inf
            for observed in rosters[node]:
                if observed == -1:
                    break
                distance = abs(x[observed] - old[slot])
                for index in range(k):
                    if distance < local_best[index]:
                        for shift in range(k - 1, index, -1):
                            local_best[shift] = local_best[shift - 1]
                        local_best[index] = distance
                        break
                seen += 1
            used = min(seen, k)
            distance_sum = 0.0
            for index in range(used):
                distance_sum += local_best[index]
            score[slot] = -beta * (distance_sum / used if used else 0.0)
        if size == 3 and gamma > 0:
            for slot in range(3):
                support = 0.0
                for other in range(3):
                    if slot != other:
                        support += max(0.0, 1.0 - abs(old[slot] - old[other]) / h)
                score[slot] += gamma * support
        maximum = max(score[0], score[1])
        if size == 3:
            maximum = max(maximum, score[2])
        total = 0.0
        for slot in range(size):
            total += exp(score[slot] - maximum)
            score[slot] = total
        target = total * reference_mark
        selected = 0
        while selected < size - 1 and target >= score[selected]:
            selected += 1
        for slot in range(size):
            x[members[slot]] = old[slot] + mu * (old[selected] - old[slot])
        history[history_count, 0] = proposal_start + proposal
        history[history_count, 1:4] = members
        history[history_count, 4] = members[selected]
        history_count += 1
    return history_count, state_index, pairs, triads


@njit(cache=True)
def _weights(n, history, mu):
    out = np.full(n, 1.0 / n)
    for row in history[::-1]:
        reference = row[4]
        for node in row[1:4]:
            if node >= 0 and node != reference:
                out[reference] += mu * out[node]
                out[node] *= 1.0 - mu
    return out


@njit(cache=True)
def _rewire(arcs, x, priorities, theta, requested):
    errors = np.abs(x - theta)
    n = len(errors)
    cap = min(requested, n - 1)
    updated = np.zeros_like(arcs)
    priority = np.empty(cap)
    indexes = np.empty(cap, dtype=np.int32)
    added = removed = 0
    for i in range(n):
        priority[:] = np.inf
        indexes[:] = -1
        for j in range(n):
            if i == j:
                continue
            if arcs[i, j] and errors[j] <= errors[i]:
                updated[i, j] = True
                continue
            if arcs[i, j]:
                removed += 1
            p = priorities[i, j]
            for s in range(cap):
                if p < priority[s]:
                    for shift in range(cap - 1, s, -1):
                        priority[shift] = priority[shift - 1]
                        indexes[shift] = indexes[shift - 1]
                    priority[s], indexes[s] = p, j
                    break
        for j in indexes:
            if j >= 0 and errors[j] < errors[i]:
                updated[i, j] = True
                added += 1
    return updated, added, removed, errors


@njit(cache=True)
def _triangles(adj, edges, count):
    result = np.empty((count, 3), dtype=np.int16)
    index = 0
    for a, b in edges:
        for c in range(b + 1, len(adj)):
            if adj[a, c] and adj[b, c]:
                if count:
                    result[index, 0] = a
                    result[index, 1] = b
                    result[index, 2] = c
                index += 1
    return result, index


def project(arcs):
    adj = arcs | arcs.T
    edges = np.argwhere(np.triu(adj, 1)).astype(np.int16)
    _, count = _triangles(adj, edges, 0)
    faces, _ = _triangles(adj, edges, count)
    return edges, faces


def simulate_compiled(graph, initial, rosters, tape, checkpoints, params, case, cfg, network_id, task):
    n = len(initial)
    x = initial.copy()
    edges, faces, arcs = graph.edges, graph.faces, graph.arcs
    proposal_rate = n / 2
    points = np.asarray(checkpoints)
    states = np.empty((len(points), n))
    states[0] = x
    counts = np.zeros((len(points), 2), dtype=np.int64)
    history = np.empty((sum(len(w.times) for w in tape), 5), dtype=np.int32)
    clocks, rewiring = [], []
    accepted = pairs = triads = offset = 0
    point = 1
    for epoch, window in enumerate(tape):
        effective_eta = case.eta if len(faces) else 0.0
        pair_rate = (1.0 - effective_eta) * n / 2 if len(edges) else 0.0
        triad_rate = effective_eta * n / 3
        clocks.append({
            "start": window.start, "end": window.end, "edges": len(edges), "faces": len(faces),
            "pair_rate": pair_rate, "triad_rate": triad_rate,
            "lambda_edge": pair_rate / len(edges) if len(edges) else 0.0,
            "lambda_face": triad_rate / len(faces) if len(faces) else 0.0,
            "participant_rate": 2 * pair_rate + 3 * triad_rate,
            "effective_eta": 3 * triad_rate / n,
        })
        accepted, point, pairs, triads = _advance(
            x, rosters, window.times, window.marks, edges, faces, points, states, counts,
            history, accepted, offset, point, pairs, triads, pair_rate / proposal_rate,
            min(1.0, (pair_rate + triad_rate) / proposal_rate), params.k, params.beta,
            params.h, params.mu, case.gamma,
        )
        offset += len(window.times)
        while point < len(points) and points[point] <= window.end:
            states[point], counts[point] = x, (pairs, triads)
            point += 1
        if case.scenario == "adaptive":
            tick = window.end / cfg.rewire_interval
            if round(tick) >= 1 and isclose(tick, round(tick), rel_tol=0, abs_tol=1e-9):
                rng = random_stream(cfg.seed, 40, network_id, task, epoch)
                arcs, added, removed, errors = _rewire(
                    arcs, x, rng.random((n, n)), cfg.rewire_truth, cfg.rewire_candidates,
                )
                old_edges, old_faces = len(edges), len(faces)
                edges, faces = project(arcs)
                degrees = np.bincount(edges.ravel(), minlength=n)
                components = connected_components(csr_matrix(arcs | arcs.T), directed=False, return_labels=False)
                rewiring.append({
                    "time": window.end, "arcs_removed": removed, "arcs_added": added,
                    "arcs_after": int(arcs.sum()), "edges_before": old_edges, "edges_after": len(edges),
                    "faces_before": old_faces, "faces_after": len(faces),
                    "mean_absolute_error": float(errors.mean()), "max_degree": int(degrees.max()),
                    "degree_counts": dict(zip(*[a.tolist() for a in np.unique(degrees, return_counts=True)])),
                    "components": int(components), "isolates": int((degrees == 0).sum()),
                })
    history = history[:accepted].copy()
    weights = _weights(n, history, params.mu)
    if point != len(points) or np.any(weights < 0) or abs(weights.sum() - 1) > 1e-10 or abs(weights @ initial - x.mean()) > 1e-10:
        raise RuntimeError("Event trace failed coverage or influence conservation")
    return Trajectory(points, states, counts, weights, clocks, rewiring, []), history
