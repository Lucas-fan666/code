"""Make publication figures from completed runs or small saved topologies."""

import argparse
from collections import defaultdict
import csv
import gzip
import json
from pathlib import Path
from tempfile import mkdtemp

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection, PolyCollection
import numpy as np

from .analyze_results import Condition, read_run

BLUE = "#315E8A"
RED = "#A33640"
GRAY = "#666666"
SECONDARY = "#C48082"

PANEL_METRICS = (
    ("mean", "Crowd mean", 1),
    ("multi_cluster", "Tasks with multiple clusters (%)", 100),
    ("polarization", "Polarization index", 1),
    ("crowd_mse", "Crowd MSE (×10⁻⁵)", 1e5),
)


def _settings():
    plt.rcParams.update({
        "font.family": "sans-serif", "font.sans-serif": ["Arial", "DejaVu Sans"],
        "font.size": 8.5, "axes.spines.top": False, "axes.spines.right": False,
        "axes.linewidth": 0.7, "figure.facecolor": "white", "savefig.facecolor": "white",
        "pdf.fonttype": 42,
    })


def _output(fig, directory: Path, name: str):
    fig.savefig(directory / f"{name}.pdf", bbox_inches="tight")
    fig.savefig(directory / f"{name}.png", dpi=600, bbox_inches="tight")
    plt.close(fig)


def _style(condition: Condition):
    if condition.eta == 0:
        return GRAY, ":", "Pair events"
    if condition.structure in {"A", "B"}:
        color, line = (BLUE, "--") if condition.structure == "A" else (RED, "-.")
        if condition.gamma == 0:
            color = GRAY
        else:
            line = "-"
        return color, line, f"{condition.structure}, γ={condition.gamma:g}"
    color = GRAY if condition.gamma == 0 else (BLUE if condition.gamma < 2 else RED)
    line = "--" if condition.scenario == "frozen" or condition.gamma == 0 else "-"
    suffix = f", {condition.scenario}" if condition.scenario != "static" else ""
    return color, line, f"γ={condition.gamma:g}{suffix}"


def _csv_rows(path: Path):
    if path.exists():
        with path.open(encoding="utf-8", newline="") as stream:
            yield from csv.DictReader(stream)


def _as_float(value: str) -> float:
    return float(value) if value else np.nan


def _trajectory_panels(run, curves: dict, output: Path, layout_group: tuple[str, str], keys: list[Condition]):
    fig, axes = plt.subplots(2, 2, figsize=(6.85, 4.0), sharex=True)
    legend = {}
    for axis, (metric, ylabel, multiplier) in zip(axes.flat, PANEL_METRICS):
        for key in keys:
            rows = curves[key, metric]
            color, line, name = _style(key)
            if key.eta == 0 and key.scenario == "adaptive":
                line, name = "-.", "Pair events, adaptive"
            if metric == "mean" and key.eta > 0:
                values = run.cases[key].curves["mean"]
                indexes = np.linspace(0, len(values) - 1, min(5, len(values)), dtype=int)
                axis.plot(run.times, values[indexes].T, color=color, lw=0.6, alpha=0.22, zorder=1)
            line_obj, = axis.plot(rows[:, 0], rows[:, 1] * multiplier, color=color, ls=line, lw=2.0)
            legend[name] = line_obj
            if np.isfinite(rows[:, 2:]).any():
                axis.fill_between(rows[:, 0], rows[:, 2] * multiplier, rows[:, 3] * multiplier, color=color, alpha=0.16)
        axis.set_ylabel(ylabel)
        if metric == "multi_cluster":
            axis.set_ylim(-3, 103)
        if metric == "polarization":
            axis.set_ylim(bottom=0)
        axis.set_xlim(run.times[0], run.times[-1])
    for axis in axes[-1]:
        axis.set_xlabel("Time (expected participations per person)")
    fig.legend(list(legend.values()), list(legend), loc="lower center", ncols=3, frameon=False)
    fig.tight_layout(rect=(0, 0.12, 1, 1))
    _output(fig, output, "trajectories_" + "_".join(layout_group))


