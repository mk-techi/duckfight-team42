"""Shared helpers: arena cache, bout runner, Python-side walker wrapper for probing."""
from dataclasses import replace
from pathlib import Path

import numpy as np

import duckfight
from duckfight.config import HOME, Rules, robot_directory
from duckfight.engine import Duel
from duckfight.match import round_seed
from duckfight.policy import HoldPolicy, OnnxPolicy, PolicySpec, load_policy
from duckfight.scene import build_arena

ASSETS = Path(duckfight.__file__).parent / "assets/baselines"
ALPHA = ASSETS / "alpha_walking.onnx"
VELSTAND = ASSETS / "velstand.onnx"
_ARENAS = {}


def arena_for(rules):
    key = (rules.radius, rules.time_limit, rules.spawn_fraction)
    if key not in _ARENAS:
        _ARENAS[key] = build_arena(robot_directory(), rules)
    return _ARENAS[key]


def make_rules(radius=0.5, time_limit=30.0):
    return Rules(radius=radius, time_limit=time_limit, max_rounds=1, wins_to_take_match=1)


def bout(spec_a, spec_b, rules, seed, a_side=0):
    """One bout. Returns (winner as entrant index 0=a/1=b or None, reason, elapsed, metrics)."""
    specs = (spec_a, spec_b)
    sides = (0, 1) if a_side == 0 else (1, 0)
    game = Duel(
        arena_for(rules),
        [load_policy(specs[i]) for i in sides],
        [specs[i].strategy for i in sides],
        rules,
        round_seed(seed, 0),
    )
    result = game.run()
    w = None if result.verdict.winner is None else sides[result.verdict.winner]
    metrics = dict(result.metrics)
    arena = arena_for(rules)
    for ent, label in ((0, "a"), (1, "b")):
        f = arena.robots[sides.index(ent)].free
        quat = result.qpos[:, f + 3 : f + 7]
        metrics[f"{label}_min_up"] = float((1 - 2 * (quat[:, 1] ** 2 + quat[:, 2] ** 2)).min())
    return w, result.verdict.reason, result.elapsed, metrics
