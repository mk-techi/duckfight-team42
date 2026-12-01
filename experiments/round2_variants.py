from pathlib import Path
from common import ALPHA
from fighter import Params, compose
base = dict(turn_gain=3.0, turn_limit=2.0, alignment_floor=0.6, push_slack=0.0, edge_margin=0.10,
            turn_in_place=2.5, cone=0.6, brake_room=0.18, push_floor=0.05)
variants = {
 "f_brake45": Params(speed=0.45, **base),
 "g_brake60": Params(speed=0.6, **base),
 "h_brake75": Params(speed=0.75, **base),
 "i_brake60_flank": Params(speed=0.6, flank_gain=1.0, flank_max=0.15, **base),
 "j_brake60_wide": Params(speed=0.6, **{**base, "brake_room": 0.28, "cone": 0.4}),
}
for n, p in variants.items():
    out = Path("cand") / f"{n}.onnx"; out.unlink(missing_ok=True)
    compose(ALPHA, out, p, name=n)
