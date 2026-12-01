"""Print a coarse text trace of one bout (positions, headings, uprightness) to understand a fight."""
import argparse
import math

import numpy as np

from common import arena_for, make_rules
from duckfight.engine import Duel
from duckfight.match import round_seed
from duckfight.policy import load_policy
from evalpool import opponent_pool
from duckfight.policy import PolicySpec


def trace(fighter, opp, seed, side, radius, time_limit, every=1.0):
    rules = make_rules(radius, time_limit)
    arena = arena_for(rules)
    specs = (PolicySpec(fighter), opponent_pool()[opp] if opp in opponent_pool() else PolicySpec(opp))
    sides = (0, 1) if side == 0 else (1, 0)
    game = Duel(arena, [load_policy(specs[i]) for i in sides], [specs[i].strategy for i in sides], rules, round_seed(seed, 0))
    r = game.run()
    rows = []
    for t in np.arange(0, r.elapsed + 1e-6, every):
        i = min(np.searchsorted(r.time, t), len(r.time) - 1)
        cells = []
        for ent in (0, 1):
            f = arena.robots[sides.index(ent)].free
            q = r.qpos[i]
            x, y, qu = q[f], q[f + 1], q[f + 3 : f + 7]
            yaw = math.degrees(math.atan2(2 * (qu[0] * qu[3] + qu[1] * qu[2]), 1 - 2 * (qu[2] ** 2 + qu[3] ** 2)))
            up = 1 - 2 * (qu[1] ** 2 + qu[2] ** 2)
            cells.append(f"({x:+.2f},{y:+.2f}) r={math.hypot(x,y):.2f} yaw={yaw:+4.0f} up={up:+.1f}")
        rows.append(f"t={t:4.1f}  ME {cells[0]}   OPP {cells[1]}")
    w = None if r.verdict.winner is None else sides[r.verdict.winner]
    return "\n".join(rows) + f"\n=> winner={'ME' if w == 0 else 'OPP' if w == 1 else None} reason={r.verdict.reason} t={r.elapsed:.1f} contact={r.metrics.get('contact_seconds')}"


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("fighter"); ap.add_argument("opp")
    ap.add_argument("--seed", type=int, default=1); ap.add_argument("--side", type=int, default=0)
    ap.add_argument("--radius", type=float, default=0.5); ap.add_argument("--time-limit", type=float, default=30.0)
    ap.add_argument("--every", type=float, default=1.0)
    a = ap.parse_args()
    print(trace(a.fighter, a.opp, a.seed, a.side, a.radius, a.time_limit, a.every))
