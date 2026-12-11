"""Run the six B/C/D profiles with independent, restartable network shards."""

import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from contextlib import ExitStack
from dataclasses import asdict
import json
from pathlib import Path
import shutil
import sys
from tempfile import mkdtemp

import numba
import numpy as np
import scipy

from . import __version__
from .common_utils import random_stream, time_grid
from .config import DEFAULT_CONFIG_PATH, load_experiment
from .dynamics import make_clock_tape, sample_observation_lists
from .fast_simulation import ArrayGraph, roster_matrix, simulate_compiled
from .run_simulation import (
    ResultTables, _code_sha256, _save_metadata, _write_graph, _write_trajectory,
    build_graphs, planned_cases, task_initials,
)

PROFILES = ("d_matched", "b_degree7", "d_ring", "c_adaptive", "b_p20", "c_p20")


def _one_network(root, cfg, network_id, code_sha256):
    base = root / cfg.name / "shards"
    base.mkdir(parents=True, exist_ok=True)
    final = base / f"{network_id:03d}"
    if final.exists():
        received = json.loads((final / "shard.json").read_text(encoding="utf-8"))
        config = json.loads(json.dumps(asdict(cfg)))
        if received["config"] != config or received["source_sha256"] != code_sha256:
            raise ValueError(f"Resume would mix configurations or code versions at {final}")
        return received
    shard = Path(mkdtemp(prefix=f"partial_{network_id:03d}_", dir=base))
    graphs = build_graphs(cfg, network_id, None)
    filename = f"graph_{network_id:03d}.json.gz"
    stats = _write_graph(shard / filename, graphs)
    first = ArrayGraph.from_network(graphs.primary)
    second = ArrayGraph.from_network(graphs.alternative) if graphs.alternative else first
    trade_nodes = sorted({node for trade in graphs.trades for node in trade.nodes})
    checkpoints = time_grid(cfg.duration, cfg.checkpoint_step)
    windows = time_grid(cfg.duration, cfg.rewire_interval) if cfg.network == "c" else (0.0, cfg.duration)
    cases = planned_cases(cfg)
    sizes, traces = [], []
    tape_offsets, tape_times, tape_marks = [0], [], []
    with ExitStack() as stack:
        tables = ResultTables(shard, stack)
        for task in range(cfg.tasks):
            n = graphs.primary.n_nodes
            rosters = sample_observation_lists(
                graphs.primary, cfg.model.n_observe, random_stream(cfg.seed, 22, network_id, task),
            )
            for node, roster in enumerate(rosters):
                tables.write("observation_lists.csv.gz", {
                    "network_id": network_id, "task_id": task, "node": node,
                    "observed": " ".join(map(str, roster)),
                })
            initials = task_initials(cfg, graphs, network_id, task)
            tape = make_clock_tape(n, windows, random_stream(cfg.seed, 30, network_id, task))
            padded = roster_matrix(rosters)
            for case in cases:
                initial = initials[case.initial, case.layout]
                graph = second if case.structure == "B" else first
                trajectory, trace = simulate_compiled(
                    graph, initial, padded, tape, checkpoints, cfg.model, case, cfg, network_id, task,
                )
                tag = {"network_id": network_id, "task_id": task, **asdict(case)}
                _write_trajectory(tables, tag, cfg, trajectory, initial, trade_nodes)
                sizes.append(len(trace))
                if cfg.save_events:
                    traces.append(trace)
            if cfg.save_events:
                times = np.concatenate([window.times for window in tape])
                marks = np.concatenate([window.marks[:, 2] for window in tape])
                tape_offsets.append(tape_offsets[-1] + len(times))
                tape_times.append(times)
                tape_marks.append(marks)
    if cfg.save_events:
        trace = np.concatenate(traces)
        np.savez_compressed(
            shard / f"events_{network_id:03d}.npz",
            offsets=np.r_[0, np.cumsum(sizes)], proposal=trace[:, 0].astype(np.uint16) if trace[:, 0].max(initial=0) <= 65535 else trace[:, 0],
            members=trace[:, 1:4].astype(np.int16), reference=trace[:, 4].astype(np.int16),
            tape_offsets=np.asarray(tape_offsets), tape_time=np.concatenate(tape_times),
            tape_reference_uniform=np.concatenate(tape_marks),
        )
    saved = {
        "config": asdict(cfg), "source_sha256": code_sha256,
        "graph": {"network_id": network_id, "file": filename, **stats},
        "trajectories": len(sizes), "events": sum(sizes),
    }
    _save_metadata(shard / "shard.json", saved)
    shard.rename(final)
    return saved


