from pathlib import Path
from common import ALPHA
from fighter import Params, compose
base = dict(speed=0.6, turn_gain=3.0, turn_limit=2.0, alignment_floor=0.6, push_slack=0.0, edge_margin=0.10,
            turn_in_place=2.5, cone=0.6, brake_room=0.18, push_floor=0.05, down_up=0.5, down_mode="stand", self_down_gz=-0.5)
bull = dict(down_mode="bulldoze", down_flank_gain=0.0, down_flank_max=0.0, down_speed=0.45)
variants = {
 "p1_push45": Params(**{**base, **bull}),
 "p2_push45_stab": Params(**{**base, **bull, "self_down_gz": -0.9}),
 "p3_stand_stab": Params(**{**base, "self_down_gz": -0.9}),
 "p4_push45_stab_s50": Params(**{**base, **bull, "self_down_gz": -0.9, "speed": 0.5}),
}
for n, p in variants.items():
    out = Path("cand") / f"{n}.onnx"; out.unlink(missing_ok=True)
    compose(ALPHA, out, p, name=n)
