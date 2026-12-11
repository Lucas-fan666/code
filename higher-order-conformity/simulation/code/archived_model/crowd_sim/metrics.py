"""Opinion clusters, influence summaries and uncertainty by independent units."""

from dataclasses import dataclass
from math import isclose, sqrt

import numpy as np
from scipy.ndimage import gaussian_filter1d

from .common_utils import polarization
from .dynamics import Trajectory


@dataclass(frozen=True)
class Cluster:
    members: frozenset[int]
    center: float


def detect_clusters(
    x: np.ndarray,
    bandwidth: float,
    sigma: float,
    bin_width: float = 0.002,
) -> list[Cluster]:
    n_bins = round(1 / bin_width)
    if n_bins < 1 or not isclose(n_bins * bin_width, 1.0):
        raise ValueError("bin_width must divide the unit interval")
    bin_edges = np.linspace(0, 1, n_bins + 1)
    indexes = np.minimum(np.searchsorted(bin_edges, x, side="right") - 1, n_bins - 1)
    counts = np.bincount(indexes, minlength=n_bins)
    density = gaussian_filter1d(counts.astype(float), bandwidth / bin_width, mode="reflect")
    density /= len(x) * bin_width
    threshold = 1.25 / (2 * sqrt(3) * sigma)
    boundaries = np.flatnonzero(np.diff(np.r_[False, density > threshold, False]))
    clusters = []
    for start, end in boundaries.reshape(-1, 2):
        members = np.flatnonzero((indexes >= start) & (indexes < end))
        if len(members) >= 0.10 * len(x):
            clusters.append(Cluster(frozenset(members.tolist()), float(x[members].mean())))
    return clusters


def track_clusters(series: list[list[Cluster]]) -> tuple[list[list[int]], set[int]]:
    previous: list[tuple[int, Cluster]] = []
    assignments = []
    births, appearances = [], []
    for time_index, clusters in enumerate(series):
        matches = []
        for track_id, left in previous:
            for index, right in enumerate(clusters):
                union = len(left.members | right.members)
                jaccard = len(left.members & right.members) / union
                if jaccard >= 0.5:
                    matches.append((-jaccard, track_id, index))

        ids: dict[int, int] = {}
        taken = set()
        for _, track_id, index in sorted(matches):
            if track_id not in taken and index not in ids:
                ids[index] = track_id
                taken.add(track_id)
        for index in range(len(clusters)):
            if index not in ids:
                ids[index] = len(births)
                births.append(time_index)
                appearances.append(0)
            appearances[ids[index]] += 1
        ordered = [ids[i] for i in range(len(clusters))]
        assignments.append(ordered)
        previous = list(zip(ordered, clusters))

    new_ids = {i for i, birth in enumerate(births) if birth > 0 and appearances[i] >= 3}
    return assignments, new_ids


def describe_trajectory(
    traj: Trajectory,
    bandwidth: float,
    sigma: float,
    truth: float,
) -> tuple[list[dict], list[dict], dict]:
    series = [detect_clusters(x, bandwidth, sigma) for x in traj.states]
    assignments, new_ids = track_clusters(series)
    snapshots, cluster_rows = [], []
    for index, (time, x, event_count, clusters) in enumerate(
        zip(traj.times, traj.states, traj.event_counts, series)
    ):
        mean, variance = float(x.mean()), float(x.var())
        crowd_error = (mean - truth) ** 2
        cluster_ids = assignments[index]
        snapshots.append({
            "time": float(time),
            "mean": mean,
            "variance": variance,
            "crowd_sq_error": crowd_error,
            "individual_mse": crowd_error + variance,
            "polarization": polarization(mean, variance),
            "cluster_count": len(clusters),
            "multi_cluster": int(len(clusters) >= 2),
            "cluster_gap": clusters[-1].center - clusters[0].center if len(clusters) >= 2 else None,
            "largest_cluster_share": max((len(c.members) / len(x) for c in clusters), default=0.0),
            "new_cluster_active": int(any(t in new_ids for t in cluster_ids)),
            "pair_events": int(event_count[0]),
            "triad_events": int(event_count[1]),
            "participations_per_node": (2 * int(event_count[0]) + 3 * int(event_count[1])) / len(x),
        })
        for cluster, track_id in zip(clusters, cluster_ids):
            cluster_rows.append({
                "time": float(time),
                "cluster_id": track_id,
                "center": cluster.center,
                "size": len(cluster.members),
                "share": len(cluster.members) / len(x),
                "new_cluster": int(track_id in new_ids),
                "members": " ".join(map(str, sorted(cluster.members))),
            })
    coexistence = sum(
        (traj.times[i] - traj.times[i - 1]) * row["multi_cluster"]
        for i, row in enumerate(snapshots[1:], 1)
    )
    terminal = {
        **snapshots[-1],
        "coexistence_time": float(coexistence),
        "any_new_cluster": int(bool(new_ids)),
        "new_cluster_count": len(new_ids),
    }
    return snapshots, cluster_rows, terminal


def influence_summary(initial: np.ndarray, weights: np.ndarray, trade_nodes: list[int]) -> dict:
    high = initial > 0.5
    low_band, high_band = initial < 0.45, initial > 0.55
    groups = {"low": low_band, "middle": ~(low_band | high_band), "high": high_band}
    result = {
        "initial_mean": float(initial.mean()),
        "high_weight": float(weights[high].sum()),
        "high_weight_imbalance": float(abs(weights[high].sum() - 0.5)),
        "trade_node_weight": None,
        "trade_high_share": None,
    }
    if trade_nodes:
        total = float(weights[trade_nodes].sum())
        result["trade_node_weight"] = total
        result["trade_high_share"] = float(weights[trade_nodes] @ high[trade_nodes] / total)
    for band, mask in groups.items():
        result[f"band_weight_{band}"] = float(weights[mask].sum())
        result[f"band_contribution_{band}"] = float(weights[mask] @ (initial[mask] - 0.5))
    return result


def half_life(times: np.ndarray, proportions: np.ndarray) -> float | None:
    reach = np.flatnonzero(proportions <= 0.5)
    if not len(reach):
        return None
    right = int(reach[0])
    if right == 0:
        return float(times[0])
    left = right - 1
    fraction = (proportions[left] - 0.5) / (proportions[left] - proportions[right])
    return float(times[left] + fraction * (times[right] - times[left]))


@dataclass(frozen=True)
class BlockBootstrap:
    """Resample independent groups and preserve all rows in each drawn group."""

    blocks: tuple[np.ndarray, ...]
    counts: np.ndarray
    draws: np.ndarray

    @classmethod
    def make(cls, ids: np.ndarray, replicates: int, rng: np.random.Generator):
        identities = np.unique(ids)
        blocks = tuple(np.flatnonzero(ids == identity) for identity in identities)
        counts = np.array([len(block) for block in blocks])
        draw_count = replicates if len(blocks) > 1 else 0
        draws = rng.multinomial(len(blocks), np.full(len(blocks), 1 / len(blocks)), size=draw_count)
        return cls(blocks, counts, draws)

    def means(self, values: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        totals = np.stack([np.sum(values[block], axis=0) for block in self.blocks])
        point = totals.sum(axis=0) / self.counts.sum()
        flat = totals.reshape(len(self.blocks), -1)
        sampled = (self.draws @ flat) / (self.draws @ self.counts)[:, None]
        return point, sampled.reshape((len(self.draws), *point.shape))


def interval(samples: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    if not len(samples):
        missing = np.full(samples.shape[1:], np.nan)
        return missing, missing
    low, high = np.quantile(samples, (0.025, 0.975), axis=0)
    return low, high
