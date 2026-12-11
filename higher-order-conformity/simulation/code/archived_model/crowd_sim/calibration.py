"""Fit support parameters from individual revision or observed reference choices."""

import csv
from dataclasses import asdict, dataclass
import gzip
from math import isfinite
from pathlib import Path

import numpy as np
from scipy.optimize import minimize_scalar
from scipy.special import logsumexp, ndtr

from .common_utils import random_stream
from .dynamics import support_kernel
from .metrics import BlockBootstrap, interval


@dataclass(frozen=True)
class DentonBaseline:
    n: int = 3
    sigma: float = 0.08
    alpha: float = 2.0
    d: float = 0.8
    k: int = 2

    def __post_init__(self):
        if self.n < 2 or self.k < 1:
            raise ValueError("The exposure cap must be at least two and k positive")
        if not all(map(isfinite, (self.sigma, self.alpha, self.d))):
            raise ValueError("Baseline parameters must be finite")
        if self.sigma <= 0 or self.alpha <= 0 or not 0 <= self.d <= 1:
            raise ValueError("Require sigma > 0, alpha > 0, and 0 <= d <= 1")


@dataclass(frozen=True)
class FitOptions:
    gamma_max: float = 8.0
    h_min: float = 0.01
    h_max: float = 0.50
    h_points: int = 21
    bootstrap: int = 200
    test_bootstrap: int = 2000
    seed: int = 20261125

    def __post_init__(self):
        if not isfinite(self.gamma_max) or self.gamma_max <= 0:
            raise ValueError("The gamma upper bound must be finite and positive")
        if not 0 < self.h_min < self.h_max <= 1 or self.h_points < 3:
            raise ValueError("Require 0 < h_min < h_max <= 1 and at least three h values")
        if min(self.bootstrap, self.test_bootstrap, self.seed) < 0:
            raise ValueError("Bootstrap counts and seed must be nonnegative")


@dataclass(frozen=True)
class LikelihoodData:
    opinions: np.ndarray
    base_scores: np.ndarray
    log_observation: np.ndarray
    rounds: np.ndarray
    games: np.ndarray


def _load_rows(path: Path, required: set[str]):
    opener = gzip.open if path.suffix == ".gz" else open
    base = path.with_suffix("") if path.suffix == ".gz" else path
    delimiter = "\t" if base.suffix.lower() in {".tab", ".tsv"} else ","
    with opener(path, "rt", encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, delimiter=delimiter)
        columns = set(reader.fieldnames or [])
        if required - columns:
            raise ValueError(f"Missing columns in {path.name}: {sorted(required - columns)}")
        return list(reader)


def _missing(value: str | None) -> bool:
    return value is None or value.strip().lower() in {"", "na", "n/a", "nan", "none", "null"}


def _number_unit(value: str, field: str) -> float:
    estimate = float(value)
    if not 0 <= estimate <= 1:
        raise ValueError(f"{field} must be in [0,1], got {value!r}")
    return estimate


def _round(value: str) -> int:
    number = float(value)
    if not number.is_integer() or number < 1:
        raise ValueError(f"round_index must be a positive integer, got {value!r}")
    return int(number)


def _pair_distances(opinions: np.ndarray) -> np.ndarray:
    distances = np.abs(opinions[:, :, None] - opinions[:, None, :])
    index = np.arange(opinions.shape[1])
    distances[:, index, index] = np.inf
    return distances


def _denton_scores(opinions: np.ndarray, baseline: DentonBaseline) -> np.ndarray:
    # Linear conformity probabilities from centered k-nearest dispersals.
    dist = np.sort(_pair_distances(opinions), axis=2)[:, :, :min(baseline.k, opinions.shape[1] - 1)].sum(axis=2)
    average = dist.mean(axis=1, keepdims=True)
    upper = dist > average + 1e-9
    lower = dist < average - 1e-9
    zero = lower & (dist <= 1e-9)
    inverse = np.divide(1.0, dist, out=np.zeros_like(dist), where=lower & ~zero)
    preferred = np.where(zero.any(axis=1, keepdims=True), zero, inverse).astype(float)
    disfavored = np.where(upper, dist, 0.0)

    def normalize(values):
        total = values.sum(axis=1, keepdims=True)
        return np.divide(values, total, out=np.zeros_like(values), where=total > 0)

    probability = (1 + baseline.d * (normalize(preferred) - normalize(disfavored))) / opinions.shape[1]
    probability[:, 0] *= baseline.alpha
    with np.errstate(divide="ignore"):
        return np.log(probability)


