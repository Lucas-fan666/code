"""Analyze completed runs with paired contrasts and network-block uncertainty."""

import argparse
import csv
from dataclasses import asdict, dataclass, replace
import json
from os.path import relpath
from pathlib import Path
from tempfile import mkdtemp

import numpy as np

from .common_utils import random_stream, time_grid
from .dynamics import support_kernel
from .initial_conditions import skewed_mode
from .metrics import BlockBootstrap, half_life, interval


@dataclass(frozen=True, order=True)
class Condition:
    initial: str
    layout: str
    structure: str
    scenario: str
    eta: float
    gamma: float
    bandwidth: float

    @classmethod
    def read(cls, row: dict):
        return cls(
            row["initial"], row["layout"], row["structure"], row["scenario"],
            float(row["eta"]), float(row["gamma"]), float(row["bandwidth"]),
        )


@dataclass
class CaseData:
    terminal: dict[str, np.ndarray]
    curves: dict[str, np.ndarray]


@dataclass(frozen=True)
class Run:
    config: dict
    times: np.ndarray
    cases: dict[Condition, CaseData]
    path: Path

    @property
    def n_rows(self):
        return self.config["networks"] * self.config["tasks"]


@dataclass(frozen=True)
class Contrast:
    label: str
    terms: tuple[tuple[Condition, int], ...]


CURVE_FIELDS = (
    "mean", "variance", "polarization", "multi_cluster", "cluster_count",
    "largest_cluster_share", "cluster_gap", "new_cluster_active",
)
TERMINAL_FIELDS = (
    "initial_mean", "mean", "variance", "polarization", "coexistence_time", "any_new_cluster",
    "high_weight", "high_weight_imbalance", "trade_node_weight", "trade_high_share",
    "band_weight_low", "band_weight_middle", "band_weight_high",
    "band_contribution_low", "band_contribution_middle", "band_contribution_high",
)


def read_run(path: Path) -> Run:
    metadata = json.loads((path / "run_metadata.json").read_text(encoding="utf-8"))
    if metadata["status"] != "complete":
        raise ValueError("Analysis requires a complete run")
    cfg = metadata["config"]
    times = time_grid(cfg["duration"], cfg["checkpoint_step"])
    time_index = {time: index for index, time in enumerate(times)}
    size = cfg["networks"] * cfg["tasks"]
    cases = {}
    for condition in metadata["conditions"]:
        for bandwidth in cfg["bandwidths"]:
            key = Condition.read({**condition, "bandwidth": bandwidth})
            cases[key] = CaseData(
                {name: np.full(size, np.nan) for name in TERMINAL_FIELDS},
                {name: np.full((size, len(times)), np.nan) for name in CURVE_FIELDS},
            )

    def load_table(name: str, trajectory: bool):
        with (path / name).open(encoding="utf-8", newline="") as stream:
            for row in csv.DictReader(stream):
                category = cases[Condition.read(row)]
                network_id, task_id = int(row["network_id"]), int(row["task_id"])
                if not (0 <= network_id < cfg["networks"] and 0 <= task_id < cfg["tasks"]):
                    raise ValueError(f"Unexpected network or task index in {name}")
                task_index = network_id * cfg["tasks"] + task_id
                fields = category.curves if trajectory else category.terminal
                index = (task_index, time_index[float(row["time"])]) if trajectory else task_index
                if np.isfinite(fields["mean"][index]):
                    raise ValueError(f"Duplicate observation at {index} in {name}")
                for field, values in fields.items():
                    if row[field] != "":
                        values[index] = float(row[field])

    load_table("terminal.csv", False)
    load_table("checkpoints.csv", True)
    for condition, sample in cases.items():
        if not np.isfinite(sample.terminal["mean"]).all() or not np.isfinite(sample.curves["mean"]).all():
            raise ValueError(f"Incomplete observations for {condition}")
    return Run(cfg, np.array(times), cases, path)


