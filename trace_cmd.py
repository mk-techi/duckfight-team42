"""Step a bout manually and print my commander's commands next to the physical state."""
import argparse, math, tempfile
from pathlib import Path
import numpy as np, onnxruntime as ort
from common import arena_for, make_rules
from duckfight.engine import Duel
from duckfight.match import round_seed
from duckfight.policy import PolicySpec, load_policy
from evalpool import opponent_pool
from fighter import compose_debug, params_of

ap = argparse.ArgumentParser()
ap.add_argument("fighter"); ap.add_argument("opp")
ap.add_argument("--seed", type=int, default=1); ap.add_argument("--side", type=int, default=0)
ap.add_argument("--radius", type=float, default=0.5); ap.add_argument("--t0", type=float, default=0); ap.add_argument("--t1", type=float, default=30)
ap.add_argument("--every", type=int, default=5)
a = ap.parse_args()
rules = make_rules(a.radius, 30.0); arena = arena_for(rules)
specs = (PolicySpec(a.fighter), opponent_pool()[a.opp])
sides = (0, 1) if a.side == 0 else (1, 0)
game = Duel(arena, [load_policy(specs[i]) for i in sides], [specs[i].strategy for i in sides], rules, round_seed(a.seed, 0))
with tempfile.TemporaryDirectory() as tmp:
    sess = ort.InferenceSession(str(compose_debug(params_of(Path(a.fighter)), Path(tmp) / "d.onnx")))
    me = sides.index(0); elapsed = 0.0; k = 0; verdict = None
    while verdict is None:
        o = game.observation(me, elapsed, True)
        cmd = sess.run(None, {"observation": o[None].astype(np.float32)})[0][0]
        if a.t0 <= elapsed <= a.t1 and k % a.every == 0:
            x, y, yaw = game.location(me); ox, oy, oyaw = game.location(1 - me)
            print(f"t={elapsed:5.2f} me=({x:+.2f},{y:+.2f}) r={math.hypot(x,y):.2f} yaw={math.degrees(yaw):+4.0f} gz={o[5]:+.2f} | opp=({ox:+.2f},{oy:+.2f}) rel=({o[61]:+.2f},{o[62]:+.2f}) up={o[71]:+.1f} margin={o[69]:+.2f} | cmd vx={cmd[0]:+.2f} vy={cmd[1]:+.2f} wz={cmd[2]:+.2f}")
        verdict, elapsed, _ = game.step(elapsed); k += 1
print(verdict, elapsed)