def _revision_dataset(path: Path, baseline: DentonBaseline) -> tuple[LikelihoodData, dict]:
    alters = [f"alter_{i}" for i in range(1, baseline.n + 1)]
    keys = {"condition", "game_id", "round_index", "player_id", "independent_guess", "revised_guess"}
    rows = _load_rows(path, keys | set(alters))
    indexed = {}
    for row in rows:
        if any(_missing(row[k]) for k in ("condition", "game_id", "round_index", "player_id")):
            raise ValueError("Every DataVerse row needs a condition, game, round and player ID")
        game = row["condition"].strip() + "|" + row["game_id"].strip()
        key = (game, _round(row["round_index"]), row["player_id"].strip())
        if key in indexed:
            raise ValueError(f"Duplicate game-round-player record: {key}")
        indexed[key] = row

    candidate_values, outcomes, rounds, games = [], [], [], []
    skipped = {"other_exposure_count": 0, "missing_estimate_or_exposure": 0}
    included_by_condition = {}
    for (game, round_number, player), row in indexed.items():
        viewed = list(dict.fromkeys(row[k].strip() for k in alters if not _missing(row[k])))
        if len(viewed) != 2 or player in viewed:
            skipped["other_exposure_count"] += 1
            continue
        other_guesses = [
            indexed.get((game, round_number, person), {}).get("independent_guess") for person in viewed
        ]
        guesses = [row["independent_guess"], *other_guesses]
        if any(map(_missing, [*guesses, row["revised_guess"]])):
            skipped["missing_estimate_or_exposure"] += 1
            continue
        candidate_values.append([_number_unit(x, "independent_guess") for x in guesses])
        outcomes.append(_number_unit(row["revised_guess"], "revised_guess"))
        rounds.append(round_number)
        games.append(game)
        label = row["condition"].strip()
        included_by_condition[label] = included_by_condition.get(label, 0) + 1
    if not candidate_values:
        raise ValueError("No focal revisions with two assigned and observed alters could be reconstructed")

    opinions = np.array(candidate_values)
    normalizers = ndtr((1 - opinions) / baseline.sigma) - ndtr(-opinions / baseline.sigma)
    standardized = (np.array(outcomes)[:, None] - opinions) / baseline.sigma
    log_density = -0.5 * standardized**2 - np.log(np.sqrt(2 * np.pi) * baseline.sigma * normalizers)
    data = LikelihoodData(opinions, _denton_scores(opinions, baseline), log_density, np.array(rounds), np.array(games))
    meta = {
        "input_rows": len(rows), "excluded_rows": skipped, "included_by_condition": included_by_condition,
        "observations": "individual revisions with exactly two assigned and observed alters",
        "fixed_parameters": asdict(baseline),
    }
    return data, meta


def _choice_dataset(path: Path, beta: float) -> tuple[LikelihoodData, dict]:
    x_names = [f"x{i}" for i in range(3)]
    d_names = [f"d{i}" for i in range(3)]
    rows = _load_rows(path, {"game_id", "round_index", "reference", *x_names, *d_names})
    if not rows:
        raise ValueError("The triad choices file contains no observations")
    opinions, dispersals, chosen, rounds, games = [], [], [], [], []
    for row in rows:
        opinions.append([_number_unit(row[key], key) for key in x_names])
        dispersals.append([_number_unit(row[key], key) for key in d_names])
        reference = int(row["reference"])
        if reference not in (0, 1, 2) or _missing(row["game_id"]):
            raise ValueError("Each choice needs a game_id and a reference indexed as 0, 1 or 2")
        chosen.append(reference)
        rounds.append(_round(row["round_index"]))
        games.append(row["game_id"].strip())
    log_choice = np.full((len(rows), 3), -np.inf)
    log_choice[np.arange(len(rows)), chosen] = 0.0
    data = LikelihoodData(
        np.array(opinions), -beta * np.array(dispersals), log_choice, np.array(rounds), np.array(games),
    )
    return data, {
        "input_rows": len(rows), "observations": "recorded common references for three-person groups",
        "fixed_parameters": {"beta": beta},
    }


def _fold(data: LikelihoodData, index: np.ndarray) -> LikelihoodData:
    return LikelihoodData(
        data.opinions[index], data.base_scores[index], data.log_observation[index],
        data.rounds[index], data.games[index],
    )


def _log_likelihood(scores: np.ndarray, log_observation: np.ndarray) -> np.ndarray:
    return logsumexp(scores + log_observation, axis=1) - logsumexp(scores, axis=1)