def _bootstrap(run: Run, replicates: int, seed: int) -> tuple[BlockBootstrap, str]:
    cfg = run.config
    if cfg["network"] == "g":
        ids = np.arange(run.n_rows)
        scope = "tasks_given_observed_topology"
    else:
        ids = np.repeat(np.arange(cfg["networks"]), cfg["tasks"])
        scope = "independent_networks"
    return BlockBootstrap.make(ids, replicates, random_stream(seed, 80)), scope


def _fields(point, low, high) -> dict:
    return {
        name: float(value) if value is not None and np.isfinite(value) else None
        for name, value in (("estimate", point), ("ci_low", low), ("ci_high", high))
    }


def _reduce(bootstrap: BlockBootstrap, observations: np.ndarray) -> tuple:
    point, samples = bootstrap.means(observations)
    return point, *interval(samples)


def _truths(run: Run, condition: Condition) -> tuple[tuple[str, float], ...]:
    evaluation = ("evaluation_truth", run.config["theta"])
    if condition.initial == "skewed":
        return evaluation, ("initial_mode", skewed_mode(run.config["initial_sd"]))
    return (evaluation,)


def _ratio(numerator, denominator):
    return np.divide(numerator, denominator, out=np.full_like(numerator, np.nan), where=denominator != 0)


def _curve_metrics(data: CaseData, theta: float) -> dict[str, np.ndarray]:
    mean = data.curves["mean"]
    loss = (mean - theta) ** 2
    return {
        **data.curves, "crowd_mse": loss, "individual_mse": loss + data.curves["variance"],
    }


