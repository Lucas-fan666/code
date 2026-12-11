"""Run a selected experiment and export reproducible observations."""

import argparse
from contextlib import ExitStack
import csv
from dataclasses import asdict, dataclass
import gzip
import hashlib
import json
from pathlib import Path
import sys
from tempfile import mkdtemp

import numpy as np
import scipy
from tqdm import tqdm

from . import __version__
from .common_utils import FaceTrade, NetworkSpec, graph_summary, random_stream, time_grid
from .config import DEFAULT_CONFIG_PATH, Experiment, load_experiment
from .dynamics import make_clock_tape, sample_observation_lists, simulate
from .initial_conditions import SHAPES, draw_initial, draw_matched_initial, shuffle_within_trades
from .metrics import describe_trajectory, influence_summary
from .network_b import build_network_B
from .network_c import build_network_C_init, run_adaptive_simulation
from .network_d import build_network_D, build_network_D_matched
from .network_g import ContactGraph, build_network_G_from_sociopatterns, match_observed_faces


@dataclass(frozen=True)
class Case:
    initial: str
    layout: str
    structure: str
    scenario: str
    eta: float
    gamma: float


@dataclass(frozen=True)
class Graphs:
    primary: NetworkSpec
    alternative: NetworkSpec | None = None
    trades: tuple[FaceTrade, ...] = ()


def planned_cases(cfg: Experiment) -> list[Case]:
    matched = cfg.topology == "matched"
    shapes = ("matched",) if matched else cfg.initial_shapes
    layouts = ("aligned", "shuffled") if matched else ("standard",)
    scenarios = ("frozen", "adaptive") if cfg.network == "c" else ("static",)
    structures = ("A", "B") if matched else ("shared",)
    cases = []
    for shape in shapes:
        etas = (cfg.eta, *cfg.flat_extra_etas) if shape == "uniform" else (cfg.eta,)
        for layout in layouts:
            for scenario in scenarios:
                for eta in etas:
                    if eta == 0:
                        cases.append(Case(shape, layout, "shared", scenario, 0.0, 0.0))
                    else:
                        cases.extend(
                            Case(shape, layout, structure, scenario, eta, gamma)
                            for structure in structures for gamma in cfg.gammas
                        )
                if cfg.pure_edges and cfg.eta != 0:
                    cases.append(Case(shape, layout, "shared", scenario, 0.0, 0.0))
    return cases


def build_graphs(cfg: Experiment, network_id: int, contacts: ContactGraph | None) -> Graphs:
    rng = random_stream(cfg.seed, 10, network_id)
    if cfg.network == "b":
        return Graphs(build_network_B(cfg.n_nodes, cfg.resolved_p, rng, edge_mode=cfg.edge_mode))
    if cfg.network == "c":
        return Graphs(build_network_C_init(cfg.n_nodes, cfg.resolved_p, rng, edge_mode=cfg.edge_mode))
    if cfg.network == "d":
        if cfg.topology == "ring":
            return Graphs(build_network_D(cfg.n_nodes, rng))
        pair = build_network_D_matched(cfg.n_nodes, rng)
    else:
        if contacts is None:
            raise ValueError("Pass a SocioPatterns contact list for network G")
        if cfg.topology == "contacts":
            return Graphs(contacts.network)
        pair = match_observed_faces(
            contacts.network, rng, max_trades=cfg.max_trades, candidate_budget=cfg.trade_budget,
        )
    return Graphs(pair.first, pair.second, pair.trades)


def task_initials(
    cfg: Experiment, graphs: Graphs, network_id: int, task: int,
) -> dict[tuple[str, str], np.ndarray]:
    size = graphs.primary.n_nodes
    if cfg.topology == "matched":
        rng = random_stream(cfg.seed, 20, network_id, task, len(SHAPES))
        aligned = draw_matched_initial(size, graphs.trades, cfg.initial_sd, rng)
        return {
            ("matched", "aligned"): aligned,
            ("matched", "shuffled"): shuffle_within_trades(
                aligned, graphs.trades, random_stream(cfg.seed, 21, network_id, task),
            ),
        }
    return {
        (shape, "standard"): draw_initial(
            size, shape, cfg.initial_sd, random_stream(cfg.seed, 20, network_id, task, SHAPES.index(shape))
        )
        for shape in cfg.initial_shapes
    }


class ResultTables:
    def __init__(self, directory: Path, stack: ExitStack):
        self.directory = directory
        self.stack = stack
        self.writers: dict[str, csv.DictWriter] = {}

    def write(self, name: str, row: dict) -> None:
        if name not in self.writers:
            path = self.directory / name
            if path.suffix == ".gz":
                stream = gzip.open(path, "wt", encoding="utf-8", newline="", compresslevel=3)
            else:
                stream = path.open("w", encoding="utf-8", newline="")
            writer = csv.DictWriter(self.stack.enter_context(stream), fieldnames=list(row))
            writer.writeheader()
            self.writers[name] = writer
        self.writers[name].writerow(row)