def _fit_grid(
    base: np.ndarray, observed: np.ndarray, features: tuple[np.ndarray, ...],
    hs: np.ndarray, options: FitOptions, row_weights: np.ndarray,
) -> tuple[float, float | None, float]:
    grid = np.linspace(0, options.gamma_max, 9)
    base_value = float(row_weights @ _log_likelihood(base, observed))
    best_gamma, best_h, best_value = 0.0, None, base_value
    for h, support in zip(hs, features):
        if np.all(np.ptp(support, axis=1) <= 1e-12):
            continue

        def objective(gamma):
            return -float(row_weights @ _log_likelihood(base + gamma * support, observed))

        scores = np.array([objective(gamma) for gamma in grid])
        index = int(np.argmin(scores))
        fitted = minimize_scalar(
            objective, bounds=(grid[max(0, index - 1)], grid[min(len(grid) - 1, index + 1)]),
            method="bounded", options={"xatol": 1e-4},
        )
        gamma, value = float(grid[index]), -float(scores[index])
        if fitted.success and -fitted.fun > value:
            gamma, value = fitted.x, -fitted.fun
        if value > best_value + 1e-9:
            best_gamma, best_h, best_value = gamma, float(h), value
    return float(best_gamma), best_h, best_value


def _json_ci(values) -> list[float] | None:
    if not len(values):
        return None
    return np.quantile(values, (0.025, 0.975)).tolist()


def _calibrate(data: LikelihoodData, info: dict, options: FitOptions) -> dict:
    train = _fold(data, data.rounds % 2 == 1)
    test = _fold(data, data.rounds % 2 == 0)
    if not len(train.rounds) or not len(test.rounds):
        raise ValueError("Calibration needs at least one informative observation in both odd and even rounds")

    hs = np.geomspace(options.h_min, options.h_max, options.h_points)
    if options.h_min <= 0.10 <= options.h_max:
        hs = np.unique(np.r_[hs, 0.10])
    distances = _pair_distances(train.opinions)
    features = tuple(support_kernel(distances, h).sum(axis=2) for h in hs)
    gam, h, train_ll = _fit_grid(
        train.base_scores, train.log_observation, features, hs, options, np.ones(len(train.rounds)),
    )
    heldout_scores = test.base_scores
    if h is not None:
        heldout_scores = heldout_scores + gam * support_kernel(_pair_distances(test.opinions), h).sum(axis=2)
    test_baseline = _log_likelihood(test.base_scores, test.log_observation)
    test_fit = _log_likelihood(heldout_scores, test.log_observation)
    test_boot = BlockBootstrap.make(test.games, options.test_bootstrap, random_stream(options.seed, 61))
    gain, test_draws = test_boot.means(test_fit - test_baseline)
    lo, hi = interval(test_draws)

    game_keys, inverse = np.unique(train.games, return_inverse=True)
    gamma_draws, h_draws = [], []
    if len(game_keys) > 1 and options.bootstrap > 0:
        rng = random_stream(options.seed, 60)
        uniforms = np.full(len(game_keys), 1 / len(game_keys))
        for game_weights in rng.multinomial(len(game_keys), uniforms, size=options.bootstrap):
            boot_gamma, boot_h, _ = _fit_grid(
                train.base_scores, train.log_observation, features, hs, options, game_weights[inverse],
            )
            gamma_draws.append(boot_gamma)
            if boot_h is not None:
                h_draws.append(boot_h)
    return {
        **info, "fit_options": asdict(options), "h_grid": hs.tolist(),
        "training_rows": len(train.rounds), "test_rows": len(test.rounds),
        "training_games": len(game_keys), "test_games": len(np.unique(test.games)),
        "gamma_hat": gam, "h_hat": h, "training_log_likelihood": train_ll,
        "gamma_bootstrap_ci": _json_ci(gamma_draws),
        "h_bootstrap_ci_given_positive_gamma": _json_ci(h_draws),
        "h_identified_in_bootstrap_draws": len(h_draws),
        "test_mean_log_likelihood_gamma_0": float(test_baseline.mean()),
        "test_mean_log_likelihood_fitted": float(test_fit.mean()),
        "test_mean_log_likelihood_gain": float(gain),
        "test_gain_game_block_ci": [float(lo), float(hi)] if np.isfinite(lo) else None,
    }


def fit_almaatouq_data(
    data_path: Path,
    fixed_params: DentonBaseline = DentonBaseline(),
    options: FitOptions = FitOptions(),
) -> dict:
    """Estimate a co-exposure effect using the DataVerse individual revision rows."""
    data, info = _revision_dataset(data_path, fixed_params)
    return _calibrate(data, info, options)


def fit_reference_choices(data_path: Path, beta: float = 5.0, options: FitOptions = FitOptions()) -> dict:
    """Fit the paper's exact reference likelihood on recorded triadic choices."""
    if not isfinite(beta) or beta < 0:
        raise ValueError("beta must be finite and nonnegative")
    data, info = _choice_dataset(data_path, beta)
    return _calibrate(data, info, options)