def _violin_panel(run, keys: list[Condition], output: Path, layout_group: tuple[str, str]):
    samples, labels, colors = [], [], []
    matched = any(key.structure == "B" for key in keys)
    for key in keys:
        if matched:
            if key.structure != "B":
                continue
            base = Condition(key.initial, key.layout, "A", key.scenario, key.eta, key.gamma, key.bandwidth)
            labels.append(f"γ={key.gamma:g}")
        else:
            if key.gamma == 0:
                continue
            base = Condition(key.initial, key.layout, key.structure, key.scenario, key.eta, 0.0, key.bandwidth)
            labels.append(_style(key)[2])
        if base not in run.cases:
            labels.pop()
            continue
        samples.append(1000 * (run.cases[key].terminal["mean"] - run.cases[base].terminal["mean"]))
        colors.append(_style(key)[0])
    if not samples:
        return

    fig, axis = plt.subplots(figsize=(4.2, 2.85))
    for index, (values, color) in enumerate(zip(samples, colors), 1):
        if len(values) > 1 and np.ptp(values) > 1e-12:
            bodies = axis.violinplot(values, positions=[index], showmedians=True, showextrema=False)
            bodies["bodies"][0].set(facecolor=color, edgecolor=color, alpha=0.32)
            bodies["cmedians"].set_color(color)
        else:
            axis.scatter([index], [values[0]], color=color, s=15)
    axis.axhline(0, color=GRAY, ls="--", lw=0.8)
    axis.set_xticks(range(1, len(labels) + 1), labels, rotation=20 if len(labels) > 3 else 0)
    axis.set_ylabel("Crowd mean B − A (×10⁻³)" if matched else "Crowd mean shift vs γ=0 (×10⁻³)")
    fig.tight_layout()
    _output(fig, output, "paired_mean_" + "_".join(layout_group))


def _odds_panel(analysis: Path, output: Path):
    groups = defaultdict(list)
    for row in _csv_rows(analysis / "odds_scan.csv"):
        groups[float(row["gamma"])].append((float(row["third_opinion"]), float(row["log_odds_j_over_i"])))
    if not groups:
        return
    fig, axis = plt.subplots(figsize=(4.2, 2.75))
    axis.axhline(0, color=GRAY, ls=":", lw=0.8)
    for (gamma, rows), color in zip(sorted(groups.items()), (GRAY, BLUE, SECONDARY, RED)):
        values = np.asarray(rows)
        axis.plot(values[:, 0], values[:, 1], lw=1.6, color=color, label=f"γ={gamma:g}")
    axis.set(xlabel="Third participant’s estimate", ylabel="Log odds of j relative to i")
    axis.legend(frameon=False, loc="upper left")
    fig.tight_layout()
    _output(fig, output, "third_person_log_odds")


def _truth_panel(analysis: Path, output: Path, eta: float, bandwidth: float):
    groups = defaultdict(list)
    for row in _csv_rows(analysis / "truth_scan.csv"):
        key = Condition.read(row)
        if key.eta == eta and key.bandwidth == bandwidth:
            groups[key].append(tuple(_as_float(row[name]) for name in ("theta", "estimate", "ci_low", "ci_high")))
    if not groups:
        return
    fig, axis = plt.subplots(figsize=(4.2, 2.75))
    axis.axhline(0, color=GRAY, ls=":", lw=0.8)
    for key, rows in sorted(groups.items()):
        values = np.asarray(rows)
        color, line, name = _style(key)
        axis.plot(values[:, 0], 1e5 * values[:, 1], lw=1.8, ls=line, color=color, label=name)
        if np.isfinite(values[:, 2:]).any():
            axis.fill_between(values[:, 0], 1e5 * values[:, 2], 1e5 * values[:, 3], color=color, alpha=0.16)
    axis.set(xlabel="Scoring truth on the same realized paths", ylabel="Crowd MSE change (×10⁻⁵)")
    axis.legend(frameon=False)
    fig.tight_layout()
    _output(fig, output, "skewed_truth_scan")


