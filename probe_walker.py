"""Characterise the frozen walker: constant commands, measure what the body really does."""
import json
import sys
import tempfile
from multiprocessing import Pool
from pathlib import Path

import numpy as np

from common import ALPHA, VELSTAND, arena_for, make_rules
from duckfight.engine import Duel
from duckfight.match import round_seed
from duckfight.policy import HoldPolicy, OnnxPolicy
from fighter import Params, compose


def run(job):
    walker, cmd, head, body, seed = job
    rules = make_rules(radius=3.0, time_limit=6.0)
    arena = arena_for(rules)
    with tempfile.TemporaryDirectory() as tmp:
        path = compose(Path(walker), Path(tmp) / "p.onnx", Params(const_cmd=cmd, head=head, body=body))
        game = Duel(arena, [OnnxPolicy(path), HoldPolicy()], ["idle", "idle"], rules, round_seed(seed, 0))
        r = game.run()
    free = arena.robots[0].free
    q = r.qpos
    xy, quat = q[:, free : free + 2], q[:, free + 3 : free + 7]
    up = 1 - 2 * (quat[:, 1] ** 2 + quat[:, 2] ** 2)
    yaw = np.unwrap(np.arctan2(2 * (quat[:, 0] * quat[:, 3] + quat[:, 1] * quat[:, 2]), 1 - 2 * (quat[:, 2] ** 2 + quat[:, 3] ** 2)))
    t = r.time
    i0 = np.searchsorted(t, 1.0)
    d = xy[-1] - xy[i0]
    c, s = np.cos(yaw[i0]), np.sin(yaw[i0])
    dt = t[-1] - t[i0]
    return {
        "walker": Path(walker).stem, "cmd": cmd, "head": head, "body": body, "seed": seed,
        "v_forward": float((c * d[0] + s * d[1]) / dt), "v_left": float((-s * d[0] + c * d[1]) / dt),
        "yaw_rate": float((yaw[-1] - yaw[i0]) / dt), "min_up": float(up.min()), "fell": bool(up.min() < 0.5),
        "trunk_z_mean": float(q[i0:, free + 2].mean()),
    }


if __name__ == "__main__":
    z4, z6 = [0.0] * 4, [0.0] * 6
    cmds = [[0.3, 0, 0], [0.45, 0, 0], [0.6, 0, 0], [0.8, 0, 0], [-0.3, 0, 0], [0, 0.3, 0], [0, -0.3, 0],
            [0.3, 0.2, 0], [0, 0, 0.8], [0, 0, 1.5], [0.45, 0, 0.8], [0, 0, 0]]
    jobs = [(str(w), c, z4, z6, 1) for w in (ALPHA, VELSTAND) for c in cmds]
    with Pool(2) as pool:
        rows = pool.map(run, jobs)
    for r in rows:
        print(f"{r['walker']:14s} cmd={r['cmd']} -> fwd {r['v_forward']:+.2f} left {r['v_left']:+.2f} yaw {r['yaw_rate']:+.2f} min_up {r['min_up']:.2f} {'FELL' if r['fell'] else ''}")
    Path(sys.argv[1] if len(sys.argv) > 1 else "results/walker_probe.json").parent.mkdir(exist_ok=True, parents=True)
    Path(sys.argv[1] if len(sys.argv) > 1 else "results/walker_probe.json").write_text(json.dumps(rows, indent=1))
