from pathlib import Path
from common import ALPHA
from fighter import Params, compose
base = dict(speed=0.6, turn_gain=3.0, turn_limit=2.0, alignment_floor=0.6, push_slack=0.0, edge_margin=0.10,
            turn_in_place=2.5, cone=0.6, brake_room=0.18, push_floor=0.05, down_up=0.5, down_mode="stand", self_down_gz=-0.5)
variants = {
 "n1_selfdown": Params(**base),
 "n2_cone15": Params(**{**base, "cone": 1.5}),
 "n3_cone30": Params(**{**base, "cone": 3.0, "alignment_floor": 0.5, "turn_limit": 2.5}),
 "n4_cone15_brake12": Params(**{**base, "cone": 1.5, "brake_room": 0.12}),
}
for n, p in variants.items():
    out = Path("cand") / f"{n}.onnx"; out.unlink(missing_ok=True)
    compose(ALPHA, out, p, name=n)