def _write_graph(path: Path, graphs: Graphs) -> dict:
    net = graphs.primary
    summary = {"primary": graph_summary(net), "trades": len(graphs.trades)}
    payload = {
        "nodes": net.n_nodes,
        "labels": net.labels,
        "edges": net.edges,
        "faces": net.faces,
        "arcs": net.arcs,
        "trades": [asdict(trade) for trade in graphs.trades],
    }
    if graphs.alternative is not None:
        payload["alternative_faces"] = graphs.alternative.faces
        summary["alternative"] = graph_summary(graphs.alternative)
        summary["face_count_replaced"] = 4 * len(graphs.trades)
        summary["fraction_nodes_in_trades"] = 6 * len(graphs.trades) / net.n_nodes
    with gzip.open(path, "wt", encoding="utf-8", compresslevel=3) as stream:
        json.dump(payload, stream, separators=(",", ":"))
    return summary


def _write_trajectory(tables, tag, cfg, traj, initial, trade_nodes):
    influence = influence_summary(initial, traj.weights, trade_nodes)
    for bandwidth in cfg.bandwidths:
        info = {**tag, "bandwidth": bandwidth, "theta": cfg.theta}
        series, clusters, terminal = describe_trajectory(traj, bandwidth, cfg.initial_sd, cfg.theta)
        for row in series:
            tables.write("checkpoints.csv", {**info, **row})
        for row in clusters:
            tables.write("clusters.csv.gz", {**info, **row})
        tables.write("terminal.csv", {**info, **terminal, **influence})
    for node, weight in enumerate(traj.weights):
        tables.write("weights.csv.gz", {
            **tag, "node": node, "initial_opinion": initial[node],
            "terminal_opinion": traj.states[-1, node], "weight": weight,
        })
    for event_index, event in enumerate(traj.events):
        tables.write("events.csv.gz", {
            **tag, "event": event_index, "time": event.time,
            "members": " ".join(map(str, event.members)),
            "reference": event.reference, "reference_uniform": event.reference_uniform,
            "before": " ".join(map(str, event.before)), "after": " ".join(map(str, event.after)),
        })
    for row in traj.clocks:
        tables.write("clocks.csv", {**tag, **row})
    for row in traj.rewiring:
        tables.write("rewiring.csv", {**tag, **row})


