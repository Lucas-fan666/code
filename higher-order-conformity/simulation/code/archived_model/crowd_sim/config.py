"""Experiment profiles and explicit command-line overrides."""

from dataclasses import dataclass
import json
from math import isfinite
from pathlib import Path
import re

from .dynamics import ModelParams
from .initial_conditions import SHAPES
from .network_b import probability_for_degree

DEFAULT_CONFIG_PATH = Path(__file__).resolve().parents[1] / "configs" / "experiments.json"


@dataclass(frozen=True)
class Experiment:
    name: str
    network: str
    topology: str
    n_nodes: int = 300
    networks: int = 12
    tasks: int = 20
    seed: int = 20261125
    duration: float = 20.0
    checkpoint_step: float = 0.5
    initial_sd: float = 0.12
    initial_shapes: tuple[str, ...] = SHAPES
    theta: float = 0.5
    eta: float = 0.5
    gammas: tuple[float, ...] = (0.0, 1.0, 2.0)
    pure_edges: bool = True
    flat_extra_etas: tuple[float, ...] = ()
    bandwidths: tuple[float, ...] = (0.025,)
    save_events: bool = True
    model: ModelParams = ModelParams()
    p: float | None = None
    target_degree: float | None = None
    edge_mode: str = "undirected"
    rewire_interval: float = 2.0
    rewire_candidates: int = 3
    rewire_truth: float = 0.5
    min_edge_bins: int = 1
    min_face_bins: int = 1
    max_trades: int = 20
    trade_budget: int = 250_000

    def validate(self):
        allowed = {
            "b": {"er"}, "c": {"adaptive"}, "d": {"ring", "matched"}, "g": {"contacts", "matched"},
        }
        if self.topology not in allowed.get(self.network, ()):
            raise ValueError("Invalid network and topology combination")
        if not re.fullmatch(r"[a-zA-Z0-9_-]+", self.name):
            raise ValueError("The profile name must use ASCII letters, numbers, underscores or hyphens")
        if min(self.n_nodes, self.tasks, self.networks) < 1 or self.seed < 0:
            raise ValueError("Require positive sizes and a nonnegative seed")
        numeric = (
            self.duration, self.checkpoint_step, self.initial_sd, self.theta,
            self.eta, self.rewire_interval, self.rewire_truth,
            *self.gammas, *self.flat_extra_etas, *self.bandwidths,
        )
        if not all(map(isfinite, numeric)):
            raise ValueError("All numeric parameters must be finite")
        if min(self.duration, self.checkpoint_step, self.initial_sd, self.rewire_interval) <= 0:
            raise ValueError("Duration, steps, and initial_sd must be positive")
        if not all(0 <= value <= 1 for value in (self.theta, self.rewire_truth, self.eta)):
            raise ValueError("Truth and eta must be within [0,1]")
        if not self.gammas or min(self.gammas) < 0:
            raise ValueError("Supply at least one nonnegative gamma")
        if not self.bandwidths or min(self.bandwidths) <= 0:
            raise ValueError("Supply at least one positive bandwidth")
        if any(not 0 < eta <= 1 or eta == self.eta for eta in self.flat_extra_etas):
            raise ValueError("Additional uniform etas must be positive and distinct from the primary eta")
        if not self.initial_shapes or set(self.initial_shapes) - set(SHAPES):
            raise ValueError(f"Initial shapes must come from {SHAPES}")
        for values in (self.initial_shapes, self.gammas, self.flat_extra_etas, self.bandwidths):
            if len(set(values)) != len(values):
                raise ValueError("Lists of conditions must contain unique values")
        if self.network in {"b", "c"}:
            if self.edge_mode not in {"undirected", "directed"}:
                raise ValueError("edge_mode must be undirected or directed")
            if (self.p is None) == (self.target_degree is None):
                raise ValueError("Specify exactly one of p and target_degree")
            if self.n_nodes < 2 or not 0 <= self.resolved_p <= 1:
                raise ValueError("ER requires at least two nodes and 0 <= p <= 1")
        if self.network == "d":
            if self.topology == "ring" and (self.n_nodes < 8 or self.n_nodes % 2):
                raise ValueError("Network D ring requires even N >= 8")
            if self.topology == "matched" and (self.n_nodes < 12 or self.n_nodes % 6):
                raise ValueError("Network D matched requires N >= 12 divisible by six")
        if self.network == "c" and self.rewire_candidates < 1:
            raise ValueError("rewire_candidates must be positive")
        if self.network == "g" and self.networks != 1:
            raise ValueError("Use one independent network per SocioPatterns contact file")

    @property
    def resolved_p(self) -> float | None:
        if self.target_degree is not None:
            return probability_for_degree(self.n_nodes, self.target_degree, self.edge_mode)
        return self.p


def load_experiment(
    path: Path, network: str | None, profile: str | None, overrides: dict,
) -> Experiment:
    with path.open(encoding="utf-8") as stream:
        settings = json.load(stream)
    if profile is None:
        if network is None:
            raise ValueError("Select a --network or a --profile")
        profile = settings["default_profiles"].get(network)
    if profile not in settings["profiles"]:
        raise ValueError(f"Unknown profile: {profile}")
    defaults = settings["defaults"]
    selected = settings["profiles"][profile]
    model = {**defaults.get("model", {}), **selected.get("model", {})}
    values = {**defaults, **selected, **overrides, "model": ModelParams(**model)}
    for name in ("initial_shapes", "gammas", "bandwidths", "flat_extra_etas"):
        if name in values:
            values[name] = tuple(values[name])
    config = Experiment(name=profile, **values)
    if network is not None and config.network != network:
        raise ValueError(f"Profile {profile} belongs to network {config.network.upper()}")
    config.validate()
    return config
