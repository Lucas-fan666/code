"""Initial opinion laws in Table 1 and the matched-group design."""

from math import sqrt

import numpy as np

from .common_utils import FaceTrade

SHAPES = ("uniform", "unimodal", "bimodal", "skewed")
BETA_MEAN = 3.0 / 8.0
BETA_MODE = 1.0 / 3.0
BETA_SD = sqrt(5.0 / 192.0)


def skewed_mode(sigma: float) -> float:
    return 0.5 + sigma * (BETA_MODE - BETA_MEAN) / BETA_SD


def draw_initial(n_nodes: int, shape: str, sigma: float, rng: np.random.Generator) -> np.ndarray:
    if shape == "uniform":
        half_width = sqrt(3.0) * sigma
        if half_width > 0.5:
            raise ValueError("Uniform support exceeds [0, 1] at the requested sigma")
        return 0.5 + rng.uniform(-half_width, half_width, n_nodes)
    if shape == "unimodal":
        half_width = sqrt(1.5) * sigma
        if 2 * half_width > 0.5:
            raise ValueError("Unimodal support exceeds [0, 1] at the requested sigma")
        return 0.5 + rng.uniform(-half_width, half_width, (2, n_nodes)).sum(axis=0)
    if shape == "bimodal":
        half_width = 0.06
        offset = _bimodal_offset(sigma, half_width)
        signs = rng.choice((-1.0, 1.0), n_nodes)
        return 0.5 + offset * signs + rng.uniform(-half_width, half_width, n_nodes)
    if shape == "skewed":
        if sigma * max(BETA_MEAN, 1 - BETA_MEAN) / BETA_SD > 0.5:
            raise ValueError("Skewed support exceeds [0, 1] at the requested sigma")
        return 0.5 + sigma * (rng.beta(3.0, 5.0, n_nodes) - BETA_MEAN) / BETA_SD
    raise ValueError(f"Unknown initial shape: {shape}")


def _bimodal_offset(sigma: float, half_width: float) -> float:
    offset_squared = sigma**2 - half_width**2 / 3.0
    if offset_squared <= half_width**2 or sqrt(offset_squared) + half_width > 0.5:
        raise ValueError("Requested sigma does not yield two separated peaks in [0, 1]")
    return sqrt(offset_squared)


def draw_matched_initial(
    n_nodes: int, trades: tuple[FaceTrade, ...], sigma: float, rng: np.random.Generator
) -> np.ndarray:
    half_width = 0.04
    offset = _bimodal_offset(sigma, half_width)
    in_trade = {node for trade in trades for node in trade.nodes}
    background = sorted(set(range(n_nodes)) - in_trade)
    signs = np.ones(n_nodes)
    if background:
        low_background = rng.permutation(background)[:len(background) // 2]
        signs[low_background] = -1.0
    for trade in trades:
        signs[list(trade.anchor)] = 1.0
        signs[list(trade.other)] = -1.0
    return 0.5 + offset * signs + rng.uniform(-half_width, half_width, n_nodes)


def shuffle_within_trades(
    opinions: np.ndarray, trades: tuple[FaceTrade, ...], rng: np.random.Generator
) -> np.ndarray:
    shuffled = opinions.copy()
    for trade in trades:
        node_ids = list(trade.nodes)
        shuffled[node_ids] = rng.permutation(opinions[node_ids])
    return shuffled