def _save_metadata(path: Path, metadata: dict) -> None:
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(metadata, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    temporary.replace(path)


def _code_sha256() -> str:
    digest = hashlib.sha256()
    for path in sorted(Path(__file__).resolve().parent.glob("*.py")):
        digest.update(path.name.encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()


def _contact_metadata(contact_path, contacts, start, end):
    if contacts is None:
        return None
    with contact_path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    return {
        "file": contact_path.name, "sha256": digest, "start": start, "end": end,
        "effective_nodes": contacts.network.n_nodes,
        "contact_bins": contacts.n_contact_bins,
        "first_timestamp": contacts.first_timestamp,
        "last_timestamp": contacts.last_timestamp,
        "distinct_synchronous_cliques": contacts.n_synchronous_faces,
        "faces_after_min_face_bins": contacts.n_faces_after_min_bins,
    }


def run_experiment(
    cfg: Experiment,
    output: Path,
    *,
    contact_path: Path | None = None,
    start: int | None = None,
    end: int | None = None,
    quiet: bool = False,
) -> Path:
    contacts = None
    if cfg.network == "g":
        if contact_path is None:
            raise ValueError("Network G requires --contacts")
        contacts = build_network_G_from_sociopatterns(
            contact_path, start=start, end=end,
            min_edge_bins=cfg.min_edge_bins, min_face_bins=cfg.min_face_bins,
        )
    checkpoints = time_grid(cfg.duration, cfg.checkpoint_step)
    windows = time_grid(cfg.duration, cfg.rewire_interval) if cfg.network == "c" else (0.0, cfg.duration)
    cases = planned_cases(cfg)
    data_source = _contact_metadata(contact_path, contacts, start, end)
    output_root = output / f"network_{cfg.network}"
    output_root.mkdir(parents=True, exist_ok=True)
    result_path = Path(mkdtemp(prefix=f"{cfg.name}_seed{cfg.seed}_", dir=output_root))
    meta_path = result_path / "run_metadata.json"
    metadata = {
        "status": "running", "config": asdict(cfg), "resolved_p": cfg.resolved_p,
        "expected_projected_degree": None, "data_source": data_source,
        "versions": {
            "code": __version__, "source_sha256": _code_sha256(),
            "python": sys.version.split()[0], "numpy": np.__version__, "scipy": scipy.__version__,
        },
        "conditions": [asdict(case) for case in cases],
        "planned_trajectories": cfg.networks * cfg.tasks * len(cases),
        "graphs": [],
    }
    if cfg.resolved_p is not None:
        p = cfg.resolved_p
        q = 2 * p - p**2 if cfg.edge_mode == "directed" else p
        metadata["expected_projected_degree"] = q * (cfg.n_nodes - 1)
    _save_metadata(meta_path, metadata)

    try:
        with ExitStack() as stack:
            tables = ResultTables(result_path, stack)
            progress = stack.enter_context(tqdm(total=cfg.networks * cfg.tasks, unit="task", disable=quiet))
            for network_id in range(cfg.networks):
                graphs = build_graphs(cfg, network_id, contacts)
                graph_file = f"graph_{network_id:03d}.json.gz"
                graph_stats = _write_graph(result_path / graph_file, graphs)
                metadata["graphs"].append({"network_id": network_id, "file": graph_file, **graph_stats})
                trade_nodes = sorted({node for trade in graphs.trades for node in trade.nodes})
                for task in range(cfg.tasks):
                    rosters = sample_observation_lists(
                        graphs.primary, cfg.model.n_observe, random_stream(cfg.seed, 22, network_id, task),
                    )
                    for node, roster in enumerate(rosters):
                        tables.write("observation_lists.csv.gz", {
                            "network_id": network_id, "task_id": task, "node": node,
                            "observed": " ".join(map(str, roster)),
                        })
                    initials = task_initials(cfg, graphs, network_id, task)
                    tape = make_clock_tape(
                        graphs.primary.n_nodes, windows, random_stream(cfg.seed, 30, network_id, task),
                    )
                    for case in cases:
                        tag = {"network_id": network_id, "task_id": task, **asdict(case)}
                        net = graphs.alternative if case.structure == "B" else graphs.primary
                        initial = initials[case.initial, case.layout]
                        controls = {"eta": case.eta, "gamma": case.gamma, "record_events": cfg.save_events}
                        if case.scenario == "adaptive":
                            trajectory = run_adaptive_simulation(
                                net, initial, rosters, tape, checkpoints, cfg.model, **controls,
                                interval=cfg.rewire_interval, n_sample=cfg.rewire_candidates,
                                theta=cfg.rewire_truth, seed=cfg.seed, network_id=network_id, task=task,
                            )
                        else:
                            trajectory = simulate(net, initial, rosters, tape, checkpoints, cfg.model, **controls)
                        _write_trajectory(tables, tag, cfg, trajectory, initial, trade_nodes)
                    progress.set_postfix(network=f"{network_id + 1}/{cfg.networks}", task=task + 1, refresh=False)
                    progress.update()
                _save_metadata(meta_path, metadata)
    except (Exception, KeyboardInterrupt) as exc:
        metadata.update(status="failed", error_type=type(exc).__name__, error=str(exc))
        _save_metadata(meta_path, metadata)
        raise
    metadata["status"] = "complete"
    _save_metadata(meta_path, metadata)
    return result_path.resolve()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--network", choices=("b", "c", "d", "g"))
    parser.add_argument("--profile", help="A profile in configs/experiments.json")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG_PATH)
    parser.add_argument("--output", type=Path, default=Path("results"))
    parser.add_argument("--contacts", type=Path)
    parser.add_argument("--start", type=int, help="First included SocioPatterns timestamp")
    parser.add_argument("--end", type=int, help="Exclusive SocioPatterns end timestamp")
    parser.add_argument("--nodes", type=int, dest="n_nodes")
    parser.add_argument("--networks", type=int)
    parser.add_argument("--tasks", type=int)
    parser.add_argument("--seed", type=int)
    parser.add_argument("--rewire-interval", type=float, dest="rewire_interval")
    parser.add_argument("--no-events", action="store_false", default=None, dest="save_events")
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args()
    override_keys = ("n_nodes", "networks", "tasks", "seed", "rewire_interval", "save_events")
    overrides = {k: getattr(args, k) for k in override_keys if getattr(args, k) is not None}
    try:
        cfg = load_experiment(args.config, args.network, args.profile, overrides)
        if cfg.network != "g" and any(v is not None for v in (args.contacts, args.start, args.end)):
            raise ValueError("Contact file and timestamp arguments apply to network G")
        output = run_experiment(
            cfg, args.output, contact_path=args.contacts, start=args.start, end=args.end, quiet=args.quiet,
        )
    except (ValueError, FileNotFoundError) as exc:
        parser.error(str(exc))
    print(output)


if __name__ == "__main__":
    main()