def plot_run(analysis: Path, output: Path | None, bandwidth: float | None):
    metadata = json.loads((analysis / "analysis_metadata.json").read_text(encoding="utf-8"))
    if metadata["status"] != "complete":
        raise ValueError("Plotting requires a complete analysis")
    source = Path(metadata["source_run"])
    relative = metadata.get("relative_source_run")
    if relative is not None and (analysis / relative / "run_metadata.json").is_file():
        source = analysis / relative
    run = read_run(source)
    eta = run.config["eta"]
    available = run.config["bandwidths"]
    bandwidth = min(available, key=lambda value: abs(value - 0.025)) if bandwidth is None else bandwidth
    if bandwidth not in available:
        raise ValueError(f"Available bandwidths are {available}")
    plotted = defaultdict(list)
    curves = defaultdict(list)
    for key in sorted(run.cases):
        if key.bandwidth == bandwidth and key.eta in {eta, 0.0}:
            plotted[key.initial, key.layout].append(key)
    selected = {key for keys in plotted.values() for key in keys}
    for row in _csv_rows(analysis / "curves.csv"):
        key = Condition.read(row)
        if key in selected and row["truth"] == "evaluation_truth" and row["metric"] in {m[0] for m in PANEL_METRICS}:
            curves[key, row["metric"]].append(
                tuple(_as_float(row[field]) for field in ("time", "estimate", "ci_low", "ci_high")),
            )
    arrays = {key: np.asarray(values) for key, values in curves.items()}

    _settings()
    if output is None:
        output = Path(mkdtemp(prefix="figures_", dir=analysis))
    else:
        output.mkdir(parents=True, exist_ok=False)
    for group, keys in sorted(plotted.items()):
        _trajectory_panels(run, arrays, output, group, keys)
        _violin_panel(run, keys, output, group)
    _odds_panel(analysis, output)
    _truth_panel(analysis, output, eta, bandwidth)
    return output.resolve()


def plot_graph(path: Path, output: Path):
    with gzip.open(path, "rt", encoding="utf-8") as stream:
        top = json.load(stream)
    if top["nodes"] > 72:
        raise ValueError("Select a small network for the topology preview")
    _settings()
    output.mkdir(parents=True, exist_ok=False)
    faces = [top["faces"]]
    if "alternative_faces" in top:
        faces.append(top["alternative_faces"])
    n = top["nodes"]
    angle = np.pi / 2 + 2 * np.pi * np.arange(n) / n
    xy = np.column_stack((np.cos(angle), np.sin(angle)))
    fig, axes = plt.subplots(1, len(faces), figsize=(3.4 * len(faces), 3.25), squeeze=False)
    for index, (axis, filled) in enumerate(zip(axes[0], faces)):
        if filled:
            axis.add_collection(PolyCollection(xy[np.asarray(filled)], facecolor=(BLUE, RED)[index], alpha=0.15))
        if top["edges"]:
            axis.add_collection(LineCollection(xy[np.asarray(top["edges"])], color="#6F747A", linewidth=0.5, alpha=0.65))
        axis.scatter(xy[:, 0], xy[:, 1], color="#20262D", s=13, zorder=3)
        if n <= 30:
            for label, (x, y) in zip(top["labels"], xy):
                axis.text(1.13 * x, 1.13 * y, str(label), ha="center", va="center", fontsize=7)
        axis.set(xlim=(-1.23, 1.23), ylim=(-1.23, 1.23), aspect="equal")
        axis.axis("off")
        if len(faces) == 2:
            axis.set_title(("Grouping A", "Grouping B")[index])
    fig.tight_layout()
    _output(fig, output, "network_structure")
    return output.resolve()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--analysis", type=Path)
    action.add_argument("--graph", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--bandwidth", type=float)
    args = parser.parse_args()
    try:
        if args.graph:
            print(plot_graph(args.graph, args.output or args.graph.parent / f"{args.graph.name.split('.')[0]}_figure"))
        else:
            print(plot_run(args.analysis, args.output, args.bandwidth))
    except (ValueError, FileNotFoundError, FileExistsError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
