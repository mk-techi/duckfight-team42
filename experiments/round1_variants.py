import json, sys
from pathlib import Path
from common import ALPHA
from fighter import Params, compose
variants = {
 "a_rookie_port": Params(),
 "b_fastturn": Params(turn_gain=3.0, turn_limit=2.5),
 "c_fast": Params(turn_gain=3.0, turn_limit=2.5, speed=0.7, alignment_floor=0.3),
 "d_pushthrough": Params(turn_gain=3.0, turn_limit=2.5, speed=0.7, alignment_floor=0.3, push_slack=0.0, edge_margin=0.15),
 "e_flank": Params(turn_gain=3.0, turn_limit=2.5, speed=0.7, alignment_floor=0.3, push_slack=0.0, edge_margin=0.15, flank_gain=1.0, flank_max=0.15),
}
for n, p in variants.items():
    out = Path("cand") / f"{n}.onnx"
    out.unlink(missing_ok=True)
    compose(ALPHA, out, p, name=n)