def _merge(root, cfg, shards, code_hash):
    folder = root / cfg.name
    source = [folder / "shards" / f"{i:03d}" for i in range(cfg.networks)]
    tables = (
        "terminal.csv", "checkpoints.csv", "clocks.csv", "rewiring.csv",
        "clusters.csv.gz", "weights.csv.gz", "observation_lists.csv.gz",
    )
    for name in tables:
        chunks = [part / name for part in source if (part / name).exists()]
        if not chunks:
            continue
        temporary = folder / (name + ".partial")
        if name.endswith(".gz"):
            # Keep each gzip member's header only for the first shard.
            import gzip

            with gzip.open(temporary, "wb", compresslevel=2) as out:
                for index, path in enumerate(chunks):
                    with gzip.open(path, "rb") as stream:
                        if index:
                            stream.readline()
                        shutil.copyfileobj(stream, out, length=1 << 20)
        else:
            with temporary.open("wb") as out:
                for index, path in enumerate(chunks):
                    with path.open("rb") as stream:
                        if index:
                            stream.readline()
                        shutil.copyfileobj(stream, out, length=1 << 20)
        temporary.replace(folder / name)
    raw = folder / "raw"
    raw.mkdir(exist_ok=True)
    for index, part in enumerate(source):
        for name, destination in (
            (f"graph_{index:03d}.json.gz", folder),
            (f"events_{index:03d}.npz", raw),
        ):
            entry = part / name
            target = destination / name
            if entry.exists() and not target.exists():
                target.hardlink_to(entry)
    total = sum(shard["trajectories"] for shard in shards)
    if total != cfg.networks * cfg.tasks * len(planned_cases(cfg)):
        raise RuntimeError("Incomplete network batch")
    p = cfg.resolved_p
    expected = None if p is None else (cfg.n_nodes - 1) * (p if cfg.edge_mode == "undirected" else 2 * p - p**2)
    _save_metadata(folder / "run_metadata.json", {
        "status": "complete", "config": asdict(cfg), "resolved_p": p,
        "expected_projected_degree": expected, "data_source": None,
        "conditions": [asdict(case) for case in planned_cases(cfg)],
        "planned_trajectories": total, "completed_trajectories": total,
        "event_count": sum(shard["events"] for shard in shards),
        "event_storage": "raw/events_<network_id>.npz" if cfg.save_events else None,
        "versions": {
            "code": __version__, "source_sha256": code_hash, "python": sys.version.split()[0],
            "numpy": np.__version__, "scipy": scipy.__version__, "numba": numba.__version__,
        },
        "graphs": [shard["graph"] for shard in shards],
    })
    return total


def run(output: Path, workers: int, profile_names, overrides=None):
    configs = [load_experiment(DEFAULT_CONFIG_PATH, None, name, overrides or {}) for name in profile_names]
    completed = {cfg.name: {} for cfg in configs}
    source_sha256 = _code_sha256()
    # Start with the most expensive profile and interleave network IDs by profile.
    prioritized = sorted(configs, key=lambda cfg: (cfg.name != "c_p20", len(planned_cases(cfg)) * -1))
    schedule = [
        (cfg, network_id)
        for network_id in range(max(cfg.networks for cfg in configs))
        for cfg in prioritized if network_id < cfg.networks
    ]
    with ProcessPoolExecutor(max_workers=workers) as pool:
        jobs = {
            pool.submit(_one_network, output, cfg, network_id, source_sha256): (cfg, network_id)
            for cfg, network_id in schedule
        }
        for future in as_completed(jobs):
            cfg, network_id = jobs[future]
            saved = future.result()
            bucket = completed[cfg.name]
            bucket[network_id] = saved
            print(f"{cfg.name}  network {network_id + 1:02d}  {len(bucket)}/{cfg.networks} networks", flush=True)
    for cfg in configs:
        count = _merge(output, cfg, [completed[cfg.name][i] for i in range(cfg.networks)], source_sha256)
        print(f"{cfg.name}  {count:,} verified trajectory counts", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--profiles", nargs="+", choices=PROFILES, default=PROFILES)
    args = parser.parse_args()
    if args.workers < 1 or len(set(args.profiles)) != len(args.profiles):
        parser.error("Select positive workers and unique profiles")
    run(args.output.resolve(), args.workers, args.profiles)


if __name__ == "__main__":
    main()
