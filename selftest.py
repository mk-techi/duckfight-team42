"""Sanity checks of the commander alone (no physics): feed hand-made observations, read the command."""
import sys
import tempfile
from pathlib import Path

import numpy as np
import onnxruntime as ort

from fighter import compose_debug, params_of


def obs(opp=(0.3, 0.0), centre=(0.2, 0.0), radius=0.5, gz=-1.0, opp_up=1.0):
    o = np.zeros((1, 72), dtype=np.float32)
    o[0, 5] = gz
    o[0, 61:63] = opp
    o[0, 67:69] = centre
    o[0, 69] = radius - np.hypot(*centre)
    o[0, 70] = 1.0
    o[0, 71] = opp_up
    return o


def main(path):
    p = params_of(Path(path))
    with tempfile.TemporaryDirectory() as tmp:
        s = ort.InferenceSession(str(compose_debug(p, Path(tmp) / "c.onnx")))
        cmd = lambda o: s.run(None, {"observation": o})[0][0]
        checks = []
        c = cmd(obs(opp=(0.3, 0.0), centre=(0.1, 0.0)))
        checks.append(("opponent straight ahead -> walk forward, no spin", c[0] >= 0.3 and abs(c[2]) < 0.2, c))
        c = cmd(obs(opp=(-0.3, 0.05), centre=(-0.1, 0.0)))
        checks.append(("opponent behind -> spin above the walker's yaw dead zone, no forward", c[0] == 0 and abs(c[2]) >= 1.2, c))
        c = cmd(obs(opp=(-0.3, 0.3), centre=(-0.42, 0.0)))
        checks.append(("edge straight ahead, opponent elsewhere -> never walk forward", c[0] == 0, c))
        c = cmd(obs(opp=(0.12, 0.0), centre=(-0.38, 0.0)))
        checks.append(("opponent between me and the edge -> keep pushing", c[0] >= 0.3, c))
        c = cmd(obs(opp=(0.3, 0.0), centre=(0.1, 0.0), gz=0.2))
        checks.append(("I am on the ground -> zero command", not c.any(), c))
        c = cmd(obs(opp=(0.3, 0.0), centre=(0.1, 0.0), opp_up=0.1))
        checks.append(("finite output for a fallen opponent", np.isfinite(c).all(), c))
        rng = np.random.default_rng(0)
        fuzz = rng.normal(0, 1, (2000, 72)).astype(np.float32)
        ok = all(np.isfinite(cmd(row[None])).all() for row in fuzz)
        checks.append(("2000 random observations -> finite commands", ok, None))
    for name, good, c in checks:
        print("PASS" if good else "FAIL", name, "" if c is None else np.round(c, 2))
    return all(g for _, g, _ in checks)


if __name__ == "__main__":
    sys.exit(0 if main(sys.argv[1]) else 1)