def _score_components(moments: np.ndarray, truth: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    mean, second = moments[..., 0], moments[..., 1]
    variance = np.maximum(0.0, second - mean**2)
    bias_squared = (mean - truth) ** 2
    return bias_squared + variance, bias_squared, variance


def _condition_summary(run: Run, boot: BlockBootstrap, scope: str, condition: Condition, rows: CaseData):
    prefix = {**asdict(condition), "bootstrap_scope": scope}
    terminal_fields = {key: values for key, values in rows.terminal.items() if np.isfinite(values).all()}
    point, draws = boot.means(np.column_stack(list(terminal_fields.values())))
    low, high = interval(draws)
    general = [
        {**prefix, "truth": "all", "theta": None, "metric": name, **_fields(point[i], low[i], high[i])}
        for i, name in enumerate(terminal_fields)
    ]
    mean = rows.terminal["mean"]
    point, draws = boot.means(np.column_stack((mean, mean**2, rows.terminal["variance"])))
    for label, theta in _truths(run, condition):
        metric_names = ("crowd_mse", "bias_squared", "between_task_variance", "individual_mse")
        components = _score_components(point, theta)
        component_draws = _score_components(draws, theta)
        points = (*components, components[0] + point[2])
        samples = (*component_draws, component_draws[0] + draws[:, 2])
        for name, value, resampled in zip(metric_names, points, samples):
            general.append({
                **prefix, "truth": label, "theta": theta, "metric": name,
                **_fields(value, *interval(resampled)),
            })
    mean_rate, draws = boot.means(rows.curves["multi_cluster"])
    midpoint = half_life(run.times, mean_rate)
    bounded = [half_life(run.times, row) for row in draws]
    ci = interval(np.asarray(bounded, dtype=float)) if all(t is not None for t in bounded) else (None, None)
    general.append({
        **prefix, "truth": "all", "theta": None, "metric": "multi_cluster_half_life",
        **_fields(midpoint, *ci),
    })
    return general


def _iter_curves(run: Run, boot: BlockBootstrap, scope: str):
    for condition, data in sorted(run.cases.items()):
        for label, theta in _truths(run, condition):
            all_curves = _curve_metrics(data, theta)
            if label != "evaluation_truth":
                all_curves = {key: all_curves[key] for key in ("crowd_mse", "individual_mse")}
            for metric, values in all_curves.items():
                if metric == "cluster_gap":
                    indicators = np.isfinite(values)
                    point, draws = boot.means(np.stack((np.where(indicators, values, 0.0), indicators), axis=-1))
                    estimates = _ratio(point[:, 0], point[:, 1])
                    quotients = _ratio(draws[:, :, 0], draws[:, :, 1])
                    lows, highs = interval(quotients)
                else:
                    estimates, lows, highs = _reduce(boot, values)
                for time, estimate, low, high in zip(run.times, estimates, lows, highs):
                    yield {
                        **asdict(condition), "truth": label, "theta": theta, "time": float(time),
                        "metric": metric, "bootstrap_scope": scope, **_fields(estimate, low, high),
                    }


def planned_contrasts(cases: dict[Condition, CaseData]):
    for target in sorted(cases):
        if target.gamma > 0:
            base = replace(target, gamma=0.0)
            if base in cases:
                yield Contrast("gamma", ((base, -1), (target, 1)))
        if target.structure == "B":
            base = replace(target, structure="A")
            yield Contrast("grouping_B_minus_A", ((base, -1), (target, 1)))
            base_0, target_0 = replace(base, gamma=0.0), replace(target, gamma=0.0)
            if target.gamma > 0 and base_0 in cases and target_0 in cases:
                yield Contrast("gamma_by_grouping", ((base, -1), (base_0, 1), (target_0, -1), (target, 1)))
        if target.scenario == "adaptive":
            base = replace(target, scenario="frozen")
            yield Contrast("adaptive_minus_frozen", ((base, -1), (target, 1)))
            base_0, target_0 = replace(base, gamma=0.0), replace(target, gamma=0.0)
            if target.gamma > 0 and base_0 in cases and target_0 in cases:
                yield Contrast("gamma_by_adaptation", ((base, -1), (base_0, 1), (target_0, -1), (target, 1)))
        if target.gamma == 0 and target.eta > 0:
            base = replace(target, eta=0.0, structure="shared")
            if base in cases:
                yield Contrast("triadic_exposure_minus_pairs", ((base, -1), (target, 1)))


def _contrast_prefix(contrast: Contrast, scope: str) -> dict:
    return {
        **asdict(contrast.terms[-1][0]), "contrast": contrast.label, "bootstrap_scope": scope,
        "reference": json.dumps(asdict(contrast.terms[0][0]), ensure_ascii=False, sort_keys=True),
    }


def _contrast_summary(run: Run, boot: BlockBootstrap, scope: str, contrast: Contrast):
    key = contrast.terms[-1][0]
    prefix = _contrast_prefix(contrast, scope)
    terms = [(run.cases[condition], sign) for condition, sign in contrast.terms]
    fields = tuple(field for field in TERMINAL_FIELDS if field != "initial_mean")
    for name in fields:
        values = [data.terminal[name] for data, _ in terms]
        if all(np.isfinite(value).all() for value in values):
            differences = sum(value * sign for value, (_, sign) in zip(values, terms))
            yield {
                **prefix, "truth": "all", "theta": None, "metric": name,
                **_fields(*_reduce(boot, differences)),
            }

    moment_values = []
    for data, _ in terms:
        means = data.terminal["mean"]
        moment_values.append(np.column_stack((means, means**2, data.terminal["variance"])))
    points, draws = boot.means(np.stack(moment_values, axis=1))
    signs = np.array([sign for _, sign in terms])
    for label, theta in _truths(run, key):
        point_parts = _score_components(points, theta)
        draw_parts = _score_components(draws, theta)
        point_combined = (*point_parts, point_parts[0] + points[:, 2])
        draw_combined = (*draw_parts, draw_parts[0] + draws[:, :, 2])
        metrics = ("crowd_mse", "bias_squared", "between_task_variance", "individual_mse")
        for name, point, sample in zip(metrics, point_combined, draw_combined):
            yield {
                **prefix, "truth": label, "theta": theta, "metric": name,
                **_fields(point @ signs, *interval(sample @ signs)),
            }
        if len(terms) == 2:
            reference = float(point_parts[0][0])
            if reference > 0:
                relative = 100 * (point_parts[0][1] - reference) / reference
                samples = 100 * _ratio(draw_parts[0][:, 1] - draw_parts[0][:, 0], draw_parts[0][:, 0])
                yield {
                    **prefix, "truth": label, "theta": theta, "metric": "relative_crowd_mse_pct",
                    **_fields(relative, *interval(samples)),
                }


def _iter_paired_curves(run: Run, boot: BlockBootstrap, scope: str, contrasts: list[Contrast]):
    for contrast in contrasts:
        target = contrast.terms[-1][0]
        prefix = _contrast_prefix(contrast, scope)
        for label, theta in _truths(run, target):
            metrics = ("crowd_mse", "individual_mse")
            if label == "evaluation_truth":
                metrics += ("mean", "polarization", "multi_cluster")
            values = [(_curve_metrics(run.cases[key], theta), sign) for key, sign in contrast.terms]
            for metric in metrics:
                differences = sum(series[metric] * sign for series, sign in values)
                estimates, lows, highs = _reduce(boot, differences)
                for time, estimate, low, high in zip(run.times, estimates, lows, highs):
                    yield {
                        **prefix, "truth": label, "theta": theta, "time": float(time), "metric": metric,
                        **_fields(estimate, low, high),
                    }


def _iter_truth_scan(run: Run, boot: BlockBootstrap, scope: str, contrasts: list[Contrast]):
    truth = np.unique(np.r_[np.linspace(0.46, 0.52, 121), skewed_mode(run.config["initial_sd"])])
    for contrast in contrasts:
        key = contrast.terms[-1][0]
        if key.initial != "skewed" or contrast.label != "gamma":
            continue
        base, effect = [run.cases[case].terminal["mean"] for case, _ in contrast.terms]
        values = np.column_stack((effect**2 - base**2, effect - base))
        point, draws = boot.means(values)
        critical = point[0] / (2 * point[1]) if abs(point[1]) > 1e-12 else None
        for theta in truth:
            estimate = point[0] - 2 * theta * point[1]
            low, high = interval(draws[:, 0] - 2 * theta * draws[:, 1])
            yield {
                **asdict(key), "theta": float(theta), "crossing_theta": critical,
                "bootstrap_scope": scope, **_fields(estimate, low, high),
            }


def _iter_odds_scan(run: Run):
    beta, h = (run.config["model"][key] for key in ("beta", "h"))
    for third in np.linspace(0, 1, 201):
        support_diff = support_kernel(abs(0.7 - third), h) - support_kernel(abs(0.4 - third), h)
        for gamma in (0.0, 0.5, 1.0, 2.0):
            log_odds = -beta * (0.10 - 0.02) + gamma * support_diff
            yield {
                "third_opinion": float(third), "gamma": gamma, "log_odds_j_over_i": float(log_odds),
                "beta": beta, "h": h,
            }


def _iter_network_comparison(run: Run, reference: Run, boot: BlockBootstrap, scope: str):
    required = ("seed", "n_nodes", "networks", "tasks", "initial_sd", "duration", "checkpoint_step", "theta", "model")
    different = [name for name in required if run.config[name] != reference.config[name]]
    if different:
        raise ValueError(f"Cannot pair runs with different settings: {different}")
    if {run.config["network"], reference.config["network"]} != {"b", "d"}:
        raise ValueError("This comparison is defined for the static B and D experiments")
    count = 0
    for key in sorted(run.cases.keys() & reference.cases.keys()):
        base = replace(key, gamma=0.0)
        if key.gamma <= 0 or base not in run.cases or base not in reference.cases:
            continue
        right, left = run.cases[key].terminal, reference.cases[key].terminal
        right0, left0 = run.cases[base].terminal, reference.cases[base].terminal
        if not np.array_equal(right["initial_mean"], left["initial_mean"]):
            raise ValueError("The two runs do not share aligned initial-opinion tasks")
        for name in ("mean", "coexistence_time", "polarization", "high_weight"):
            delta = (right[name] - right0[name]) - (left[name] - left0[name])
            yield {
                **asdict(key), "run": run.config["name"], "reference_run": reference.config["name"],
                "metric": name, "truth": "all", "theta": None, "bootstrap_scope": scope,
                **_fields(*_reduce(boot, delta)),
            }
        for label, theta in _truths(run, key):
            loss = (right["mean"] - theta)**2 - (right0["mean"] - theta)**2
            loss_ref = (left["mean"] - theta)**2 - (left0["mean"] - theta)**2
            yield {
                **asdict(key), "run": run.config["name"], "reference_run": reference.config["name"],
                "metric": "crowd_mse", "truth": label, "theta": theta, "bootstrap_scope": scope,
                **_fields(*_reduce(boot, loss - loss_ref)),
            }
        count += 1
    if count == 0:
        raise ValueError("No common B/D gamma contrasts; check profiles, eta and bandwidth")


def _write_csv(path: Path, rows) -> None:
    iterator = iter(rows)
    first = next(iterator, None)
    if first is None:
        return
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(first))
        writer.writeheader()
        writer.writerow(first)
        writer.writerows(iterator)


