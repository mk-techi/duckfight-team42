from pathlib import Path
from common import ALPHA
from fighter import Params, compose
base = dict(speed=0.6, turn_gain=3.0, turn_limit=2.0, alignment_floor=0.6, push_slack=0.0, edge_margin=0.10,
            turn_in_place=2.5, cone=0.6, brake_room=0.18, push_floor=0.05)
variants = {
 "k_bull35": Params(down_up=0.5, down_mode="bulldoze", down_speed=0.35, **base),
 "l_bull50": Params(down_up=0.5, down_mode="bulldoze", down_speed=0.5, **base),
 "m_stand": Params(down_up=0.5, down_mode="stand", **base),
}
for n, p in variants.items():
    out = Path("cand") / f"{n}.onnx"; out.unlink(missing_ok=True)
    compose(ALPHA, out, p, name=n)