def analyze(
    path: Path, replicates: int, seed: int, compare_to: Path | None = None, output: Path | None = None,
) -> Path:
    if replicates < 0 or seed < 0:
        raise ValueError("Bootstrap replicates and seed must be nonnegative")
    run = read_run(path)
    boot, scope = _bootstrap(run, replicates, seed)
    contrasts = list(planned_contrasts(run.cases))
    reference = read_run(compare_to) if compare_to else None
    comparisons = list(_iter_network_comparison(run, reference, boot, scope)) if reference is not None else []
    if output is None:
        output = Path(mkdtemp(prefix="analysis_", dir=path))
    else:
        output.mkdir(parents=True, exist_ok=False)
    try:
        relative_source = relpath(path.resolve(), output.resolve())
    except ValueError:
        relative_source = None
    metadata = {
        "status": "running", "source_run": str(path.resolve()),
        "relative_source_run": relative_source,
        "comparison_run": str(compare_to.resolve()) if compare_to else None,
        "bootstrap_requested": replicates, "bootstrap_effective": len(boot.draws),
        "bootstrap_scope": scope, "seed": seed,
    }
    meta_path = output / "analysis_metadata.json"
    meta_path.write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    _write_csv(output / "condition_summary.csv", (
        row for condition, data in sorted(run.cases.items())
        for row in _condition_summary(run, boot, scope, condition, data)
    ))
    _write_csv(output / "curves.csv", _iter_curves(run, boot, scope))
    _write_csv(output / "paired_effects.csv", (
        row for contrast in contrasts for row in _contrast_summary(run, boot, scope, contrast)
    ))
    _write_csv(output / "paired_curves.csv", _iter_paired_curves(run, boot, scope, contrasts))
    _write_csv(output / "truth_scan.csv", _iter_truth_scan(run, boot, scope, contrasts))
    _write_csv(output / "odds_scan.csv", _iter_odds_scan(run))
    _write_csv(output / "cross_network_effects.csv", comparisons)
    metadata["status"] = "complete"
    meta_path.write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    return output.resolve()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--compare-to", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--bootstrap", type=int, default=4000)
    parser.add_argument("--seed", type=int, default=20261127)
    args = parser.parse_args()
    try:
        print(analyze(args.run, args.bootstrap, args.seed, args.compare_to, args.output))
    except (ValueError, FileNotFoundError, FileExistsError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
